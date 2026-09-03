#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/genera_frecce.py
Ridisegna le due frecce degli spinbox in vesta/nativa/risorse/.

Servono come file perche' Qt, appena un QSpinBox riceve una sola regola QSS,
smette di disegnare le frecce dello stile nativo e pretende un `image:`
(verificato su Fusion/PySide6 6.11: bottoni vuoti, nessuna freccia). Il grigio
e' N_500, l'unico gradino della scala neutra che si legge sia sul chiaro sia
sullo scuro, cosi' basta una coppia di file per i due temi.

    python strumenti/genera_frecce.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication

LATO = 24          # disegnate a 24 px e rimpicciolite da Qt: restano nitide
                   # anche sugli schermi a densita' doppia
COLORE = "#656D76"  # N_500
DESTINAZIONE = Path(__file__).resolve().parent.parent / "vesta" / "nativa" / "risorse"


def _chevron(verso_su: bool) -> QPixmap:
    tela = QPixmap(LATO, LATO)
    tela.fill(Qt.transparent)
    pittore = QPainter(tela)
    pittore.setRenderHint(QPainter.Antialiasing)
    penna = QPen(QColor(COLORE))
    penna.setWidthF(2.6)
    penna.setCapStyle(Qt.RoundCap)
    penna.setJoinStyle(Qt.RoundJoin)
    pittore.setPen(penna)
    alto, basso = 8.5, 15.5
    y_punta, y_ali = (alto, basso) if verso_su else (basso, alto)
    pittore.drawPolyline([QPointF(6.0, y_ali), QPointF(12.0, y_punta), QPointF(18.0, y_ali)])
    pittore.end()
    return tela


def main() -> int:
    QApplication(sys.argv[:1])
    DESTINAZIONE.mkdir(parents=True, exist_ok=True)
    for nome, su in (("freccia_su.png", True), ("freccia_giu.png", False)):
        percorso = DESTINAZIONE / nome
        _chevron(su).save(str(percorso))
        print(percorso)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
