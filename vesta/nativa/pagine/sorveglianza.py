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
from ..lavoro import ComandoWorker
from ..stile import S1, S2, S3, S4, S5, Palette, applica_ombra, spazia
from ..widget.colonna import Colonna
from ..widget.cornice import Cornice, RiquadroProporzionato
from ...config import CARTELLA_DATI
from ...motore import Supervisore


def _dimostrazioni_disponibili() -> List[Tuple[str, int]]:
    radice = CARTELLA_DATI / "figlib"
    if not radice.is_dir():
        return []
    trovate = []
    for c in sorted(radice.glob("*")):
        if c.is_dir():
            quante = len(list(c.glob("*.jpg")))
            if quante:
                trovate.append((c.name, quante))
    return trovate


class _Numero(QFrame):
    def __init__(self, nome: str, sotto_predefinito: str, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._sotto_predefinito = sotto_predefinito
        self._nome_testo = nome
        applica_ombra(self, palette, "sm")
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S4, S3, S4, S3)
        disposizione.setSpacing(S1)
        self._nome = QLabel(nome.upper(), self)
        self._nome.setObjectName("CardTitolo")
        spazia(self._nome, 0.14)
        self._valore = QLabel("—", self)
        self._valore.setObjectName("CardValore")
        self._sotto = QLabel(sotto_predefinito, self)
        self._sotto.setObjectName("CardSotto")
        self._sotto.setWordWrap(True)
        disposizione.addWidget(self._nome)
        disposizione.addWidget(self._valore)
        disposizione.addWidget(self._sotto)

    def imposta_nome(self, testo: str) -> None:
        self._nome_testo = testo
        self._nome.setText(testo.upper())

    def imposta(self, valore: str, sotto: Optional[str] = None, stato: str = "") -> None:
        self._valore.setText(valore)
        self._sotto.setText(sotto if sotto is not None else self._sotto_predefinito)
        # tre QLabel sciolte arrivano al lettore di schermo come tre stringhe scollegate
        self.setAccessibleName(self._nome_testo)
        self.setAccessibleDescription(f"{valore}: {self._sotto.text()}")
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

    def __init__(self, motore: Supervisore, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._didascalia_corrente = ""
        self._dimostrazione_nome = None
        self._jpeg_segnalazione: Optional[bytes] = None
        self._vigilanza_attiva = True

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
        riga_tel.addWidget(QLabel("Telecamera", objectName="CardSotto"), 0)
        self._scelta_telecamera = QComboBox()
        riga_tel.addWidget(self._scelta_telecamera, 1)
        self._riga_telecamera.setVisible(False)
        self._nomi_telecamere: List[str] = []
        colonna_sinistra.addWidget(self._riga_telecamera, 0)
        self._cornice = Cornice(palette)
        applica_ombra(self._cornice, palette, "md")
        colonna_sinistra.addWidget(RiquadroProporzionato(self._cornice), 1)
        self._barra_marcatura = QWidget()
        barra = QHBoxLayout(self._barra_marcatura)
        barra.setContentsMargins(0, 0, 0, 0)
        barra.setSpacing(S2)
        self._aiuto_marcatura = QLabel("trascina il rettangolo sulla zona del fumo, o usa le frecce")
        self._aiuto_marcatura.setObjectName("CardSotto")
        self._btn_invia_segnalazione = QPushButton("Invia segnalazione")
        self._btn_invia_segnalazione.setObjectName("Primario")
        self._btn_rifai = QPushButton("Rifai")
        self._btn_annulla_segnalazione = QPushButton("Annulla")
        barra.addWidget(self._aiuto_marcatura, 1)
        for b in (self._btn_rifai, self._btn_annulla_segnalazione,
                  self._btn_invia_segnalazione):
            barra.addWidget(b, 0)
        self._barra_marcatura.setVisible(False)
        colonna_sinistra.addWidget(self._barra_marcatura, 0)

        self._striscia = QLabel("")
        self._striscia.setObjectName("Striscia")
        self._striscia.setTextFormat(Qt.RichText)
        self._striscia.setWordWrap(True)
        colonna_sinistra.addWidget(self._striscia, 0)
        scena.addLayout(colonna_sinistra, 2)

        colonna_destra = QVBoxLayout()
        colonna_destra.setSpacing(S3)
        self._n_persistenza = _Numero("Persistenza", "rilevazioni nella stessa zona", palette)
        self._n_verifica = _Numero("Verifica fisica", "il fumo sale e cresce", palette)
        self._n_allerte = _Numero("Allerte", "ultimi 7 giorni", palette)
        for card in (self._n_persistenza, self._n_verifica, self._n_allerte):
            colonna_destra.addWidget(card)

        colonna_destra.addSpacing(S2)

        self._btn_vigilanza = QPushButton("Ferma vigilanza")
        colonna_destra.addWidget(self._btn_vigilanza)

        comandi = QHBoxLayout()
        comandi.setSpacing(S2)
        self._btn_ciclo = QPushButton("Analizza adesso")
        self._btn_pausa = QPushButton("Sospendi notifiche")
        self._btn_telegram = QPushButton("Prova Telegram")
        for b in (self._btn_ciclo, self._btn_pausa, self._btn_telegram):
            comandi.addWidget(b, 1)
        colonna_destra.addLayout(comandi)

        self._btn_segnala = QPushButton("Segnala a mano")
        colonna_destra.addWidget(self._btn_segnala)

        self._esito = QLabel("")
        self._esito.setObjectName("CardSotto")
        self._esito.setWordWrap(True)
        colonna_destra.addWidget(self._esito)

        self._riga_dimostrazione = QWidget()
        riga_dim = QVBoxLayout(self._riga_dimostrazione)
        riga_dim.setContentsMargins(0, S3, 0, 0)
        riga_dim.setSpacing(S2)
        divisore = QFrame()
        divisore.setObjectName("Divisore")
        riga_dim.addWidget(divisore)
        riga_dim.addWidget(QLabel("Rigioca un incendio vero", objectName="CardSotto"))
        scelta_e_bottone = QHBoxLayout()
        scelta_e_bottone.setSpacing(S2)
        self._scelta_dimostrazione = QComboBox()
        self._btn_dimostrazione = QPushButton("Dimostrazione")
        scelta_e_bottone.addWidget(self._scelta_dimostrazione, 1)
        scelta_e_bottone.addWidget(self._btn_dimostrazione, 0)
        riga_dim.addLayout(scelta_e_bottone)
        self._riga_dimostrazione.setVisible(False)
        colonna_destra.addWidget(self._riga_dimostrazione)

        colonna_destra.addStretch(1)
        scena.addLayout(colonna_destra, 1)

        self._btn_vigilanza.clicked.connect(self._alterna_vigilanza)
        self._btn_ciclo.clicked.connect(lambda: self._comando("ciclo", self._motore.forza_ciclo))
        self._btn_pausa.clicked.connect(self._alterna_pausa)
        self._btn_telegram.clicked.connect(
            lambda: self._comando("prova_telegram", lambda: self._motore.notificatore.prova().dettaglio))
        self._btn_dimostrazione.clicked.connect(self._alterna_dimostrazione)
        self._scelta_dimostrazione.currentIndexChanged.connect(self._testo_dimostrazione)
        self._scelta_telecamera.currentIndexChanged.connect(self._cambia_telecamera)
        self._btn_segnala.clicked.connect(self._inizia_segnalazione)
        self._btn_rifai.clicked.connect(self._rifai_rettangolo)
        self._btn_annulla_segnalazione.clicked.connect(self._chiudi_marcatura)
        self._btn_invia_segnalazione.clicked.connect(self._invia_segnalazione)
        self._cornice.rettangoloTracciato.connect(
            lambda: self._btn_invia_segnalazione.setEnabled(True))

        self._nomi_accessibili()
        self._carica_dimostrazioni()


    def _nomi_accessibili(self) -> None:
        self._cornice.setAccessibleName("Ultimo fotogramma analizzato")
        self._striscia.setAccessibleName("Dati del fotogramma")
        self._esito.setAccessibleName("Esito dell'ultimo comando")
        self._scelta_dimostrazione.setAccessibleName("Sequenza di incendio da rigiocare")
        self._scelta_telecamera.setAccessibleName("Telecamera mostrata")
        self._scelta_telecamera.setAccessibleDescription(
            "Cambia quale telecamera si vede: la vigilanza continua su tutte")
        for bottone, aiuto in (
            (self._btn_vigilanza, "Avvia o ferma il ciclo che analizza i fotogrammi"),
            (self._btn_ciclo, "Analizza subito un fotogramma senza aspettare il giro"),
            (self._btn_pausa, "Le rilevazioni continuano ma nessuna notifica parte"),
            (self._btn_telegram, "Invia un messaggio di prova per controllare Telegram"),
            (self._btn_dimostrazione, "Rigioca un incendio vero al posto della telecamera"),
            (self._btn_segnala, "Manda tu un'allerta, marcando la zona sull'immagine"),
            (self._btn_invia_segnalazione, "Manda l'allerta con il rettangolo che hai tracciato"),
            (self._btn_rifai, "Cancella il rettangolo e ridisegnalo"),
            (self._btn_annulla_segnalazione, "Lascia perdere: non parte niente"),
        ):
            bottone.setFocusPolicy(Qt.StrongFocus)
            bottone.setToolTip(aiuto)
            bottone.setAccessibleDescription(aiuto)
        ordine = (self._btn_vigilanza, self._btn_ciclo, self._btn_pausa,
                  self._btn_telegram, self._btn_segnala,
                  self._scelta_dimostrazione, self._btn_dimostrazione)
        for prima, dopo in zip(ordine, ordine[1:]):
            self.setTabOrder(prima, dopo)

    def _comando(self, nome: str, funzione, *, bottone: Optional[QPushButton] = None) -> None:
        bottoni = [self._btn_vigilanza, self._btn_ciclo, self._btn_pausa,
                   self._btn_telegram, self._btn_dimostrazione, self._btn_segnala]
        for b in bottoni:
            b.setEnabled(False)
        self._esito.setText("…")

        worker = ComandoWorker(funzione)

        def _finito(risultato: Any) -> None:
            for b in bottoni:
                b.setEnabled(True)
            self._esito.setText(str(risultato) if isinstance(risultato, str) and risultato else "fatto")
            self.comandoEseguito.emit()

        def _fallito(errore: str) -> None:
            for b in bottoni:
                b.setEnabled(True)
            self._esito.setText(errore)
            self.comandoEseguito.emit()

        worker.segnali.finito.connect(_finito)
        worker.segnali.fallito.connect(_fallito)
        QThreadPool.globalInstance().start(worker)

    def _cambia_telecamera(self) -> None:
        nome = self._scelta_telecamera.currentData()
        if nome:
            self._motore.corrente = nome
            # la marcatura appartiene al fotogramma di prima: tenerla aperta
            # manderebbe l'allerta con il rettangolo su un'altra inquadratura
            self._chiudi_marcatura()

    def _aggiorna_telecamere(self, voci: List[Dict[str, Any]], corrente) -> None:
        nomi = [str(v.get("nome")) for v in voci if v.get("nome")]
        if nomi != self._nomi_telecamere:
            self._nomi_telecamere = nomi
            self._scelta_telecamera.blockSignals(True)
            self._scelta_telecamera.clear()
            for nome in nomi:
                self._scelta_telecamera.addItem(nome, nome)
            self._scelta_telecamera.blockSignals(False)
        self._riga_telecamera.setVisible(len(nomi) > 1)
        indice = self._scelta_telecamera.findData(corrente)
        if indice >= 0 and indice != self._scelta_telecamera.currentIndex():
            self._scelta_telecamera.blockSignals(True)
            self._scelta_telecamera.setCurrentIndex(indice)
            self._scelta_telecamera.blockSignals(False)

    def _alterna_vigilanza(self) -> None:
        if self._vigilanza_attiva:
            self._comando("ferma", self._motore.ferma)
        else:
            self._comando("avvia", self._motore.avvia)

    def _alterna_pausa(self) -> None:
        accendi = not self._motore.config.pausa_admin

        def _applica() -> str:
            self._motore.config.pausa_admin = accendi
            self._motore.config.salva()
            return "notifiche in pausa" if accendi else "notifiche riattivate"

        self._comando("pausa", _applica)

    def _carica_dimostrazioni(self) -> None:
        sequenze = _dimostrazioni_disponibili()
        if not sequenze:
            return
        # riempirla a ogni giro azzererebbe la voce scelta sotto le dita di chi sceglie
        dentro = [self._scelta_dimostrazione.itemData(i)
                  for i in range(self._scelta_dimostrazione.count())]
        if dentro != [nome for nome, _ in sequenze]:
            scelto = self._scelta_dimostrazione.currentData()
            self._scelta_dimostrazione.clear()
            for nome, quante in sequenze:
                self._scelta_dimostrazione.addItem(f"{nome} · {quante} fotogrammi", nome)
            if scelto:
                self._scelta_dimostrazione.setCurrentIndex(
                    max(0, self._scelta_dimostrazione.findData(scelto)))
        self._riga_dimostrazione.setVisible(True)

    def _inizia_segnalazione(self) -> None:
        jpeg = self._motore.ultimo_jpeg_pulito or self._motore.ultimo_jpeg
        if not jpeg:
            self._esito.setText("non c'e' ancora nessun fotogramma da segnalare")
            return
        righe = ["Parte una vera allerta su Telegram, con la foto e la zona che marchi tu.",
                 "", "Dopo aver accettato, trascina il rettangolo sulla zona del fumo "
                    "(o usa le frecce da tastiera)."]
        if self._motore.config.pausa_admin:
            righe.insert(1, "Le notifiche sono sospese, ma questa parte lo stesso: "
                            "l'hai chiesta tu.")
        if QMessageBox.question(self, "Mandare una segnalazione a mano?",
                                "\n".join(righe),
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        self._jpeg_segnalazione = jpeg
        self._btn_invia_segnalazione.setEnabled(False)
        self._btn_segnala.setEnabled(False)
        self._barra_marcatura.setVisible(True)
        self._cornice.inizia_marcatura()

    def _rifai_rettangolo(self) -> None:
        self._cornice.azzera_rettangolo()
        self._btn_invia_segnalazione.setEnabled(False)

    def _chiudi_marcatura(self) -> None:
        self._cornice.ferma_marcatura()
        self._barra_marcatura.setVisible(False)
        self._btn_segnala.setEnabled(True)
        self._jpeg_segnalazione = None

    def _invia_segnalazione(self) -> None:
        rettangolo = self._cornice.rettangolo_normalizzato()
        jpeg = self._jpeg_segnalazione
        if not rettangolo or not jpeg:
            return
        self._chiudi_marcatura()
        self._comando("segnala", lambda: self._motore.segnala_a_mano(rettangolo, jpeg))

    def _testo_dimostrazione(self) -> None:
        in_corso = self._dimostrazione_nome
        if not in_corso:
            testo = "Dimostrazione"
            aiuto = "Rigioca un incendio vero al posto della telecamera"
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
                          or "dimostrazione chiusa, si torna alla telecamera")
            return
        if not nome:
            return
        if in_corso:
            titolo = "Cambiare incendio?"
            domanda = (f"Lasciare {in_corso} e passare a {nome}?" + "\n\n"
                       "La sequenza in corso riparte da capo sulla nuova cartella.")
        else:
            titolo = "Rigiocare un incendio?"
            domanda = (f"Rigiocare l'incendio {nome}?" + "\n\n"
                       "La sorveglianza della telecamera si ferma finche' non chiudi "
                       "la dimostrazione, e le allerte partono davvero su Telegram.")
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
        self._aggiorna_telecamere(s.get("telecamere") or [], s.get("telecamera_corrente"))
        so = s.get("soglie") or {}
        e = s.get("ultimo_evento") or {}
        r7 = s.get("riepilogo") or {}

        # le sequenze si scaricano a programma aperto: si riguarda finche' non ce n'e' una
        if not self._riga_dimostrazione.isVisible():
            self._carica_dimostrazioni()

        avvisi: List[Tuple[str, bool]] = []
        if s.get("finto"):
            avvisi.append(("<b>Modello di prova attivo.</b> NON rileva incendi veri. "
                           "Scarica i pesi con <code>vesta.py dati --scarica</code>.", False))
        if s.get("pausa_admin"):
            avvisi.append(("<b>Notifiche sospese.</b> Le rilevazioni continuano ma "
                           "nessuno viene avvisato.", False))
        if not s.get("invio_reale"):
            avvisi.append(("<b>Invio Telegram disattivato.</b> Le allerte finiscono "
                           "solo nel registro.", False))
        if (s.get("errori_consecutivi") or 0) >= 3:
            avvisi.append((f"<b>Telecamera muta da {s['errori_consecutivi']} cicli:</b> "
                           f"{html.escape(str(s.get('ultimo_errore') or '?'))}", True))
        for voce in s.get("telecamere") or []:
            nome = str(voce.get("nome") or "")
            if nome == s.get("telecamera_corrente"):
                continue
            if (voce.get("errori_consecutivi") or 0) >= 3:
                avvisi.append((f"<b>{html.escape(nome)} muta da "
                               f"{voce['errori_consecutivi']} cicli:</b> "
                               f"{html.escape(str(voce.get('ultimo_errore') or '?'))}",
                               True))
        if s.get("dimostrazione"):
            avvisi.insert(0, (f"<b>DIMOSTRAZIONE in corso &mdash; {s['dimostrazione']}.</b> "
                              "Si sta rigiocando un incendio vero registrato: la "
                              "sorveglianza della telecamera e' ferma finche' non la "
                              "chiudi.", True))
        self._ridisegna_avvisi(avvisi)

        k = so.get("k", 3)
        conteggio = e.get("conteggio") or 0
        self._n_persistenza.imposta(
            f"{conteggio} / {k}",
            f"rilevazioni nella stessa zona, entro {so.get('n', '?')} min",
            "allarme" if conteggio >= k else ("acceso" if conteggio else ""))

        b = e.get("punteggio_b")
        b_calcolato = b is not None
        # niente `or 1`: una soglia 0.0 e' legale e teneva la scheda spenta
        soglia_b = so.get("verifica_b")
        self._n_verifica.imposta(
            _num(b) if b_calcolato else "—",
            f"soglia {_num(soglia_b)} — il fumo sale e cresce",
            "allarme" if (b_calcolato and b >= (soglia_b if soglia_b is not None else 1))
            else ("acceso" if b_calcolato else ""))

        fino_a = s.get("cooldown_fino")
        adesso = statomod.adesso_motore(s)
        in_cooldown = False
        if fino_a:
            try:
                from datetime import datetime
                in_cooldown = datetime.fromisoformat(fino_a) > adesso
            except ValueError:
                pass
        if in_cooldown:
            from datetime import datetime
            minuti = max(1, round((datetime.fromisoformat(fino_a) - adesso).total_seconds() / 60))
            self._n_allerte.imposta_nome("Prossimo avviso")
            self._n_allerte.imposta(f"fra {minuti}′", "allerta gia' inviata: non si ripete", "allarme")
        else:
            self._n_allerte.imposta_nome("Allerte")
            self._n_allerte.imposta(
                str(r7.get("allerte", "—")),
                f"ultimi 7 giorni — {r7.get('allerte_al_giorno', 0)} al giorno", "")

        pezzi = []
        if e.get("stato"):
            testo, _classe = statomod.etichetta_evento(e)
            pezzi.append(f"<b>{testo}</b>")
        if e.get("confidenza_a") is not None:
            pezzi.append(f"rete A {_num(e.get('confidenza_a'))}")
        if e.get("punteggio_b") is not None:
            pezzi.append(f"verifica B {_num(e.get('punteggio_b'))}")
        if e.get("azimut") is not None:
            pezzi.append(f"azimut {statomod.gradi(e['azimut'])}° {statomod.bussola(e['azimut'])}")
        self._didascalia_corrente = " ".join(pezzi)

        src = s.get("sorgente") or {}
        tg = s.get("telegram") or {}
        fase = s.get("stato") if s.get("attivo") else "fermo"
        voci = [
            ("telecamera", f'<span style="color:{self._palette.pericolo};">'
                           f'{html.escape(str(src["ultimo_errore"]))}</span>'
                if src.get("ultimo_errore") else f'<span style="color:{self._palette.successo};">regolare</span>'),
            ("cadenza", f"<b>1</b> fotogramma ogni <b>{s.get('intervallo_sec', 60)}</b> s"),
            ("fase", f"{fase} · ciclo <b>{s.get('cicli', 0)}</b>"),
            ("analisi", f"<b>{s.get('ms_inferenza', '—')}</b> ms"),
            ("memoria", f"<b>{s['memoria_mb']}</b> MB" if s.get("memoria_mb") else "—"),
            ("prossimo", f"<b>{_ora(s.get('prossimo_ciclo'))}</b>"),
            ("telegram", (f'<span style="color:{self._palette.successo};">attivo</span>'
                          if tg.get("invio_reale") else
                          f'<span style="color:{self._palette.attenzione};">invio spento</span>')
                if tg.get("configurato") else
                f'<span style="color:{self._palette.pericolo};">non configurato</span>'),
        ]
        self._striscia.setText("&nbsp;&nbsp;·&nbsp;&nbsp;".join(
            f'<span style="color:{self._palette.testo_terziario};">{et}</span> {v}' for et, v in voci))

        self._vigilanza_attiva = bool(s.get("attivo"))
        self._btn_vigilanza.setAccessibleName(
            "Ferma vigilanza" if self._vigilanza_attiva else "Avvia vigilanza")
        self._btn_vigilanza.setText(
            "Ferma vigilanza" if self._vigilanza_attiva else "Avvia vigilanza")
        self._btn_vigilanza.setObjectName("" if self._vigilanza_attiva else "Primario")
        self._btn_vigilanza.style().unpolish(self._btn_vigilanza)
        self._btn_vigilanza.style().polish(self._btn_vigilanza)
        self._btn_ciclo.setEnabled(self._vigilanza_attiva)
        self._btn_pausa.setText("Riattiva notifiche" if s.get("pausa_admin") else "Sospendi notifiche")
        self._dimostrazione_nome = s.get("dimostrazione") or None
        self._testo_dimostrazione()

    def aggiorna_frame(self, jpeg: Optional[bytes]) -> None:
        self._cornice.imposta_jpeg(jpeg, self._didascalia_corrente)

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


def _num(v: Any, decimali: int = 2) -> str:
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
