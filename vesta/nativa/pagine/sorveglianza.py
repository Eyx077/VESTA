#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/pagine/sorveglianza.py
La schermata predefinita: il fotogramma, i tre numeri che decidono, i
comandi. Porting di diretto della logica di vista-vigilanza in app.js
(righe 130-249), con la stessa gerarchia di avvisi e la stessa striscia
diagnostica a una riga sola.
"""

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
from ...motore import MotoreVesta


def _dimostrazioni_disponibili() -> List[Tuple[str, int]]:
    """Le sequenze FIgLib gia' presenti -- porting di /api/dimostrazioni."""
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
        applica_ombra(self, palette, "sm")
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S4, S3, S4, S3)
        disposizione.setSpacing(S1)
        # Maiuscolo e spaziatura in Python: `text-transform` e `letter-spacing`
        # in QSS vengono ignorati in silenzio.
        self._nome = QLabel(nome.upper(), self)
        self._nome.setObjectName("CardTitolo")
        spazia(self._nome, 0.14)          # --tracking-wider
        self._valore = QLabel("—", self)
        self._valore.setObjectName("CardValore")
        self._sotto = QLabel(sotto_predefinito, self)
        self._sotto.setObjectName("CardSotto")
        self._sotto.setWordWrap(True)
        disposizione.addWidget(self._nome)
        disposizione.addWidget(self._valore)
        disposizione.addWidget(self._sotto)

    def imposta_nome(self, testo: str) -> None:
        self._nome.setText(testo.upper())

    def imposta(self, valore: str, sotto: Optional[str] = None, stato: str = "") -> None:
        self._valore.setText(valore)
        self._sotto.setText(sotto if sotto is not None else self._sotto_predefinito)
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
    etichetta.setTextFormat(Qt.RichText)
    disposizione.addWidget(etichetta)
    return riquadro


class PaginaSorveglianza(QWidget):
    comandoEseguito = Signal()   # emesso dopo ogni comando: la finestra ripolla subito

    def __init__(self, motore: MotoreVesta, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._didascalia_corrente = ""
        self._in_dimostrazione = False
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
        self._cornice = Cornice(palette)
        applica_ombra(self._cornice, palette, "md")
        # Stretch 1, e nessun allungamento in fondo alla colonna: a schermo
        # intero l'altezza che avanza deve andare al fotogramma, non al vuoto.
        # E' quello che si guarda: se cresce la finestra deve crescere lui.
        # Il riquadro e' quello che tiene le proporzioni (vedi cornice.py).
        colonna_sinistra.addWidget(RiquadroProporzionato(self._cornice), 1)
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

        # Un solo pulsante per la vigilanza, che commuta. Prima ce n'erano
        # due, "Avvia" e "Ferma", e siccome il motore parte da solo all'avvio
        # (vedi app.py) quello primario nasceva grigio e restava grigio: la
        # cosa piu' vistosa della colonna era un'azione morta.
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

        self._carica_dimostrazioni()

    # -- comandi ------------------------------------------------------------

    def _comando(self, nome: str, funzione, *, bottone: Optional[QPushButton] = None) -> None:
        bottoni = [self._btn_vigilanza, self._btn_ciclo, self._btn_pausa,
                   self._btn_telegram, self._btn_dimostrazione]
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
        self._scelta_dimostrazione.clear()
        for nome, quante in sequenze:
            self._scelta_dimostrazione.addItem(f"{nome} · {quante} fotogrammi", nome)
        self._riga_dimostrazione.setVisible(True)

    def _alterna_dimostrazione(self) -> None:
        if self._in_dimostrazione:
            self._comando("dimostrazione", lambda: self._motore.dimostrazione(None) or "dimostrazione chiusa, si torna alla telecamera")
            return
        nome = self._scelta_dimostrazione.currentData()
        if not nome:
            return
        risposta = QMessageBox.question(
            self, "Rigiocare un incendio?",
            f"Rigiocare l'incendio {nome}?\n\nLa sorveglianza della telecamera si "
            "ferma finche' non chiudi la dimostrazione, e le allerte partono "
            "davvero su Telegram.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if risposta != QMessageBox.Yes:
            return
        radice = (CARTELLA_DATI / "figlib").resolve()
        cartella = str((radice / nome).resolve())
        self._comando("dimostrazione", lambda: self._motore.dimostrazione(cartella) or f"dimostrazione avviata: {nome}")

    # -- aggiornamento --------------------------------------------------------

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette

    def aggiorna(self, s: Dict[str, Any]) -> None:
        so = s.get("soglie") or {}
        e = s.get("ultimo_evento") or {}
        r7 = s.get("riepilogo") or {}

        # Finche' non si e' trovata nessuna sequenza si riguarda: le
        # dimostrazioni si scaricano dal menu del .bat a programma aperto, e
        # prima la tendina restava vuota fino al riavvio senza dire perche'.
        # Appena la riga compare non si rilegge piu' la cartella.
        if not self._riga_dimostrazione.isVisible():
            self._carica_dimostrazioni()

        # -- avvisi, stesso ordine del web -----------------------------------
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
        if s.get("dimostrazione"):
            avvisi.insert(0, (f"<b>DIMOSTRAZIONE in corso &mdash; {s['dimostrazione']}.</b> "
                              "Si sta rigiocando un incendio vero registrato: la "
                              "sorveglianza della telecamera e' ferma finche' non la "
                              "chiudi.", True))
        self._ridisegna_avvisi(avvisi)

        # -- i tre numeri -----------------------------------------------------
        k = so.get("k", 3)
        conteggio = e.get("conteggio") or 0
        self._n_persistenza.imposta(
            f"{conteggio} / {k}",
            f"rilevazioni nella stessa zona, entro {so.get('n', '?')} min",
            "allarme" if conteggio >= k else ("acceso" if conteggio else ""))

        b = e.get("punteggio_b")
        b_calcolato = b is not None
        soglia_b = so.get("verifica_b")
        self._n_verifica.imposta(
            _num(b) if b_calcolato else "—",
            f"soglia {_num(soglia_b)} — il fumo sale e cresce",
            # `or 1` no: LIMITI dichiara legale una soglia 0.0, e con quella
            # la scheda restava spenta mentre il motore faceva passare tutto.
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

        # -- didascalia (usata quando arriva il prossimo fotogramma) ---------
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

        # -- striscia diagnostica ---------------------------------------------
        src = s.get("sorgente") or {}
        tg = s.get("telegram") or {}
        fase = s.get("stato") if s.get("attivo") else "fermo"
        voci = [
            # Le due etichette che ricevono questa striscia sono in Qt.RichText:
            # un messaggio FFmpeg con dentro `<` verrebbe preso per marcatura e
            # mangiato, e la riga che spiega il GUASTO resterebbe vuota.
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

        # -- pulsanti -----------------------------------------------------------
        # L'ember addosso solo quando la vigilanza e' ferma: e' allora che
        # avviarla e' l'azione che conta. A vigilanza in corso il pulsante
        # dice "Ferma" ed e' un comando qualunque, non un invito.
        self._vigilanza_attiva = bool(s.get("attivo"))
        self._btn_vigilanza.setText(
            "Ferma vigilanza" if self._vigilanza_attiva else "Avvia vigilanza")
        self._btn_vigilanza.setObjectName("" if self._vigilanza_attiva else "Primario")
        self._btn_vigilanza.style().unpolish(self._btn_vigilanza)
        self._btn_vigilanza.style().polish(self._btn_vigilanza)
        self._btn_ciclo.setEnabled(self._vigilanza_attiva)
        self._btn_pausa.setText("Riattiva notifiche" if s.get("pausa_admin") else "Sospendi notifiche")
        self._in_dimostrazione = bool(s.get("dimostrazione"))
        self._btn_dimostrazione.setText("Chiudi dimostrazione" if self._in_dimostrazione else "Dimostrazione")
        self._scelta_dimostrazione.setEnabled(not self._in_dimostrazione)

    def aggiorna_frame(self, jpeg: Optional[bytes]) -> None:
        self._cornice.imposta_jpeg(jpeg, self._didascalia_corrente)

    def _ridisegna_avvisi(self, avvisi: List[Tuple[str, bool]]) -> None:
        while self._avvisi_contenitore.count():
            elemento = self._avvisi_contenitore.takeAt(0)
            widget = elemento.widget()
            if widget:
                # setParent(None) prima di deleteLater: staccato dal layout ma
                # ancora figlio della pagina, l'avviso vecchio resta disegnato
                # dov'era finche' il ciclo eventi non lo elimina, e si vede
                # sovrapposto a quello nuovo.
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
