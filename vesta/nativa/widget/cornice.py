#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/widget/cornice.py
La cornice con l'ultimo fotogramma analizzato. Angoli arrotondati: e'
l'equivalente nativo del `border-radius` che aveva il riquadro nel web, senza
CSS a disposizione -- si ritaglia il QPixmap con un QPainterPath una volta,
non a ogni ridisegno.

Il dimensionamento non passa dal layout ma da `RiquadroProporzionato`, che
alla cornice assegna la geometria a mano. Il motivo e' misurato, non temuto:
- con la politica `Preferred` in verticale QBoxLayout scioglie il
  `minimumSizeHint` e non chiama mai `heightForWidth()` -- la cornice finiva a
  un pixel di altezza;
- con `Expanding` la cornice si prende tutta l'altezza della colonna e
  l'immagine, che le proporzioni le mantiene, resta in mezzo a due bande vuote
  -- il pozzo, di nuovo, solo del colore della card.
Un rettangolo con le proporzioni giuste dentro lo spazio disponibile non si
ottiene negoziando: si calcola e si impone.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..stile import MARGINE_OMBRA, RAGGIO_MD, S2, Palette

RAGGIO = RAGGIO_MD
PROPORZIONE_PREDEFINITA = 9 / 16    # finche' non e' arrivato nessun fotogramma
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
    """Fotogramma + didascalia sotto. `imposta_jpeg(None)` mostra il vuoto."""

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
        # `Ignored` in tutt'e due i versi: una QLabel con un pixmap dentro
        # dichiara come sizeHint la dimensione del pixmap, e siccome il pixmap
        # lo scaliamo noi sulla dimensione della label si innescherebbe un
        # anello -- scalo, cresce il suggerimento, il layout allarga, riscalo.
        self._immagine.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        disposizione.addWidget(self._immagine, 1)

        self._didascalia = QLabel("", self)
        self._didascalia.setObjectName("CardSotto")
        self._didascalia.setAlignment(Qt.AlignCenter)
        disposizione.addWidget(self._didascalia, 0)

        self._ultimo: Optional[QPixmap] = None

    # -- proporzioni ----------------------------------------------------------

    def _orlo(self) -> tuple:
        """Quanto della cornice non e' immagine: margini, spaziatura, didascalia."""
        m = self.layout().contentsMargins()
        orizzontale = m.left() + m.right()
        verticale = (m.top() + m.bottom() + self.layout().spacing()
                     + self._didascalia.sizeHint().height())
        return orizzontale, verticale

    def altezza_per_larghezza(self, larghezza: int) -> int:
        """L'altezza totale della cornice se la si fa larga `larghezza`."""
        orizzontale, verticale = self._orlo()
        immagine = max(ALTEZZA_MINIMA, int((larghezza - orizzontale) * self._proporzione))
        return immagine + verticale

    def larghezza_per_altezza(self, altezza: int) -> int:
        """L'inversa: la larghezza che, con queste proporzioni, sta in `altezza`."""
        orizzontale, verticale = self._orlo()
        immagine = max(ALTEZZA_MINIMA, altezza - verticale)
        return int(immagine / self._proporzione) + orizzontale

    # -- contenuto -------------------------------------------------------------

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
    """
    Tiene la cornice e le assegna la geometria: il rettangolo piu' grande con
    le proporzioni del fotogramma che sta nello spazio ricevuto, in alto e
    centrato in orizzontale.

    Il contenitore si prende tutto -- in larghezza e in altezza -- cosi' a
    schermo intero il fotogramma cresce con la finestra, che e' il punto: e'
    la cosa che si guarda. Quello che avanza resta sfondo della pagina, non
    diventa una lastra di card vuota.
    """

    def __init__(self, cornice: Cornice, parent=None) -> None:
        super().__init__(parent)
        self._cornice = cornice
        cornice.setParent(self)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(ALTEZZA_MINIMA)
        # L'ombra della cornice sborda: senza questo orlo il contenitore la
        # taglia sui quattro lati.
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
