#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/widget/editor_zone.py
L'editor delle zone da ignorare: trascina un rettangolo su un camino, una
strada bianca, il tetto della sede. Stesso comportamento dell'editor web
(canvas + drag-to-draw, solo rettangoli, non poligoni liberi -- sarebbe scope
creep) e stesso formato su disco: coordinate normalizzate [0,1], quattro
angoli per zona, quello che gia' legge `Config._errori_zone()`.

La lista dei poligoni normalizzati e' l'unica fonte di verita'; i
`QGraphicsRectItem` in scena sono soltanto la sua resa e si rigenerano da li'
a ogni modifica o cambio di fotogramma -- cosi' le zone restano corrette anche
se la telecamera cambia risoluzione fra un avvio e l'altro.
"""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView

from ..stile import Palette

_TRASCINAMENTO_MINIMO = 6  # pixel-schermo: sotto questo e' un clic, non un rettangolo


class EditorZone(QGraphicsView):
    zoneModificate = Signal()

    def __init__(self, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._scena = QGraphicsScene(self)
        self.setScene(self._scena)
        self._palette = palette

        self._sfondo_item: Optional[QGraphicsPixmapItem] = None
        self._sfondo_dimensione: Optional[QSize] = None
        self._poligoni: List[List[List[float]]] = []
        self._rect_items: List[QGraphicsRectItem] = []
        self._origine_disegno: Optional[QPointF] = None
        self._rect_in_corso: Optional[QGraphicsRectItem] = None

        self.setRenderHint(QPainter.Antialiasing)
        self.setMinimumHeight(220)
        self.setFrameShape(QGraphicsView.NoFrame)

    # -- API pubblica ------------------------------------------------------

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._ridisegna_zone()

    def ha_fotogramma(self) -> bool:
        return self._sfondo_item is not None

    def imposta_fotogramma(self, pixmap: QPixmap) -> None:
        if pixmap.isNull():
            return
        if self._sfondo_item is None:
            self._sfondo_item = QGraphicsPixmapItem(pixmap)
            self._sfondo_item.setZValue(-10)
            self._scena.addItem(self._sfondo_item)
        else:
            self._sfondo_item.setPixmap(pixmap)
        self._sfondo_dimensione = pixmap.size()
        self._scena.setSceneRect(QRectF(pixmap.rect()))
        self.fitInView(self._sfondo_item, Qt.KeepAspectRatio)
        self._ridisegna_zone()

    def imposta_zone(self, poligoni: Optional[List[List[List[float]]]]) -> None:
        self._poligoni = [list(p) for p in (poligoni or [])]
        self._ridisegna_zone()

    def zone(self) -> List[List[List[float]]]:
        return [list(p) for p in self._poligoni]

    def conteggio(self) -> int:
        return len(self._poligoni)

    def togli_ultima(self) -> None:
        if not self._poligoni:
            return
        self._poligoni.pop()
        self._ridisegna_zone()
        self.zoneModificate.emit()

    def pulisci(self) -> None:
        if not self._poligoni:
            return
        self._poligoni.clear()
        self._ridisegna_zone()
        self.zoneModificate.emit()

    # -- resa ---------------------------------------------------------------

    def _ridisegna_zone(self) -> None:
        for item in self._rect_items:
            self._scena.removeItem(item)
        self._rect_items.clear()
        if not self._sfondo_dimensione:
            return
        larghezza, altezza = self._sfondo_dimensione.width(), self._sfondo_dimensione.height()
        penna = QPen(QColor(self._palette.ember), 2)
        riempimento = QColor(self._palette.ember)
        riempimento.setAlpha(55)
        for poligono in self._poligoni:
            xs = [p[0] for p in poligono]
            ys = [p[1] for p in poligono]
            rettangolo = QRectF(min(xs) * larghezza, min(ys) * altezza,
                                 (max(xs) - min(xs)) * larghezza,
                                 (max(ys) - min(ys)) * altezza)
            self._rect_items.append(self._scena.addRect(rettangolo, penna, QBrush(riempimento)))

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        if self._sfondo_item is not None:
            self.fitInView(self._sfondo_item, Qt.KeepAspectRatio)

    # -- disegno a trascinamento ---------------------------------------------

    def _vincola(self, punto: QPointF) -> QPointF:
        if not self._sfondo_dimensione:
            return punto
        x = min(max(punto.x(), 0.0), float(self._sfondo_dimensione.width()))
        y = min(max(punto.y(), 0.0), float(self._sfondo_dimensione.height()))
        return QPointF(x, y)

    def mousePressEvent(self, evento) -> None:
        if self._sfondo_item is None or evento.button() != Qt.LeftButton:
            super().mousePressEvent(evento)
            return
        punto = self._vincola(self.mapToScene(evento.pos()))
        self._origine_disegno = punto
        penna = QPen(QColor(self._palette.ember), 2, Qt.DashLine)
        riempimento = QColor(self._palette.ember)
        riempimento.setAlpha(55)
        self._rect_in_corso = self._scena.addRect(QRectF(punto, punto), penna, QBrush(riempimento))

    def mouseMoveEvent(self, evento) -> None:
        if self._rect_in_corso is None or self._origine_disegno is None:
            super().mouseMoveEvent(evento)
            return
        punto = self._vincola(self.mapToScene(evento.pos()))
        self._rect_in_corso.setRect(QRectF(self._origine_disegno, punto).normalized())

    def mouseReleaseEvent(self, evento) -> None:
        if self._rect_in_corso is None:
            super().mouseReleaseEvent(evento)
            return
        rettangolo = self._rect_in_corso.rect()
        self._scena.removeItem(self._rect_in_corso)
        self._rect_in_corso = None
        self._origine_disegno = None
        # In pixel-vista, non pixel-fotogramma: a zoom ridotto un rettangolo
        # voluto puo' essere piccolo in scena ma non e' questo il caso che
        # si vuole filtrare -- e' il clic accidentale che non e' un trascinamento.
        vista_rettangolo = self.mapFromScene(rettangolo).boundingRect()
        if (vista_rettangolo.width() < _TRASCINAMENTO_MINIMO
                or vista_rettangolo.height() < _TRASCINAMENTO_MINIMO
                or not self._sfondo_dimensione):
            return
        larghezza, altezza = self._sfondo_dimensione.width(), self._sfondo_dimensione.height()
        x0, y0 = rettangolo.left() / larghezza, rettangolo.top() / altezza
        x1, y1 = rettangolo.right() / larghezza, rettangolo.bottom() / altezza
        self._poligoni.append([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])
        self._ridisegna_zone()
        self.zoneModificate.emit()
