#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy,
)

from ..stato import Operativo
from ..stile import S4, S5, S6, Palette, colore_fascia, movimento_ridotto, spazia
from .colonna import Colonna

LARGHEZZA_SPIEGA_CH = 46
RIGHE_SPIEGA = 3


class _Pallino(QFrame):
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

    def pulsa(self, attivo: bool) -> None:
        if attivo and movimento_ridotto():
            attivo = False
        if attivo and self._animazione.state() != QPropertyAnimation.Running:
            self._animazione.start()
        elif not attivo:
            self._animazione.stop()
            self._effetto.setOpacity(1.0)


class FasciaStato(QFrame):
    def __init__(self, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Fascia")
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

        self._pallino = _Pallino(self)
        riga.addWidget(self._pallino, 0, Qt.AlignVCenter)

        self._parola = QLabel("FERMO", self)
        self._parola.setObjectName("FasciaParola")
        self._parola.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        spazia(self._parola, 0.06)
        riga.addWidget(self._parola, 0, Qt.AlignVCenter)

        self._spiega = QLabel("", self)
        self._spiega.setObjectName("FasciaSpiega")
        self._spiega.setWordWrap(True)
        self._spiega.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        riga.addWidget(self._spiega, 1, Qt.AlignVCenter)

        self._ora = QLabel("", self)
        self._ora.setObjectName("FasciaOra")
        self._ora.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        riga.addWidget(self._ora, 0, Qt.AlignVCenter)

        self._ultimo_aspetto: tuple = ()
        self._spiega_intero = ""

        self._limita_spiegazione()
        self.imposta_palette(palette)

    def _limita_spiegazione(self) -> None:
        fm = QFontMetrics(self._spiega.font())
        self._spiega.setMaximumWidth(LARGHEZZA_SPIEGA_CH * max(1, fm.horizontalAdvance("0")))
        # la fascia deve restare alta uguale in ogni stato: le spiegazioni vanno da
        # una riga a tre, e farla crescere sposta la foto proprio mentre la si legge
        self._spiega.setFixedHeight(RIGHE_SPIEGA * fm.lineSpacing())

    def _entra(self, testo: str, fm: QFontMetrics, larghezza: int) -> bool:
        rettangolo = fm.boundingRect(0, 0, larghezza, 0, Qt.TextWordWrap, testo)
        return rettangolo.height() <= self._spiega.height()

    def _ridisegna_spiegazione(self) -> None:
        testo = self._spiega_intero
        larghezza = self._spiega.width()
        fm = QFontMetrics(self._spiega.font())
        if larghezza <= 0 or self._entra(testo, fm, larghezza):
            self._spiega.setText(testo)
            self._spiega.setToolTip("")
            return
        # l'errore di OpenCV non ha lunghezza massima: senza taglio sfonda la fascia
        basso, alto = 0, len(testo)
        while basso < alto:
            meta = (basso + alto + 1) // 2
            if self._entra(testo[:meta].rstrip() + "…", fm, larghezza):
                basso = meta
            else:
                alto = meta - 1
        self._spiega.setText(testo[:basso].rstrip() + "…")
        self._spiega.setToolTip(testo)

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._ridisegna_spiegazione()

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._ultimo_aspetto = ()
        self._limita_spiegazione()

    def aggiorna(self, op: Operativo, ora_testo: str = "") -> None:
        # riscrivere il foglio a ogni tick costringe Qt a riparsarlo: solo se cambia davvero
        aspetto = (self._palette.nome, op.classe, movimento_ridotto())
        if aspetto != self._ultimo_aspetto:
            self._ultimo_aspetto = aspetto
            c = colore_fascia(self._palette, op.classe)
            self.setStyleSheet(
                f"QFrame#Fascia {{ background-color:{c['sfondo']}; border:none; "
                f"border-bottom:1px solid {self._palette.bordo_hairline}; }}")
            self._parola.setStyleSheet(f"color:{c['parola']};")
            self._pallino.imposta_colore(str(c["parola"]))
            self._pallino.pulsa(bool(c["pulsa"]))
        self._parola.setText(op.parola)
        self._spiega_intero = op.spiega
        self._ridisegna_spiegazione()
        self._ora.setText(ora_testo)
