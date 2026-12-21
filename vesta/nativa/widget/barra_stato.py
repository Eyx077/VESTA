# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy,
)

from ..stato import StatoOperativo
from ..stile import S4, S5, S6, Palette, colori_stato, movimento_ridotto, imposta_spaziatura
from .colonna import Colonna

LARGHEZZA_DESCRIZIONE_CARATTERI = 46
RIGHE_DESCRIZIONE = 3


class _Indicatore(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(12, 12)
        self._effetto = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effetto)
        self._effetto.setOpacity(1.0)
        self._animazione = QPropertyAnimation(self._effetto, b"opacity", self)
        self._animazione.setDuration(1100)
        self._animazione.setStartValue(1.0)
        self._animazione.setEndValue(0.25)
        self._animazione.setEasingCurve(QEasingCurve.InOutSine)
        self._animazione.setLoopCount(-1)

    def imposta_colore(self, colore: str) -> None:
        self.setStyleSheet(f"background-color:{colore}; border-radius:6px;")

    def lampeggia(self, attivo: bool) -> None:
        if attivo and movimento_ridotto():
            attivo = False
        if attivo and self._animazione.state() != QPropertyAnimation.Running:
            self._animazione.start()
        elif not attivo:
            self._animazione.stop()
            self._effetto.setOpacity(1.0)


class BarraStato(QFrame):
    def __init__(self, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("BarraStato")
        self._palette = palette

        esterno = QHBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        esterno.setSpacing(0)
        colonna = Colonna(margini=(S6, S4, S6, S4), spaziatura=0, parent=self)
        esterno.addWidget(colonna)

        riga = QHBoxLayout()
        riga.setContentsMargins(0, 0, 0, 0)
        riga.setSpacing(S5)
        colonna.disposizione.addLayout(riga)

        self._indicatore = _Indicatore(self)
        riga.addWidget(self._indicatore, 0, Qt.AlignVCenter)

        self._titolo = QLabel("FERMO", self)
        self._titolo.setObjectName("BarraStatoTitolo")
        self._titolo.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        imposta_spaziatura(self._titolo, 0.06)
        riga.addWidget(self._titolo, 0, Qt.AlignVCenter)

        self._descrizione = QLabel("", self)
        self._descrizione.setObjectName("BarraStatoDescrizione")
        self._descrizione.setWordWrap(True)
        self._descrizione.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        riga.addWidget(self._descrizione, 1, Qt.AlignVCenter)

        self._ora = QLabel("", self)
        self._ora.setObjectName("BarraStatoOra")
        self._ora.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        riga.addWidget(self._ora, 0, Qt.AlignVCenter)

        self._ultimo_aspetto: tuple = ()
        self._descrizione_completa = ""

        self._limita_descrizione()
        self.imposta_palette(palette)

    def _limita_descrizione(self) -> None:
        fm = QFontMetrics(self._descrizione.font())
        self._descrizione.setMaximumWidth(LARGHEZZA_DESCRIZIONE_CARATTERI * max(1, fm.horizontalAdvance("0")))
        # la barra deve avere la stessa altezza in ogni stato: le descrizioni vanno
        # da una a tre righe, e farla crescere sposta l'immagine mentre la si legge
        self._descrizione.setFixedHeight(RIGHE_DESCRIZIONE * fm.lineSpacing())

    def _sta_nello_spazio(self, testo: str, fm: QFontMetrics, larghezza: int) -> bool:
        rettangolo = fm.boundingRect(0, 0, larghezza, 0, Qt.TextWordWrap, testo)
        return rettangolo.height() <= self._descrizione.height()

    def _aggiorna_descrizione(self) -> None:
        testo = self._descrizione_completa
        larghezza = self._descrizione.width()
        fm = QFontMetrics(self._descrizione.font())
        if larghezza <= 0 or self._sta_nello_spazio(testo, fm, larghezza):
            self._descrizione.setText(testo)
            self._descrizione.setToolTip("")
            return
        # l'errore di OpenCV non ha lunghezza massima: senza troncamento esce dalla barra
        basso, alto = 0, len(testo)
        while basso < alto:
            meta = (basso + alto + 1) // 2
            if self._sta_nello_spazio(testo[:meta].rstrip() + "…", fm, larghezza):
                basso = meta
            else:
                alto = meta - 1
        self._descrizione.setText(testo[:basso].rstrip() + "…")
        self._descrizione.setToolTip(testo)

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._aggiorna_descrizione()

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._ultimo_aspetto = ()
        self._limita_descrizione()

    def aggiorna(self, op: StatoOperativo, ora_testo: str = "") -> None:
        # riscrivere il foglio di stile a ogni aggiornamento costringe Qt a
        # rianalizzarlo: solo se cambia davvero
        aspetto = (self._palette.nome, op.classe, movimento_ridotto())
        if aspetto != self._ultimo_aspetto:
            self._ultimo_aspetto = aspetto
            c = colori_stato(self._palette, op.classe)
            self.setStyleSheet(
                f"QFrame#BarraStato {{ background-color:{c['sfondo']}; border:none; "
                f"border-bottom:1px solid {self._palette.bordo_sottile}; }}")
            self._titolo.setStyleSheet(f"color:{c['testo']};")
            self._indicatore.imposta_colore(str(c["testo"]))
            self._indicatore.lampeggia(bool(c["lampeggia"]))
        self._titolo.setText(op.titolo)
        self._descrizione_completa = op.descrizione
        self._aggiorna_descrizione()
        self._ora.setText(ora_testo)
