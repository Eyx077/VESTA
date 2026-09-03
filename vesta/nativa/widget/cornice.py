#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..stile import MARGINE_OMBRA, RAGGIO_MD, S2, Palette

RAGGIO = RAGGIO_MD
PROPORZIONE_PREDEFINITA = 9 / 16
ALTEZZA_MINIMA = 200


def pixmap_arrotondato(sorgente: QPixmap, raggio: int = RAGGIO) -> QPixmap:
    if sorgente.isNull():
        return sorgente
    risultato = QPixmap(sorgente.size())
    risultato.fill(Qt.transparent)
    pittore = QPainter(risultato)
    pittore.setRenderHint(QPainter.Antialiasing)
    percorso = QPainterPath()
    percorso.addRoundedRect(QRectF(sorgente.rect()), raggio, raggio)
    pittore.setClipPath(percorso)
    pittore.drawPixmap(0, 0, sorgente)
    pittore.end()
    return risultato


class Cornice(QFrame):
    def __init__(self, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._palette = palette
        self._vuota = True
        self._proporzione = PROPORZIONE_PREDEFINITA

        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S2, S2, S2, S2)
        disposizione.setSpacing(S2)

        self._immagine = QLabel("nessun fotogramma ancora", self)
        self._immagine.setObjectName("CardSotto")
        self._immagine.setAlignment(Qt.AlignCenter)
        self._immagine.setScaledContents(False)
        self._immagine.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        disposizione.addWidget(self._immagine, 1)

        self._didascalia = QLabel("", self)
        self._didascalia.setObjectName("CardSotto")
        self._didascalia.setAlignment(Qt.AlignCenter)
        disposizione.addWidget(self._didascalia, 0)

        self._ultimo: Optional[QPixmap] = None


    def _orlo(self) -> tuple:
        m = self.layout().contentsMargins()
        orizzontale = m.left() + m.right()
        verticale = (m.top() + m.bottom() + self.layout().spacing()
                     + self._didascalia.sizeHint().height())
        return orizzontale, verticale

    def altezza_per_larghezza(self, larghezza: int) -> int:
        orizzontale, verticale = self._orlo()
        immagine = max(ALTEZZA_MINIMA, int((larghezza - orizzontale) * self._proporzione))
        return immagine + verticale

    def larghezza_per_altezza(self, altezza: int) -> int:
        orizzontale, verticale = self._orlo()
        immagine = max(ALTEZZA_MINIMA, altezza - verticale)
        return int(immagine / self._proporzione) + orizzontale


    def imposta_jpeg(self, dati: Optional[bytes], didascalia: str = "") -> None:
        if not dati:
            self._vuota = True
            self._ultimo = None
            self._immagine.setText("nessun fotogramma ancora")
            self._didascalia.setText("")
            return
        grezzo = QPixmap()
        if not grezzo.loadFromData(dati, "JPG"):
            return
        self._vuota = False
        self._ultimo = grezzo
        if grezzo.width():
            proporzione = grezzo.height() / grezzo.width()
            if abs(proporzione - self._proporzione) > 0.005:
                self._proporzione = proporzione
                if self.parentWidget():
                    self.parentWidget().updateGeometry()
                    self.parentWidget().update()
                    if isinstance(self.parentWidget(), RiquadroProporzionato):
                        self.parentWidget().sistema()
        self._didascalia.setText(didascalia)
        self._aggiorna_scala()

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._aggiorna_scala()

    def _aggiorna_scala(self) -> None:
        if self._vuota or self._ultimo is None:
            return
        scalato = self._ultimo.scaled(
            self._immagine.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._immagine.setPixmap(pixmap_arrotondato(scalato))


class RiquadroProporzionato(QWidget):
    def __init__(self, cornice: Cornice, parent=None) -> None:
        super().__init__(parent)
        self._cornice = cornice
        cornice.setParent(self)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(ALTEZZA_MINIMA)
        # l'ombra sborda dal widget: senza questo orlo il contenitore la taglia
        self._orlo = MARGINE_OMBRA["md"]

    def sistema(self) -> None:
        disponibile_l = max(1, self.width() - 2 * self._orlo)
        disponibile_a = max(1, self.height() - 2 * self._orlo)
        larghezza = min(disponibile_l, self._cornice.larghezza_per_altezza(disponibile_a))
        altezza = min(disponibile_a, self._cornice.altezza_per_larghezza(larghezza))
        x = self._orlo + (disponibile_l - larghezza) // 2
        self._cornice.setGeometry(x, self._orlo, larghezza, altezza)

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self.sistema()
