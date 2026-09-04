#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..stile import MARGINE_OMBRA, RAGGIO_MD, S2, Palette

RAGGIO = RAGGIO_MD
PROPORZIONE_PREDEFINITA = 9 / 16
ALTEZZA_MINIMA = 200
GIALLO_MARCATURA = QColor(250, 210, 40)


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
    rettangoloTracciato = Signal()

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
        self._byte_ultimi: Optional[bytes] = None
        self._marcatura = False
        self._angolo: Optional[tuple] = None
        self._rettangolo: Optional[tuple] = None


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


    def inizia_marcatura(self) -> None:
        self._marcatura = True
        self._angolo = None
        self._rettangolo = None
        self.setCursor(Qt.CrossCursor)
        self._aggiorna_scala()

    def ferma_marcatura(self) -> None:
        self._marcatura = False
        self._angolo = None
        self._rettangolo = None
        self.unsetCursor()
        self._aggiorna_scala()

    def azzera_rettangolo(self) -> None:
        self._angolo = None
        self._rettangolo = None
        self._aggiorna_scala()

    def rettangolo_normalizzato(self) -> Optional[tuple]:
        return self._rettangolo

    def _area_immagine(self) -> Optional[QRect]:
        mappa = self._immagine.pixmap()
        if mappa is None or mappa.isNull():
            return None
        r = self._immagine.geometry()
        return QRect(r.x() + (r.width() - mappa.width()) // 2,
                     r.y() + (r.height() - mappa.height()) // 2,
                     mappa.width(), mappa.height())

    def _normalizza(self, punto: QPoint) -> Optional[tuple]:
        area = self._area_immagine()
        if area is None or not area.width() or not area.height():
            return None
        x = min(1.0, max(0.0, (punto.x() - area.x()) / float(area.width())))
        y = min(1.0, max(0.0, (punto.y() - area.y()) / float(area.height())))
        return (x, y)

    def mousePressEvent(self, evento) -> None:
        if not self._marcatura or evento.button() != Qt.LeftButton:
            return super().mousePressEvent(evento)
        self._angolo = self._normalizza(evento.position().toPoint())
        self._rettangolo = None
        self._aggiorna_scala()

    def mouseMoveEvent(self, evento) -> None:
        if not self._marcatura or self._angolo is None:
            return super().mouseMoveEvent(evento)
        altro = self._normalizza(evento.position().toPoint())
        if altro:
            self._rettangolo = (self._angolo[0], self._angolo[1], altro[0], altro[1])
            self._aggiorna_scala()

    def mouseReleaseEvent(self, evento) -> None:
        if not self._marcatura or self._angolo is None:
            return super().mouseReleaseEvent(evento)
        altro = self._normalizza(evento.position().toPoint())
        partenza, self._angolo = self._angolo, None
        if not altro:
            return
        self._rettangolo = self._ordinato((partenza[0], partenza[1], altro[0], altro[1]))
        self._aggiorna_scala()
        self.rettangoloTracciato.emit()

    @staticmethod
    def _ordinato(r: tuple) -> tuple:
        x1, x2 = sorted((r[0], r[2]))
        y1, y2 = sorted((r[1], r[3]))
        return (x1, y1, x2, y2)

    def imposta_jpeg(self, dati: Optional[bytes], didascalia: str = "") -> None:
        # mentre si marca l'immagine non puo' cambiare sotto il rettangolo
        if self._marcatura:
            return
        if not dati:
            self._vuota = True
            self._ultimo = None
            self._byte_ultimi = None
            self._immagine.setText("nessun fotogramma ancora")
            self._didascalia.setText("")
            return
        # la finestra chiede ogni 5s, il motore produce ogni 60: senza questo si
        # decodifica dodici volte lo stesso JPEG
        if dati is self._byte_ultimi and not self._vuota:
            self._didascalia.setText(didascalia)
            return
        grezzo = QPixmap()
        if not grezzo.loadFromData(dati, "JPG"):
            return
        self._vuota = False
        self._ultimo = grezzo
        self._byte_ultimi = dati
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
        scalato = pixmap_arrotondato(self._ultimo.scaled(
            self._immagine.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        if self._rettangolo:
            r = self._ordinato(self._rettangolo)
            pittore = QPainter(scalato)
            pittore.setPen(QPen(GIALLO_MARCATURA, 2))
            pittore.drawRect(QRectF(r[0] * scalato.width(), r[1] * scalato.height(),
                                    (r[2] - r[0]) * scalato.width(),
                                    (r[3] - r[1]) * scalato.height()))
            pittore.end()
        self._immagine.setPixmap(scalato)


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
