#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/widget/fascia_stato.py
La fascia di stato: l'unica cosa che deve leggersi dall'altra parte della
stanza. Fissa sopra ogni schermata (vedi finestra.py), pallino che pulsa solo
dove conta guardare -- IN OSSERVAZIONE e ALLERTA, non negli stati stabili.

Il colore e' una VELATURA, non una lastra: nel web `.fascia.calmo` era uno
sfondo al 12% e la parola portava il verde semantico. Il porting l'aveva
tradotto in verde pieno con sopra il testo bianco, che e' un semaforo: si
legge da lontano ma grida uguale in tutti e cinque gli stati, e quando poi
arriva l'allerta vera non c'e' piu' niente in riserva per distinguerla.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QSizePolicy,
)

from ..stato import Operativo
from ..stile import S4, S5, S6, Palette, colore_fascia, spazia
from .colonna import Colonna

LARGHEZZA_SPIEGA_CH = 46   # --fascia-spiega{max-width:46ch}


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

        # La fascia occupa tutta la larghezza -- il filo sotto deve arrivare
        # da bordo a bordo -- ma il suo contenuto sta nella stessa colonna del
        # resto, altrimenti su un monitor largo la parola finisce a sinistra
        # e l'orario a due metri di distanza.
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
        spazia(self._parola, 0.06)          # --tracking-wide
        riga.addWidget(self._parola, 0, Qt.AlignVCenter)

        self._spiega = QLabel("", self)
        self._spiega.setObjectName("FasciaSpiega")
        self._spiega.setWordWrap(True)
        riga.addWidget(self._spiega, 1, Qt.AlignVCenter)

        self._ora = QLabel("", self)
        self._ora.setObjectName("FasciaOra")
        self._ora.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        riga.addWidget(self._ora, 0, Qt.AlignVCenter)

        self._limita_spiegazione()
        self.imposta_palette(palette)

    def _limita_spiegazione(self) -> None:
        """
        I 46 caratteri del web. Una riga di testo lunga quanto un monitor non
        si legge: l'occhio perde il capo della riga successiva. Qui la misura
        si calcola dal font vero, non a pixel fissi, cosi' resta giusta se un
        giorno cambia la tipografia.
        """
        larghezza_cifra = QFontMetrics(self._spiega.font()).horizontalAdvance("0")
        self._spiega.setMaximumWidth(LARGHEZZA_SPIEGA_CH * max(1, larghezza_cifra))

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._limita_spiegazione()

    def aggiorna(self, op: Operativo, ora_testo: str = "") -> None:
        c = colore_fascia(self._palette, op.classe)
        self.setStyleSheet(
            f"QFrame#Fascia {{ background-color:{c['sfondo']}; border:none; "
            f"border-bottom:1px solid {self._palette.bordo_hairline}; }}")
        # Solo la parola prende il colore dello stato. Spiegazione e orario
        # restano nella gerarchia di testo normale: sono contorno, non allarme.
        self._parola.setStyleSheet(f"color:{c['parola']};")
        self._pallino.imposta_colore(str(c["parola"]))
        self._pallino.pulsa(bool(c["pulsa"]))
        self._parola.setText(op.parola)
        self._spiega.setText(op.spiega)
        self._ora.setText(ora_testo)
