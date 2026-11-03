#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import html
import re
from dataclasses import asdict, replace
from typing import Any, Callable, Optional, Tuple

import cv2
from PySide6.QtCore import QThreadPool, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea,
    QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from . import stile as s
from .esecutore import EsecutoreComando
from .stato import gradi, punto_cardinale
from ..config import LIMITI_TELECAMERA, Config, maschera_credenziali
from ..motore import Supervisore, log
from ..notifiche import (NotificatoreTelegram, spiega_errore_telegram, trova_gruppi,
                         verifica_token)
from ..sorgenti import PERCORSI_REOLINK, indirizzo_reolink, prova_reolink, prova_sorgente

PASSI = ["Benvenuto", "Telecamera", "Direzione", "Telegram", "Riepilogo"]
P_BENVENUTO, P_TELECAMERA, P_DIREZIONE, P_TELEGRAM, P_RIEPILOGO = range(5)

REOLINK, INDIRIZZO, WEBCAM, MONTALBANO = range(4)
FIREWEB_MONTALBANO = "fireweb://29@-109.6"
_REOLINK = re.compile(r"^rtsp://([^:@/]+):([^@/]*)@([^:/]+):554/(" +
                      "|".join(PERCORSI_REOLINK) + r")$")
LARGHEZZA_MINIATURA = 320


def _etichetta(testo: str, nome: str = "VoceTesto", a_capo: bool = True) -> QLabel:
    e = QLabel(testo)
    e.setObjectName(nome)
    e.setWordWrap(a_capo)
    return e


def _aggiorna_stile(widget: QWidget, nome: str, valore: str) -> None:
    widget.setProperty(nome, valore)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _esito(etichetta: QLabel, testo: str, esito: str = "") -> None:
    etichetta.setText(testo)
    _aggiorna_stile(etichetta, "esito", esito)


def _miniatura(frame) -> QPixmap:
    altezza, larghezza = frame.shape[:2]
    fattore = LARGHEZZA_MINIATURA / max(1, larghezza)
    piccola = cv2.resize(frame, (LARGHEZZA_MINIATURA, max(1, int(altezza * fattore))),
                         interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(piccola, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    immagine = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
    return QPixmap.fromImage(immagine)


def _invia_prova(token: str, chat_id: str, postazione: str):
    # un notificatore a parte: quello del motore resta con la configurazione
    # salvata finché chi configura non conferma
    return NotificatoreTelegram(token=token, chat_id=chat_id, invio_attivo=True,
                                postazione=postazione).invia_prova()


class ConfigurazioneGuidata(QDialog):
    # attributi di classe: le prove li sostituiscono sull'istanza, senza rete
    prova_sorgente = staticmethod(prova_sorgente)
    prova_reolink = staticmethod(prova_reolink)
    verifica_token = staticmethod(verifica_token)
    trova_gruppi = staticmethod(trova_gruppi)
    invia_prova = staticmethod(_invia_prova)

    def __init__(self, motore: Supervisore, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Root")
        self.setWindowTitle("Configurazione guidata di VESTA")
        self.setModal(True)
        self.setMinimumSize(940, 680)
        self._motore = motore
        self._chiuso = False
        self._in_corso = False
        self._provata: Optional[str] = None
        self._esito_prova = None
        self._percorso_reolink = PERCORSI_REOLINK[0]
        self._indirizzo_originale = ""
        self._indirizzo_mostrato = ""
        self._bot = ""
        self._token_controllato = ""
        self._telegram_provato: Optional[Tuple[str, str]] = None
        self._prova_telegram_inviata = False
        self._chat_a_mano = False
        self._salvata = False

        radice = QHBoxLayout(self)
        radice.setContentsMargins(0, 0, 0, 0)
        radice.setSpacing(0)
        radice.addWidget(self._barra_laterale())
        destra = QVBoxLayout()
        destra.setContentsMargins(0, 0, 0, 0)
        destra.setSpacing(0)
        self.pila = QStackedWidget()
        for costruttore in (self._benvenuto, self._telecamera, self._direzione,
                            self._telegram, self._riepilogo):
            self.pila.addWidget(costruttore())
        destra.addWidget(self.pila, 1)
        destra.addWidget(self._barra_pulsanti())
        radice.addLayout(destra, 1)

        self._carica(motore.config)
        self._vai(P_BENVENUTO)


    def _barra_laterale(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("BarraLaterale")
        barra.setFixedWidth(212)
        l = QVBoxLayout(barra)
        l.setContentsMargins(s.S5, s.S7, s.S4, s.S5)
        l.setSpacing(0)
        l.addWidget(_etichetta("VESTA", "Logo"))
        l.addWidget(_etichetta("Configurazione", "LogoSottotitolo"))
        l.addSpacing(s.S7)
        self.passi = []
        for nome in PASSI:
            passo = _etichetta(nome, "Passo", a_capo=False)
            self.passi.append(passo)
            l.addWidget(passo)
            l.addSpacing(s.S1)
        l.addStretch(1)
        return barra

    def _pagina(self, titolo: str, sottotitolo: str):
        contenitore = QScrollArea()
        contenitore.setWidgetResizable(True)
        contenitore.setFrameShape(QScrollArea.NoFrame)
        pagina = QWidget()
        l = QVBoxLayout(pagina)
        l.setContentsMargins(s.S8, s.S7, s.S8, s.S5)
        l.setSpacing(s.S3)
        l.addWidget(_etichetta(titolo, "TitoloPagina"))
        l.addWidget(_etichetta(sottotitolo, "SottotitoloPagina"))
        l.addSpacing(s.S2)
        contenitore.setWidget(pagina)
        return contenitore, l

    def _campo(self, l: QVBoxLayout, etichetta: str, campo: QWidget, larghezza: int = 320) -> None:
        riga = QHBoxLayout()
        riga.setSpacing(s.S4)
        nome = _etichetta(etichetta, "EtichettaCampo", a_capo=False)
        nome.setMinimumWidth(170)
        campo.setAccessibleName(etichetta)
        riga.addWidget(nome)
        if larghezza:
            campo.setFixedWidth(larghezza)
            riga.addWidget(campo)
            riga.addStretch(1)
        else:
            riga.addWidget(campo, 1)
        l.addLayout(riga)

    def _barra_pulsanti(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("BarraPulsanti")
        l = QHBoxLayout(barra)
        l.setContentsMargins(s.S8, s.S4, s.S8, s.S4)
        l.setSpacing(s.S2)
        self.annulla = QPushButton("Annulla")
        self.annulla.clicked.connect(self.reject)
        self.indietro = QPushButton("Indietro")
        self.indietro.clicked.connect(lambda: self._vai(self.pila.currentIndex() - 1))
        self.avanti = QPushButton("Avanti")
        self.avanti.setObjectName("Primario")
        self.avanti.setDefault(True)
        self.avanti.clicked.connect(self._pagina_successiva)
        l.addWidget(self.annulla)
        l.addStretch(1)
        l.addWidget(self.indietro)
        l.addWidget(self.avanti)
        return barra


    def _benvenuto(self) -> QWidget:
        pagina, l = self._pagina(
            "Configurazione di VESTA",
            "Tre passi, circa cinque minuti: collegare la telecamera, indicare dove "
            "guarda e collegare il gruppo Telegram della squadra. Si può ripetere in "
            "qualsiasi momento da Impostazioni.")
        scheda = QFrame()
        scheda.setObjectName("Card")
        v = QVBoxLayout(scheda)
        v.setContentsMargins(s.S5, s.S4, s.S5, s.S4)
        v.setSpacing(s.S3)
        for titolo, testo in (
            ("La telecamera",
             "L'indirizzo IP, l'utente e la password, che si trovano nell'app Reolink. "
             "Il PC deve essere collegato alla stessa rete della telecamera."),
            ("Un telefono con Telegram",
             "Per creare il bot che manda le allerte e aggiungerlo al gruppo della "
             "squadra."),
            ("Una bussola, se c'è",
             "Anche quella del telefono: serve a dire in che direzione guarda la "
             "telecamera. Si può fare anche dopo."),
        ):
            blocco = QVBoxLayout()
            blocco.setSpacing(2)
            blocco.addWidget(_etichetta(titolo, "VoceTitolo"))
            blocco.addWidget(_etichetta(testo))
            v.addLayout(blocco)
        l.addWidget(_etichetta("Serve", "SezioneTitolo"))
        l.addWidget(scheda)
        l.addSpacing(s.S3)
        self.postazione = QLineEdit()
        self.postazione.textChanged.connect(self._aggiorna_avanti)
        self._campo(l, "Nome della postazione", self.postazione)
        l.addWidget(_etichetta("Compare in ogni messaggio Telegram, per esempio "
                               "\"VAB sez. C.M. - sede\".", "NotaCampo"))
        l.addStretch(1)
        return pagina

    def _telecamera(self) -> QWidget:
        pagina, l = self._pagina(
            "La telecamera",
            "Scegli il tipo di telecamera, inserisci i dati e premi Prova: VESTA mostra "
            "l'immagine che riceve.")
        self.tipo = QButtonGroup(self)
        for valore, testo in ((REOLINK, "Telecamera Reolink (consigliata)"),
                              (INDIRIZZO, "Altra telecamera, con l'indirizzo RTSP"),
                              (WEBCAM, "Webcam collegata al PC"),
                              (MONTALBANO, "Telecamera pubblica del Montalbano, solo per provare VESTA")):
            scelta = QRadioButton(testo)
            self.tipo.addButton(scelta, valore)
            l.addWidget(scelta)
        self.tipo.idToggled.connect(self._tipo_cambiato)
        l.addSpacing(s.S2)

        self.moduli = QStackedWidget()
        self.moduli.setObjectName("Moduli")
        self.moduli.setStyleSheet("QStackedWidget#Moduli { background: transparent; }")

        reolink = QWidget()
        r = QVBoxLayout(reolink)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(s.S2)
        self.ip = QLineEdit()
        self.ip.setPlaceholderText("192.168.1.50")
        self.utente = QLineEdit("admin")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self._campo(r, "Indirizzo IP", self.ip)
        self._campo(r, "Utente", self.utente)
        self._campo(r, "Password", self.password)
        r.addWidget(_etichetta(
            "Prima attiva RTSP nell'app Reolink: impostazioni della telecamera, Rete, "
            "Avanzate, Impostazioni porta. La password non deve contenere @ : / ? # % "
            "né spazi.", "NotaCampo"))
        self.moduli.addWidget(reolink)

        indirizzo = QWidget()
        r = QVBoxLayout(indirizzo)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(s.S2)
        self.indirizzo = QLineEdit()
        self.indirizzo.setPlaceholderText("rtsp://utente:password@192.168.1.50:554/…")
        self._campo(r, "Indirizzo", self.indirizzo, larghezza=0)
        r.addWidget(_etichetta(
            "L'indirizzo RTSP si trova nel manuale della telecamera. Se non funziona, "
            "provalo nel programma VLC (Media, Apri flusso di rete).", "NotaCampo"))
        self.moduli.addWidget(indirizzo)

        webcam = QWidget()
        r = QVBoxLayout(webcam)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(s.S2)
        self.webcam = QSpinBox()
        self.webcam.setRange(0, 9)
        self._campo(r, "Numero della webcam", self.webcam, larghezza=120)
        r.addWidget(_etichetta(
            "0 è la prima webcam. Va bene per provare VESTA, non per sorvegliare: una "
            "webcam non vede abbastanza lontano.", "NotaCampo"))
        self.moduli.addWidget(webcam)

        montalbano = QWidget()
        r = QVBoxLayout(montalbano)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(_etichetta(
            "Un'inquadratura di una telecamera pubblica del sito FireWeb, sul "
            "Montalbano. Serve a vedere VESTA al lavoro prima di avere una telecamera "
            "propria. La telecamera ruota: la prima immagine può arrivare dopo tre "
            "minuti.", "NotaCampo"))
        self.moduli.addWidget(montalbano)
        l.addWidget(self.moduli)

        riga = QHBoxLayout()
        riga.setSpacing(s.S3)
        self.pulsante_prova = QPushButton("Prova la telecamera")
        self.pulsante_prova.clicked.connect(self._prova_telecamera)
        riga.addWidget(self.pulsante_prova)
        riga.addStretch(1)
        l.addLayout(riga)

        risultato = QHBoxLayout()
        risultato.setSpacing(s.S4)
        self.miniatura = QLabel()
        self.miniatura.setObjectName("Miniatura")
        self.miniatura.setFixedSize(LARGHEZZA_MINIATURA, LARGHEZZA_MINIATURA * 9 // 16)
        self.miniatura.setAlignment(Qt.AlignCenter)
        self.miniatura.hide()
        risultato.addWidget(self.miniatura, 0, Qt.AlignTop)
        self.esito_telecamera = _etichetta("", "NotaCampo")
        risultato.addWidget(self.esito_telecamera, 1, Qt.AlignTop)
        l.addLayout(risultato)

        self.senza_prova = QCheckBox("Continua senza prova: la telecamera non è ancora "
                                     "raggiungibile da questo PC")
        self.senza_prova.toggled.connect(self._aggiorna_avanti)
        l.addWidget(self.senza_prova)
        for campo in (self.ip, self.utente, self.password, self.indirizzo):
            campo.textChanged.connect(self._sorgente_modificata)
        self.webcam.valueChanged.connect(self._sorgente_modificata)
        l.addStretch(1)
        return pagina

    def _direzione(self) -> QWidget:
        pagina, l = self._pagina(
            "Dove guarda la telecamera",
            "Con questi due numeri il messaggio di allerta dice in che direzione è il "
            "fumo, per esempio \"verso 215° (SO)\". Senza, la direzione del messaggio "
            "è sbagliata.")
        minimo, massimo = LIMITI_TELECAMERA["campo_visivo_gradi"]
        self.campo_visivo = QDoubleSpinBox()
        self.campo_visivo.setDecimals(1)
        self.campo_visivo.setRange(minimo, massimo)
        self.campo_visivo.setSuffix("°")
        self._campo(l, "Campo visivo orizzontale", self.campo_visivo, larghezza=120)
        l.addWidget(_etichetta(
            "L'angolo di visione orizzontale, dalla scheda tecnica della telecamera.",
            "NotaCampo"))
        l.addSpacing(s.S2)
        minimo, massimo = LIMITI_TELECAMERA["azimut_centro"]
        self.azimut = QDoubleSpinBox()
        self.azimut.setDecimals(1)
        self.azimut.setRange(minimo, massimo)
        self.azimut.setSuffix("°")
        self._campo(l, "Direzione del centro", self.azimut, larghezza=120)
        l.addWidget(_etichetta(
            "Mettiti dietro la telecamera, punta la bussola verso il centro "
            "dell'immagine e leggi i gradi: 0 è nord, 90 est, 180 sud, 270 ovest.",
            "NotaCampo"))
        l.addSpacing(s.S3)
        self.direzione_dopo = QCheckBox("Lo faccio dopo, da Impostazioni")
        self.direzione_dopo.toggled.connect(lambda dopo: (self.campo_visivo.setEnabled(not dopo),
                                                          self.azimut.setEnabled(not dopo)))
        l.addWidget(self.direzione_dopo)
        l.addStretch(1)
        return pagina

    def _telegram(self) -> QWidget:
        pagina, l = self._pagina(
            "Telegram",
            "Le allerte arrivano nel gruppo della squadra attraverso un bot, un "
            "account Telegram che appartiene a VESTA.")
        l.addWidget(_etichetta("1. Il bot", "VoceTitolo"))
        istruzioni = _etichetta(
            'Su Telegram scrivi a <a href="https://t.me/BotFather">@BotFather</a>, '
            'invia /newbot e scegli un nome. BotFather risponde con il token: '
            'copialo qui.')
        istruzioni.setTextFormat(Qt.RichText)
        istruzioni.setOpenExternalLinks(True)
        l.addWidget(istruzioni)
        riga = QHBoxLayout()
        riga.setSpacing(s.S2)
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("123456789:AAH…")
        self.token.setAccessibleName("Token del bot")
        self.token.textChanged.connect(self._token_modificato)
        riga.addWidget(self.token, 1)
        self.pulsante_controlla = QPushButton("Controlla")
        self.pulsante_controlla.clicked.connect(self._controlla_token)
        riga.addWidget(self.pulsante_controlla)
        l.addLayout(riga)
        self.esito_token = _etichetta("", "NotaCampo")
        l.addWidget(self.esito_token)

        l.addSpacing(s.S2)
        l.addWidget(_etichetta("2. Il gruppo", "VoceTitolo"))
        self.istruzioni_gruppo = _etichetta(
            "Aggiungi il bot al gruppo della squadra, poi premi Trova il gruppo.")
        l.addWidget(self.istruzioni_gruppo)
        riga = QHBoxLayout()
        riga.setSpacing(s.S2)
        self.pulsante_trova = QPushButton("Trova il gruppo")
        self.pulsante_trova.clicked.connect(self._trova_gruppo)
        riga.addWidget(self.pulsante_trova)
        self.gruppi = QComboBox()
        self.gruppi.setAccessibleName("Gruppo Telegram")
        self.gruppi.setMinimumWidth(320)
        self.gruppi.currentIndexChanged.connect(self._aggiorna_avanti)
        self.gruppi.hide()
        riga.addWidget(self.gruppi, 1)
        self.pulsante_manuale = QPushButton("Chat ID a mano")
        self.pulsante_manuale.setObjectName("PulsantePiccolo")
        self.pulsante_manuale.clicked.connect(lambda: self._mostra_chat_manuale())
        riga.addWidget(self.pulsante_manuale)
        riga.addStretch(1)
        l.addLayout(riga)
        self.chat_manuale = QLineEdit()
        self.chat_manuale.setPlaceholderText("-1001234567890")
        self.chat_manuale.setAccessibleName("Chat ID")
        self.chat_manuale.textChanged.connect(self._aggiorna_avanti)
        self.chat_manuale.hide()
        l.addWidget(self.chat_manuale)
        self.esito_gruppo = _etichetta("", "NotaCampo")
        l.addWidget(self.esito_gruppo)

        l.addSpacing(s.S2)
        l.addWidget(_etichetta("3. La prova", "VoceTitolo"))
        riga = QHBoxLayout()
        self.pulsante_messaggio = QPushButton("Invia messaggio di prova")
        self.pulsante_messaggio.clicked.connect(self._invia_messaggio)
        riga.addWidget(self.pulsante_messaggio)
        riga.addStretch(1)
        l.addLayout(riga)
        self.esito_messaggio = _etichetta("", "NotaCampo")
        l.addWidget(self.esito_messaggio)

        l.addSpacing(s.S3)
        self.salta_telegram = QCheckBox("Salta Telegram per ora: le allerte restano solo "
                                        "in VESTA, nessuno viene avvisato")
        self.salta_telegram.toggled.connect(self._aggiorna_avanti)
        l.addWidget(self.salta_telegram)
        l.addStretch(1)
        return pagina

    def _riepilogo(self) -> QWidget:
        pagina, l = self._pagina(
            "Riepilogo",
            "Controlla e premi Salva e avvia: VESTA salva le impostazioni e comincia a "
            "sorvegliare.")
        self.testo_riepilogo = QLabel()
        self.testo_riepilogo.setObjectName("VoceTesto")
        self.testo_riepilogo.setWordWrap(True)
        self.testo_riepilogo.setTextFormat(Qt.RichText)
        l.addWidget(self.testo_riepilogo)
        l.addSpacing(s.S3)
        self.esito_salvataggio = _etichetta("", "NotaCampo")
        l.addWidget(self.esito_salvataggio)
        l.addStretch(1)
        return pagina


    def _carica(self, config: Config) -> None:
        self.postazione.setText(config.postazione)
        prima = config.telecamere[0]
        sorgente = (prima.sorgente or "").strip()
        reolink = _REOLINK.match(sorgente)
        if not config.configurazione_completata and sorgente == "0":
            self.tipo.button(REOLINK).setChecked(True)
        elif reolink:
            self.ip.setText(reolink.group(3))
            self.utente.setText(reolink.group(1))
            self.password.setText(reolink.group(2))
            self._percorso_reolink = reolink.group(4)
            self.tipo.button(REOLINK).setChecked(True)
        elif sorgente.isdigit():
            self.webcam.setValue(int(sorgente))
            self.tipo.button(WEBCAM).setChecked(True)
        elif sorgente == FIREWEB_MONTALBANO:
            self.tipo.button(MONTALBANO).setChecked(True)
        else:
            # la password RTSP non va mostrata in chiaro: si mostra mascherata, e
            # se resta com'è si salva quella vera
            self._indirizzo_originale = sorgente
            self._indirizzo_mostrato = maschera_credenziali(sorgente)
            self.indirizzo.setText(self._indirizzo_mostrato)
            self.tipo.button(INDIRIZZO).setChecked(True)
        self.campo_visivo.setValue(prima.campo_visivo_gradi)
        self.azimut.setValue(prima.azimut_centro)
        self.direzione_dopo.setChecked(not config.configurazione_completata
                                       and prima.azimut_centro == 0.0)
        self.token.setText(config.telegram_token)
        if config.telegram_chat_id:
            self.chat_manuale.setText(config.telegram_chat_id)
            self._mostra_chat_manuale(silenzioso=True)
        if config.telegram_token and config.telegram_chat_id and config.invio_attivo:
            self._telegram_provato = (config.telegram_token, config.telegram_chat_id)
            _esito(self.esito_messaggio, "Telegram è già attivo con questo bot e questo "
                                         "gruppo. Puoi inviare di nuovo il messaggio "
                                         "di prova.", "ok")

    def _sorgente_scelta(self) -> Tuple[Optional[str], str]:
        tipo = self.tipo.checkedId()
        if tipo == REOLINK:
            try:
                return indirizzo_reolink(self.ip.text(), self.utente.text(),
                                         self.password.text(), self._percorso_reolink), ""
            except ValueError as errore:
                return None, str(errore)
        if tipo == INDIRIZZO:
            testo = self.indirizzo.text().strip()
            if self._indirizzo_originale and testo == self._indirizzo_mostrato:
                testo = self._indirizzo_originale
            if not testo:
                return None, "Scrivi l'indirizzo della telecamera."
            if "***" in testo:
                return None, ("L'indirizzo contiene ancora ***: scrivilo per intero, "
                              "password compresa.")
            return testo, ""
        if tipo == WEBCAM:
            return str(self.webcam.value()), ""
        if tipo == MONTALBANO:
            return FIREWEB_MONTALBANO, ""
        return None, "Scegli il tipo di telecamera."

    def _chat_scelta(self) -> Tuple[str, str]:
        if self._chat_a_mano or not self.gruppi.count():
            chat = self.chat_manuale.text().strip()
            return chat, f"Chat ID {chat}" if chat else ""
        return str(self.gruppi.currentData() or ""), self.gruppi.currentText()

    def _telegram_pronto(self) -> bool:
        chat, _ = self._chat_scelta()
        return bool(chat) and self._telegram_provato == (self.token.text().strip(), chat)


    def _esegui(self, funzione: Callable[[], Any], al_termine: Callable[[Any], None],
                al_fallimento: Callable[[str], None]) -> None:
        esecutore = EsecutoreComando(funzione)

        def finito(risultato: Any) -> None:
            if not self._chiuso:
                al_termine(risultato)

        def fallito(errore: str) -> None:
            if not self._chiuso:
                al_fallimento(errore)

        esecutore.segnali.finito.connect(finito)
        esecutore.segnali.fallito.connect(fallito)
        QThreadPool.globalInstance().start(esecutore)

    def _occupato(self, occupato: bool) -> None:
        self._in_corso = occupato
        for pulsante in (self.pulsante_prova, self.pulsante_controlla, self.pulsante_trova,
                         self.pulsante_messaggio, self.indietro):
            pulsante.setEnabled(not occupato)
        self._aggiorna_avanti()

    def _vai(self, indice: int) -> None:
        indice = max(P_BENVENUTO, min(P_RIEPILOGO, indice))
        self.pila.setCurrentIndex(indice)
        for i, passo in enumerate(self.passi):
            _aggiorna_stile(passo, "stato", "completato" if i < indice else
                            "attivo" if i == indice else "successivo")
        self.indietro.setVisible(indice > P_BENVENUTO)
        self.avanti.setText("Salva e avvia" if indice == P_RIEPILOGO else "Avanti")
        if indice == P_TELEGRAM:
            self._aggiorna_passi_telegram()
        if indice == P_RIEPILOGO:
            self._prepara_riepilogo()
        self._aggiorna_avanti()

    def _pagina_successiva(self) -> None:
        indice = self.pila.currentIndex()
        if indice == P_RIEPILOGO:
            self._salva_e_avvia()
        else:
            self._vai(indice + 1)

    def _aggiorna_avanti(self, *_: Any) -> None:
        indice = self.pila.currentIndex()
        pronto = not self._in_corso
        if indice == P_BENVENUTO:
            pronto = pronto and bool(self.postazione.text().strip())
        elif indice == P_TELECAMERA:
            sorgente, _ = self._sorgente_scelta()
            pronto = pronto and sorgente is not None and (
                sorgente == self._provata or self.senza_prova.isChecked())
        elif indice == P_TELEGRAM:
            pronto = pronto and (self._telegram_pronto() or self.salta_telegram.isChecked())
        elif indice == P_RIEPILOGO:
            pronto = pronto and not self._salvata
        self.avanti.setEnabled(pronto)

    def _tipo_cambiato(self, tipo: int, attivo: bool) -> None:
        if attivo:
            self.moduli.setCurrentIndex(tipo)
            self._sorgente_modificata()

    def _sorgente_modificata(self, *_: Any) -> None:
        sorgente, _ = self._sorgente_scelta()
        if self._provata is not None and sorgente != self._provata:
            self._provata = None
            self._esito_prova = None
            self.miniatura.hide()
            _esito(self.esito_telecamera, "")
        self._aggiorna_avanti()

    def _prova_telecamera(self) -> None:
        tipo = self.tipo.checkedId()
        sorgente, errore = self._sorgente_scelta()
        if sorgente is None:
            _esito(self.esito_telecamera, errore, "errore")
            return
        self.miniatura.hide()
        attesa = ("Attendo che la telecamera torni sull'inquadratura: fino a tre minuti…"
                  if tipo == MONTALBANO else "Collegamento alla telecamera…")
        _esito(self.esito_telecamera, attesa)
        self._occupato(True)
        if tipo == REOLINK:
            ip, utente, password = self.ip.text(), self.utente.text(), self.password.text()
            funzione = lambda: self.prova_reolink(ip, utente, password)
        else:
            funzione = lambda: (sorgente, self.prova_sorgente(sorgente))
        self._esegui(funzione, self._prova_conclusa, self._prova_fallita)

    def _prova_conclusa(self, risultato) -> None:
        indirizzo, esito = risultato
        self._occupato(False)
        if not esito.riuscita:
            _esito(self.esito_telecamera, esito.errore, "errore")
            return
        if self.tipo.checkedId() == REOLINK:
            self._percorso_reolink = indirizzo.rsplit("/", 1)[-1]
        sorgente, _ = self._sorgente_scelta()
        if sorgente != indirizzo:
            # i campi sono cambiati durante la prova: l'esito riguarda l'indirizzo
            # di prima
            _esito(self.esito_telecamera, "I dati sono cambiati durante la prova: "
                                          "premi di nuovo Prova.", "errore")
            return
        self._provata = indirizzo
        self._esito_prova = esito
        self.miniatura.setPixmap(_miniatura(esito.immagine))
        self.miniatura.show()
        righe = [f"Immagine ricevuta: {esito.larghezza}×{esito.altezza}."]
        if esito.buia:
            righe.append("L'immagine è buia: di notte VESTA non vede il fumo. Se è giorno, "
                         "controlla l'esposizione della telecamera.")
        elif esito.monocromatica:
            righe.append("L'immagine è in bianco e nero, forse per la visione notturna: "
                         "senza colori nessuna allerta automatica può partire. Di giorno "
                         "la telecamera deve essere a colori.")
        else:
            righe.append("A colori: va bene.")
        _esito(self.esito_telecamera, "\n".join(righe),
               "ok" if not (esito.buia or esito.monocromatica) else "")
        self._aggiorna_avanti()

    def _prova_fallita(self, errore: str) -> None:
        self._occupato(False)
        _esito(self.esito_telecamera, f"Prova non riuscita: {errore}", "errore")

    def _aggiorna_passi_telegram(self) -> None:
        nome = f"@{self._bot}" if self._bot else "il bot"
        self.istruzioni_gruppo.setText(
            f"Aggiungi {nome} al gruppo della squadra (nel gruppo: Aggiungi membri, "
            f"cerca {nome}), poi premi Trova il gruppo.")

    def _token_modificato(self, *_: Any) -> None:
        if self.token.text().strip() != self._token_controllato:
            self._bot = ""
            _esito(self.esito_token, "")
        self._aggiorna_passi_telegram()
        self._aggiorna_avanti()

    def _controlla_token(self) -> None:
        token = self.token.text().strip()
        _esito(self.esito_token, "Controllo…")
        self._occupato(True)
        self._esegui(lambda: self.verifica_token(token),
                     lambda esito: self._token_controllato_esito(token, esito),
                     self._telegram_fallito(self.esito_token))

    def _token_controllato_esito(self, token: str, esito) -> None:
        self._occupato(False)
        if esito.riuscito:
            self._token_controllato, self._bot = token, esito.nome_bot
        _esito(self.esito_token, esito.dettaglio, "ok" if esito.riuscito else "errore")
        self._aggiorna_passi_telegram()

    def _telegram_fallito(self, etichetta: QLabel) -> Callable[[str], None]:
        def fallito(errore: str) -> None:
            self._occupato(False)
            _esito(etichetta, spiega_errore_telegram(errore), "errore")
        return fallito

    def _trova_gruppo(self) -> None:
        token = self.token.text().strip()
        if not token:
            _esito(self.esito_gruppo, "Prima inserisci il token del bot.", "errore")
            return
        _esito(self.esito_gruppo, "Cerco…")
        self._occupato(True)
        self._esegui(lambda: self.trova_gruppi(token), self._gruppi_trovati,
                     self._telegram_fallito(self.esito_gruppo))

    def _gruppi_trovati(self, esito) -> None:
        self._occupato(False)
        if not esito.riuscito:
            testo = esito.dettaglio
            if self._bot:
                testo = testo.replace("nome_del_bot", self._bot)
            _esito(self.esito_gruppo, testo, "errore")
            return
        self.gruppi.blockSignals(True)
        self.gruppi.clear()
        tipi = {"group": "gruppo", "supergroup": "gruppo", "channel": "canale",
                "private": "chat privata"}
        for gruppo in esito.gruppi:
            self.gruppi.addItem(f"{gruppo.titolo} ({tipi.get(gruppo.tipo, gruppo.tipo)})",
                                gruppo.id)
        self.gruppi.blockSignals(False)
        self.gruppi.show()
        self.chat_manuale.hide()
        self._chat_a_mano = False
        _esito(self.esito_gruppo, "Scegli il gruppo e invia il messaggio di prova."
               if len(esito.gruppi) > 1 else "Gruppo trovato: invia il messaggio di prova.",
               "ok")
        self._aggiorna_avanti()

    def _mostra_chat_manuale(self, silenzioso: bool = False) -> None:
        self._chat_a_mano = True
        self.gruppi.hide()
        self.chat_manuale.show()
        if not silenzioso:
            self.chat_manuale.setFocus()
            _esito(self.esito_gruppo, "Il Chat ID di un gruppo è un numero negativo, per "
                                      "esempio -1001234567890.")
        self._aggiorna_avanti()

    def _invia_messaggio(self) -> None:
        token = self.token.text().strip()
        chat, _ = self._chat_scelta()
        if not token or not chat:
            _esito(self.esito_messaggio, "Servono il token del bot e il gruppo.", "errore")
            return
        postazione = self.postazione.text().strip()
        _esito(self.esito_messaggio, "Invio…")
        self._occupato(True)
        self._esegui(lambda: self.invia_prova(token, chat, postazione),
                     lambda esito: self._messaggio_inviato(token, chat, esito),
                     self._telegram_fallito(self.esito_messaggio))

    def _messaggio_inviato(self, token: str, chat: str, esito) -> None:
        self._occupato(False)
        if esito.consegnato:
            self._telegram_provato = (token, chat)
            self._prova_telegram_inviata = True
            _esito(self.esito_messaggio, "Messaggio inviato: controlla che sia arrivato nel "
                                         "gruppo. Le allerte arriveranno lì.", "ok")
        else:
            _esito(self.esito_messaggio, spiega_errore_telegram(esito.dettaglio), "errore")
        self._aggiorna_avanti()

    def _prepara_riepilogo(self) -> None:
        sorgente, _ = self._sorgente_scelta()
        voci = [("Postazione", html.escape(self.postazione.text().strip()))]
        testo = html.escape(maschera_credenziali(sorgente or ""))
        if self._esito_prova is not None and sorgente == self._provata:
            e = self._esito_prova
            colore = "in bianco e nero" if e.monocromatica else "buia" if e.buia else "a colori"
            testo += f"<br>provata: {e.larghezza}×{e.altezza}, {colore}"
        else:
            testo += "<br><b>non provata</b>: controlla la barra di stato dopo l'avvio"
        voci.append(("Telecamera", testo))
        if self.direzione_dopo.isChecked():
            voci.append(("Direzione", "<b>da indicare</b> in Impostazioni, Telecamere: "
                                      "fino ad allora la direzione delle allerte è sbagliata"))
        else:
            azimut = self.azimut.value()
            voci.append(("Direzione", f"campo visivo {self.campo_visivo.value():.0f}°, "
                                      f"centro verso {gradi(azimut)}° ({punto_cardinale(azimut)})"))
        config = self._motore.config
        if not self.salta_telegram.isChecked() and self._telegram_pronto():
            _, nome = self._chat_scelta()
            voci.append(("Telegram", html.escape(nome) + (", messaggio di prova inviato"
                                                          if self._prova_telegram_inviata
                                                          else ", già attivo")))
        elif config.invio_attivo and config.telegram_token and config.telegram_chat_id:
            voci.append(("Telegram", f"invariato: le allerte vanno alla chat "
                                     f"{html.escape(config.telegram_chat_id)}"))
        else:
            voci.append(("Telegram", "<b>non configurato</b>: le allerte restano solo in "
                                     "VESTA e nessuno viene avvisato"))
        self.testo_riepilogo.setText("<br><br>".join(
            f"<b>{titolo}</b>&nbsp;&nbsp;{valore}" for titolo, valore in voci))

    def configurazione_nuova(self) -> Config:
        config = self._motore.config
        sorgente, errore = self._sorgente_scelta()
        if sorgente is None:
            raise ValueError(errore)
        prima = config.telecamere[0]
        # le zone escluse sono disegnate su un'inquadratura: con una telecamera
        # diversa escluderebbero punti a caso
        telecamera = replace(prima, sorgente=sorgente, attiva=True,
                             zone_escluse=(prima.zone_escluse if sorgente == prima.sorgente
                                           else []))
        if not self.direzione_dopo.isChecked():
            telecamera = replace(telecamera, campo_visivo_gradi=self.campo_visivo.value(),
                                 azimut_centro=self.azimut.value())
        dati = {
            "postazione": self.postazione.text().strip(),
            "telecamere": [asdict(t) for t in [telecamera, *config.telecamere[1:]]],
            "configurazione_completata": True,
        }
        if not self.salta_telegram.isChecked() and self._telegram_pronto():
            chat, _ = self._chat_scelta()
            dati.update(telegram_token=self.token.text().strip(), telegram_chat_id=chat,
                        invio_attivo=True)
        nuova = Config(**vars(config))
        nuova.aggiorna(dati)
        return nuova

    def _salva_e_avvia(self) -> None:
        try:
            nuova = self.configurazione_nuova()
        except ValueError as errore:
            _esito(self.esito_salvataggio, str(errore), "errore")
            return
        try:
            da_riavviare = self._motore.applica_config(nuova)
            nuova.salva()
        except Exception as errore:
            log.exception("configurazione guidata: salvataggio non riuscito")
            _esito(self.esito_salvataggio, f"Impostazioni non salvate: {errore}", "errore")
            return
        self._salvata = True
        self.annulla.setText("Chiudi")
        if self._motore.attivo and not da_riavviare:
            self.accept()
            return
        avvio = self._motore.riavvia if self._motore.attivo else self._motore.avvia
        _esito(self.esito_salvataggio, "Impostazioni salvate. Avvio della sorveglianza…")
        self._occupato(True)
        self._esegui(avvio, lambda _: self.accept(), self._avvio_fallito)

    def _avvio_fallito(self, errore: str) -> None:
        self._occupato(False)
        _esito(self.esito_salvataggio,
               f"Impostazioni salvate, ma la sorveglianza non è partita: {errore}. Nella "
               f"pagina Sorveglianza premi Avvia sorveglianza; il dettaglio è nel registro.",
               "errore")

    def done(self, risultato: int) -> None:
        # un'operazione ancora in corso non deve aggiornare una finestra chiusa
        self._chiuso = True
        super().done(risultato)


def apri(motore: Supervisore, genitore: Optional[QWidget] = None) -> bool:
    finestra = ConfigurazioneGuidata(motore, genitore)
    return finestra.exec() == QDialog.Accepted
