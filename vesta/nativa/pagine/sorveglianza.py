#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import html
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QThreadPool, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QVBoxLayout, QWidget,
)

from .. import stato as statomod
from ..esecutore import EsecutoreComando
from ..stile import S1, S2, S3, S4, S5, Palette, applica_ombra, imposta_spaziatura
from ..widget.colonna import Colonna
from ..widget.vista_fotogramma import VistaFotogramma, ContenitoreProporzionato
from ...config import CARTELLA_DATI, da_configurare
from ...motore import Supervisore


def _dimostrazioni_disponibili() -> List[Tuple[str, int]]:
    radice = CARTELLA_DATI / "figlib"
    if not radice.is_dir():
        return []
    trovate = []
    for c in sorted(radice.glob("*")):
        if c.is_dir():
            numero = len(list(c.glob("*.jpg")))
            if numero:
                trovate.append((c.name, numero))
    return trovate


class _IndicatoreNumerico(QFrame):
    def __init__(self, nome: str, descrizione_predefinita: str, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._descrizione_predefinita = descrizione_predefinita
        self._nome_testo = nome
        applica_ombra(self, palette, "sm")
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S4, S3, S4, S3)
        disposizione.setSpacing(S1)
        self._nome = QLabel(nome.upper(), self)
        self._nome.setObjectName("CardTitolo")
        imposta_spaziatura(self._nome, 0.14)
        self._valore = QLabel("—", self)
        self._valore.setObjectName("CardValore")
        self._descrizione = QLabel(descrizione_predefinita, self)
        self._descrizione.setObjectName("CardDescrizione")
        self._descrizione.setWordWrap(True)
        disposizione.addWidget(self._nome)
        disposizione.addWidget(self._valore)
        disposizione.addWidget(self._descrizione)

    def imposta_nome(self, testo: str) -> None:
        self._nome_testo = testo
        self._nome.setText(testo.upper())

    def imposta(self, valore: str, descrizione: Optional[str] = None, stato: str = "") -> None:
        self._valore.setText(valore)
        self._descrizione.setText(descrizione if descrizione is not None else self._descrizione_predefinita)
        # tre QLabel separate arrivano allo screen reader come tre stringhe scollegate
        self.setAccessibleName(self._nome_testo)
        self.setAccessibleDescription(f"{valore}: {self._descrizione.text()}")
        self._valore.setProperty("stato", stato)
        self._valore.style().unpolish(self._valore)
        self._valore.style().polish(self._valore)


def _crea_avviso(testo: str, grave: bool = False) -> QFrame:
    riquadro = QFrame()
    riquadro.setObjectName("AvvisoGrave" if grave else "Avviso")
    disposizione = QVBoxLayout(riquadro)
    disposizione.setContentsMargins(S3, S2, S3, S2)
    etichetta = QLabel(testo)
    etichetta.setWordWrap(True)
    # RichText: tutto quello che entra qui va passato per html.escape
    etichetta.setTextFormat(Qt.RichText)
    disposizione.addWidget(etichetta)
    return riquadro


class PaginaSorveglianza(QWidget):
    comandoEseguito = Signal()
    configurazioneGuidataRichiesta = Signal()

    def __init__(self, motore: Supervisore, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._didascalia_fotogramma = ""
        self._dimostrazione_nome = None
        self._jpeg_segnalazione: Optional[bytes] = None
        self._sorveglianza_attiva = True

        esterno = QVBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        colonna = Colonna(spaziatura=S3, larghezza_massima=0)
        esterno.addWidget(colonna)
        radice = colonna.disposizione

        self._avvisi_contenitore = QVBoxLayout()
        self._avvisi_contenitore.setSpacing(S2)
        radice.addLayout(self._avvisi_contenitore)

        scena = QHBoxLayout()
        scena.setSpacing(S5)
        radice.addLayout(scena, 1)

        colonna_sinistra = QVBoxLayout()
        colonna_sinistra.setSpacing(S2)
        self._riga_telecamera = QWidget()
        riga_tel = QHBoxLayout(self._riga_telecamera)
        riga_tel.setContentsMargins(0, 0, 0, 0)
        riga_tel.setSpacing(S2)
        riga_tel.addWidget(QLabel("Telecamera", objectName="CardDescrizione"), 0)
        self._scelta_telecamera = QComboBox()
        riga_tel.addWidget(self._scelta_telecamera, 1)
        self._riga_telecamera.setVisible(False)
        self._nomi_telecamere: List[str] = []
        colonna_sinistra.addWidget(self._riga_telecamera, 0)
        self._vista = VistaFotogramma(palette)
        applica_ombra(self._vista, palette, "md")
        colonna_sinistra.addWidget(ContenitoreProporzionato(self._vista), 1)
        self._barra_marcatura = QWidget()
        barra = QHBoxLayout(self._barra_marcatura)
        barra.setContentsMargins(0, 0, 0, 0)
        barra.setSpacing(S2)
        self._aiuto_marcatura = QLabel("trascina il rettangolo sulla zona del fumo, o usa le frecce")
        self._aiuto_marcatura.setObjectName("CardDescrizione")
        self._btn_invia_segnalazione = QPushButton("Invia segnalazione")
        self._btn_invia_segnalazione.setObjectName("Primario")
        self._btn_ridisegna = QPushButton("Ridisegna")
        self._btn_annulla_segnalazione = QPushButton("Annulla")
        barra.addWidget(self._aiuto_marcatura, 1)
        for b in (self._btn_ridisegna, self._btn_annulla_segnalazione,
                  self._btn_invia_segnalazione):
            barra.addWidget(b, 0)
        self._barra_marcatura.setVisible(False)
        colonna_sinistra.addWidget(self._barra_marcatura, 0)

        self._riga_stato = QLabel("")
        self._riga_stato.setObjectName("RigaStato")
        self._riga_stato.setTextFormat(Qt.RichText)
        self._riga_stato.setWordWrap(True)
        colonna_sinistra.addWidget(self._riga_stato, 0)
        scena.addLayout(colonna_sinistra, 2)

        colonna_destra = QVBoxLayout()
        colonna_destra.setSpacing(S3)
        self._ind_persistenza = _IndicatoreNumerico("Persistenza", "rilevamenti nella stessa zona", palette)
        self._ind_verifica = _IndicatoreNumerico("Verifica temporale", "crescita e salita del fumo", palette)
        self._ind_allerte = _IndicatoreNumerico("Allerte", "ultimi 7 giorni", palette)
        for indicatore in (self._ind_persistenza, self._ind_verifica, self._ind_allerte):
            colonna_destra.addWidget(indicatore)

        colonna_destra.addSpacing(S2)

        self._btn_sorveglianza = QPushButton("Ferma sorveglianza")
        colonna_destra.addWidget(self._btn_sorveglianza)

        comandi = QHBoxLayout()
        comandi.setSpacing(S2)
        self._btn_ciclo = QPushButton("Analizza adesso")
        self._btn_pausa = QPushButton("Sospendi notifiche")
        self._btn_telegram = QPushButton("Messaggio di prova")
        for b in (self._btn_ciclo, self._btn_pausa, self._btn_telegram):
            comandi.addWidget(b, 1)
        colonna_destra.addLayout(comandi)

        self._btn_segnalazione = QPushButton("Segnalazione manuale")
        colonna_destra.addWidget(self._btn_segnalazione)

        self._esito = QLabel("")
        self._esito.setObjectName("CardDescrizione")
        self._esito.setWordWrap(True)
        colonna_destra.addWidget(self._esito)

        self._riga_dimostrazione = QWidget()
        riga_dim = QVBoxLayout(self._riga_dimostrazione)
        riga_dim.setContentsMargins(0, S3, 0, 0)
        riga_dim.setSpacing(S2)
        divisore = QFrame()
        divisore.setObjectName("Divisore")
        riga_dim.addWidget(divisore)
        riga_dim.addWidget(QLabel("Riproduci un incendio registrato", objectName="CardDescrizione"))
        scelta_e_pulsante = QHBoxLayout()
        scelta_e_pulsante.setSpacing(S2)
        self._scelta_dimostrazione = QComboBox()
        self._btn_dimostrazione = QPushButton("Dimostrazione")
        scelta_e_pulsante.addWidget(self._scelta_dimostrazione, 1)
        scelta_e_pulsante.addWidget(self._btn_dimostrazione, 0)
        riga_dim.addLayout(scelta_e_pulsante)
        self._riga_dimostrazione.setVisible(False)
        colonna_destra.addWidget(self._riga_dimostrazione)

        colonna_destra.addStretch(1)
        scena.addLayout(colonna_destra, 1)

        self._btn_sorveglianza.clicked.connect(self._alterna_sorveglianza)
        self._btn_ciclo.clicked.connect(lambda: self._comando("ciclo", self._motore.esegui_ciclo_subito))
        self._btn_pausa.clicked.connect(self._alterna_notifiche)
        self._btn_telegram.clicked.connect(
            lambda: self._comando("prova_telegram", lambda: self._motore.notificatore.invia_prova().dettaglio))
        self._btn_dimostrazione.clicked.connect(self._alterna_dimostrazione)
        self._scelta_dimostrazione.currentIndexChanged.connect(self._testo_dimostrazione)
        self._scelta_telecamera.currentIndexChanged.connect(self._cambia_telecamera)
        self._btn_segnalazione.clicked.connect(self._inizia_segnalazione)
        self._btn_ridisegna.clicked.connect(self._ridisegna_rettangolo)
        self._btn_annulla_segnalazione.clicked.connect(self._chiudi_marcatura)
        self._btn_invia_segnalazione.clicked.connect(self._invia_segnalazione)
        self._vista.rettangoloTracciato.connect(
            lambda: self._btn_invia_segnalazione.setEnabled(True))

        self._imposta_accessibilita()
        self._carica_dimostrazioni()


    def _imposta_accessibilita(self) -> None:
        self._vista.setAccessibleName("Ultimo fotogramma analizzato")
        self._riga_stato.setAccessibleName("Dati del fotogramma")
        self._esito.setAccessibleName("Esito dell'ultimo comando")
        self._scelta_dimostrazione.setAccessibleName("Sequenza di incendio da riprodurre")
        self._scelta_telecamera.setAccessibleName("Telecamera visualizzata")
        self._scelta_telecamera.setAccessibleDescription(
            "Seleziona la telecamera da visualizzare: la sorveglianza prosegue su tutte")
        for pulsante, aiuto in (
            (self._btn_sorveglianza, "Avvia o ferma il ciclo di analisi dei fotogrammi"),
            (self._btn_ciclo, "Analizza subito un fotogramma senza attendere il ciclo successivo"),
            (self._btn_pausa, "I rilevamenti proseguono, ma VESTA non invia notifiche"),
            (self._btn_telegram, "Invia un messaggio di prova per verificare Telegram"),
            (self._btn_dimostrazione, "Riproduce un incendio registrato al posto della telecamera"),
            (self._btn_segnalazione, "Invia un'allerta manuale indicando la zona sull'immagine"),
            (self._btn_invia_segnalazione, "Invia l'allerta con il rettangolo tracciato"),
            (self._btn_ridisegna, "Cancella il rettangolo per tracciarlo di nuovo"),
            (self._btn_annulla_segnalazione, "Annulla la segnalazione senza inviare nulla"),
        ):
            pulsante.setFocusPolicy(Qt.StrongFocus)
            pulsante.setToolTip(aiuto)
            pulsante.setAccessibleDescription(aiuto)
        ordine = (self._btn_sorveglianza, self._btn_ciclo, self._btn_pausa,
                  self._btn_telegram, self._btn_segnalazione,
                  self._scelta_dimostrazione, self._btn_dimostrazione)
        for prima, dopo in zip(ordine, ordine[1:]):
            self.setTabOrder(prima, dopo)

    def _comando(self, nome: str, funzione, *, pulsante: Optional[QPushButton] = None) -> None:
        pulsanti = [self._btn_sorveglianza, self._btn_ciclo, self._btn_pausa,
                    self._btn_telegram, self._btn_dimostrazione, self._btn_segnalazione]
        for b in pulsanti:
            b.setEnabled(False)
        self._esito.setText("…")

        esecutore = EsecutoreComando(funzione)

        def _finito(risultato: Any) -> None:
            for b in pulsanti:
                b.setEnabled(True)
            self._esito.setText(str(risultato) if isinstance(risultato, str) and risultato else "completato")
            self.comandoEseguito.emit()

        def _fallito(errore: str) -> None:
            for b in pulsanti:
                b.setEnabled(True)
            self._esito.setText(errore)
            self.comandoEseguito.emit()

        esecutore.segnali.finito.connect(_finito)
        esecutore.segnali.fallito.connect(_fallito)
        QThreadPool.globalInstance().start(esecutore)

    def _cambia_telecamera(self) -> None:
        nome = self._scelta_telecamera.currentData()
        if nome:
            self._motore.telecamera_selezionata = nome
            # la marcatura si riferisce al fotogramma precedente: lasciarla aperta
            # invierebbe l'allerta con il rettangolo su un'altra inquadratura
            self._chiudi_marcatura()

    def _aggiorna_telecamere(self, voci: List[Dict[str, Any]], selezionata) -> None:
        nomi = [str(v.get("nome")) for v in voci if v.get("nome")]
        if nomi != self._nomi_telecamere:
            self._nomi_telecamere = nomi
            self._scelta_telecamera.blockSignals(True)
            self._scelta_telecamera.clear()
            for nome in nomi:
                self._scelta_telecamera.addItem(nome, nome)
            self._scelta_telecamera.blockSignals(False)
        self._riga_telecamera.setVisible(len(nomi) > 1)
        indice = self._scelta_telecamera.findData(selezionata)
        if indice >= 0 and indice != self._scelta_telecamera.currentIndex():
            self._scelta_telecamera.blockSignals(True)
            self._scelta_telecamera.setCurrentIndex(indice)
            self._scelta_telecamera.blockSignals(False)

    def _alterna_sorveglianza(self) -> None:
        if self._sorveglianza_attiva:
            self._comando("ferma", self._motore.ferma)
        elif da_configurare(self._motore.config):
            # avviare adesso vorrebbe dire sorvegliare la webcam del PC
            self.configurazioneGuidataRichiesta.emit()
        else:
            self._comando("avvia", self._motore.avvia)

    def _alterna_notifiche(self) -> None:
        sospendi = not self._motore.config.notifiche_sospese

        def _applica() -> str:
            self._motore.config.notifiche_sospese = sospendi
            self._motore.config.salva()
            return "notifiche sospese" if sospendi else "notifiche riattivate"

        self._comando("pausa", _applica)

    def _carica_dimostrazioni(self) -> None:
        sequenze = _dimostrazioni_disponibili()
        if not sequenze:
            return
        # ripopolarla a ogni aggiornamento azzererebbe la voce che l'utente sta selezionando
        presenti = [self._scelta_dimostrazione.itemData(i)
                    for i in range(self._scelta_dimostrazione.count())]
        if presenti != [nome for nome, _ in sequenze]:
            scelto = self._scelta_dimostrazione.currentData()
            self._scelta_dimostrazione.clear()
            for nome, numero in sequenze:
                self._scelta_dimostrazione.addItem(f"{nome} · {numero} fotogrammi", nome)
            if scelto:
                self._scelta_dimostrazione.setCurrentIndex(
                    max(0, self._scelta_dimostrazione.findData(scelto)))
        self._riga_dimostrazione.setVisible(True)

    def _inizia_segnalazione(self) -> None:
        jpeg = self._motore.ultimo_jpeg_senza_riquadro or self._motore.ultimo_jpeg
        if not jpeg:
            self._esito.setText("nessun fotogramma disponibile per la segnalazione")
            return
        righe = ["Stai per inviare un'allerta reale su Telegram, con l'immagine e la zona indicata.",
                 "", "Dopo la conferma, trascina il rettangolo sulla zona del fumo "
                    "(oppure usa le frecce della tastiera)."]
        if self._motore.config.notifiche_sospese:
            righe.insert(1, "Le notifiche sono sospese, ma la segnalazione "
                            "manuale parte lo stesso.")
        if QMessageBox.question(self, "Inviare una segnalazione manuale?",
                                "\n".join(righe),
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        self._jpeg_segnalazione = jpeg
        self._btn_invia_segnalazione.setEnabled(False)
        self._btn_segnalazione.setEnabled(False)
        self._barra_marcatura.setVisible(True)
        self._vista.inizia_marcatura()

    def _ridisegna_rettangolo(self) -> None:
        self._vista.azzera_rettangolo()
        self._btn_invia_segnalazione.setEnabled(False)

    def _chiudi_marcatura(self) -> None:
        self._vista.ferma_marcatura()
        self._barra_marcatura.setVisible(False)
        self._btn_segnalazione.setEnabled(True)
        self._jpeg_segnalazione = None

    def _invia_segnalazione(self) -> None:
        rettangolo = self._vista.rettangolo_normalizzato()
        jpeg = self._jpeg_segnalazione
        if not rettangolo or not jpeg:
            return
        self._chiudi_marcatura()
        self._comando("segnalazione", lambda: self._motore.segnalazione_manuale(rettangolo, jpeg))

    def _testo_dimostrazione(self) -> None:
        in_corso = self._dimostrazione_nome
        if not in_corso:
            testo = "Dimostrazione"
            aiuto = "Riproduce un incendio registrato al posto della telecamera"
        elif self._scelta_dimostrazione.currentData() == in_corso:
            testo = "Chiudi dimostrazione"
            aiuto = "Torna alla telecamera"
        else:
            testo = "Cambia dimostrazione"
            aiuto = "Passa direttamente all'altra sequenza, senza chiudere questa"
        self._btn_dimostrazione.setText(testo)
        self._btn_dimostrazione.setAccessibleName(testo)
        self._btn_dimostrazione.setAccessibleDescription(aiuto)
        self._btn_dimostrazione.setToolTip(aiuto)

    def _alterna_dimostrazione(self) -> None:
        nome = self._scelta_dimostrazione.currentData()
        in_corso = self._dimostrazione_nome
        if in_corso and nome == in_corso:
            self._comando("dimostrazione", lambda: self._motore.dimostrazione(None)
                          or "dimostrazione chiusa, ripristinata la telecamera")
            return
        if not nome:
            return
        if in_corso:
            titolo = "Cambiare sequenza?"
            domanda = (f"Chiudere {in_corso} e passare a {nome}?" + "\n\n"
                       "La riproduzione riparte dall'inizio della nuova sequenza.")
        else:
            titolo = "Avviare la dimostrazione?"
            domanda = (f"Riprodurre l'incendio registrato {nome}?" + "\n\n"
                       "La sorveglianza della telecamera resta sospesa fino alla "
                       "chiusura della dimostrazione, e le allerte arrivano "
                       "davvero su Telegram.")
        if QMessageBox.question(self, titolo, domanda,
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        radice = (CARTELLA_DATI / "figlib").resolve()
        cartella = str((radice / nome).resolve())
        self._comando("dimostrazione", lambda: self._motore.dimostrazione(cartella)
                      or f"dimostrazione avviata: {nome}")


    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette

    def aggiorna(self, s: Dict[str, Any]) -> None:
        self._aggiorna_telecamere(s.get("telecamere") or [], s.get("telecamera_selezionata"))
        so = s.get("soglie") or {}
        e = s.get("ultimo_evento") or {}
        r7 = s.get("riepilogo") or {}

        # le sequenze si possono scaricare con il programma aperto: si ricontrolla
        # finché non ne compare una
        if not self._riga_dimostrazione.isVisible():
            self._carica_dimostrazioni()

        avvisi: List[Tuple[str, bool]] = []
        if s.get("simulato"):
            avvisi.append(("<b>Rilevatore simulato attivo.</b> Non rileva incendi reali. "
                           "Scaricare i pesi con <code>vesta.py scarica --pesi</code>.", False))
        modo = (s.get("soglie") or {}).get("modo_verifica")
        if modo == "disattivata":
            avvisi.append(("<b>Verifica temporale disattivata.</b> L'allerta parte "
                           "appena la persistenza conferma: restano il filtro K di N "
                           "e lo scarto degli oggetti fermi.", True))
        elif modo == "scadenza_anche_statico":
            avvisi.append(("<b>La scadenza della verifica temporale vale anche senza "
                           "variazioni.</b> Un oggetto fermo confermato dalla "
                           "persistenza può generare un'allerta.", True))
        if s.get("notifiche_sospese"):
            avvisi.append(("<b>Notifiche sospese.</b> I rilevamenti proseguono ma "
                           "nessuna notifica viene inviata.", False))
        if not s.get("invio_attivo"):
            avvisi.append(("<b>Invio Telegram disattivato.</b> Le allerte vengono "
                           "solo registrate.", False))
        if (s.get("errori_consecutivi") or 0) >= 3:
            avvisi.append((f"<b>Telecamera non raggiungibile da {s['errori_consecutivi']} cicli:</b> "
                           f"{html.escape(str(s.get('ultimo_errore') or '?'))}", True))
        for voce in s.get("telecamere") or []:
            nome = str(voce.get("nome") or "")
            if nome == s.get("telecamera_selezionata"):
                continue
            if (voce.get("errori_consecutivi") or 0) >= 3:
                avvisi.append((f"<b>{html.escape(nome)} non raggiungibile da "
                               f"{voce['errori_consecutivi']} cicli:</b> "
                               f"{html.escape(str(voce.get('ultimo_errore') or '?'))}",
                               True))
        if s.get("dimostrazione"):
            avvisi.insert(0, (f"<b>DIMOSTRAZIONE in corso: {s['dimostrazione']}.</b> "
                              "Riproduzione di un incendio registrato: la sorveglianza "
                              "della telecamera è sospesa fino alla chiusura della "
                              "dimostrazione.", True))
        self._ridisegna_avvisi(avvisi)

        k = so.get("k", 3)
        conteggio = e.get("conteggio") or 0
        self._ind_persistenza.imposta(
            f"{conteggio} / {k}",
            f"rilevamenti nella stessa zona, entro {so.get('n', '?')} min",
            "allerta" if conteggio >= k else ("attenzione" if conteggio else ""))

        punteggio = e.get("punteggio_verifica")
        punteggio_calcolato = punteggio is not None
        # niente `or 1`: una soglia 0.0 è valida e lasciava l'indicatore spento
        soglia_verifica = so.get("verifica")
        self._ind_verifica.imposta(
            _formatta_numero(punteggio) if punteggio_calcolato else "—",
            f"soglia {_formatta_numero(soglia_verifica)}, crescita e salita del fumo",
            "allerta" if (punteggio_calcolato
                          and punteggio >= (soglia_verifica if soglia_verifica is not None else 1))
            else ("attenzione" if punteggio_calcolato else ""))

        fino_a = s.get("pausa_allerte_fino")
        adesso = statomod.istante_motore(s)
        in_pausa = False
        if fino_a:
            try:
                from datetime import datetime
                in_pausa = datetime.fromisoformat(fino_a) > adesso
            except ValueError:
                pass
        if in_pausa:
            from datetime import datetime
            minuti = max(1, round((datetime.fromisoformat(fino_a) - adesso).total_seconds() / 60))
            self._ind_allerte.imposta_nome("Prossimo avviso")
            self._ind_allerte.imposta(f"fra {minuti}′", "allerta già inviata, pausa in corso", "allerta")
        else:
            self._ind_allerte.imposta_nome("Allerte")
            self._ind_allerte.imposta(
                str(r7.get("allerte", "—")),
                f"ultimi 7 giorni, {r7.get('allerte_al_giorno', 0)} al giorno", "")

        parti = []
        if e.get("stato"):
            testo, _classe = statomod.etichetta_evento(e)
            parti.append(f"<b>{testo}</b>")
        if e.get("confidenza_rilevatore") is not None:
            parti.append(f"rilevatore {_formatta_numero(e.get('confidenza_rilevatore'))}")
        if e.get("punteggio_verifica") is not None:
            parti.append(f"verifica {_formatta_numero(e.get('punteggio_verifica'))}")
        if e.get("azimut") is not None:
            parti.append(f"azimut {statomod.gradi(e['azimut'])}° {statomod.punto_cardinale(e['azimut'])}")
        self._didascalia_fotogramma = " ".join(parti)

        src = s.get("sorgente") or {}
        tg = s.get("telegram") or {}
        fase = s.get("stato") if s.get("attivo") else "fermo"
        voci = [
            ("telecamera", f'<span style="color:{self._palette.pericolo};">'
                           f'{html.escape(str(src["ultimo_errore"]))}</span>'
                if src.get("ultimo_errore") else f'<span style="color:{self._palette.successo};">regolare</span>'),
            ("intervallo", f"<b>1</b> fotogramma ogni <b>{s.get('intervallo_secondi', 60)}</b> s"),
            ("stato", f"{fase} · ciclo <b>{s.get('cicli', 0)}</b>"),
            ("inferenza", f"<b>{s.get('ms_inferenza', '—')}</b> ms"),
            ("memoria", f"<b>{s['memoria_mb']}</b> MB" if s.get("memoria_mb") else "—"),
            ("prossimo ciclo", f"<b>{_ora(s.get('prossimo_ciclo'))}</b>"),
            ("telegram", (f'<span style="color:{self._palette.successo};">attivo</span>'
                          if tg.get("invio_attivo") else
                          f'<span style="color:{self._palette.attenzione};">invio disattivato</span>')
                if tg.get("configurato") else
                f'<span style="color:{self._palette.pericolo};">non configurato</span>'),
        ]
        self._riga_stato.setText("&nbsp;&nbsp;·&nbsp;&nbsp;".join(
            f'<span style="color:{self._palette.testo_terziario};">{et}</span> {v}' for et, v in voci))

        self._sorveglianza_attiva = bool(s.get("attivo"))
        testo_pulsante = "Ferma sorveglianza" if self._sorveglianza_attiva else "Avvia sorveglianza"
        self._btn_sorveglianza.setAccessibleName(testo_pulsante)
        self._btn_sorveglianza.setText(testo_pulsante)
        self._btn_sorveglianza.setObjectName("" if self._sorveglianza_attiva else "Primario")
        self._btn_sorveglianza.style().unpolish(self._btn_sorveglianza)
        self._btn_sorveglianza.style().polish(self._btn_sorveglianza)
        self._btn_ciclo.setEnabled(self._sorveglianza_attiva)
        self._btn_pausa.setText("Riattiva notifiche" if s.get("notifiche_sospese") else "Sospendi notifiche")
        self._dimostrazione_nome = s.get("dimostrazione") or None
        self._testo_dimostrazione()

    def aggiorna_immagine(self, jpeg: Optional[bytes]) -> None:
        self._vista.imposta_jpeg(jpeg, self._didascalia_fotogramma)

    def _ridisegna_avvisi(self, avvisi: List[Tuple[str, bool]]) -> None:
        while self._avvisi_contenitore.count():
            elemento = self._avvisi_contenitore.takeAt(0)
            widget = elemento.widget()
            if widget:
                # setParent(None) prima di deleteLater: staccato subito, distrutto poi
                widget.setParent(None)
                widget.deleteLater()
        for testo, grave in avvisi:
            self._avvisi_contenitore.addWidget(_crea_avviso(testo, grave))


def _formatta_numero(v: Any, decimali: int = 2) -> str:
    if v is None or v == "":
        return "—"
    return f"{float(v):.{decimali}f}".replace(".", ",")


def _ora(iso: Optional[str]) -> str:
    if not iso:
        return "—"
    try:
        return iso.split("T", 1)[1][:8]
    except (IndexError, AttributeError):
        return str(iso)
