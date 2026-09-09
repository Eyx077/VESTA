#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QPixmap

from ..stato import etichetta_evento, bussola, gradi
from ..stile import FASCIA_STILI, Palette

COLONNE = ["ora", "telecamera", "esito", "rete A", "persistenza", "verifica B",
           "azimut", ""]
COLONNA_TELECAMERA = 1

# tre esiti dello storico che la fascia di stato non ha: senza, cadevano sul grigio
COLORE_EVENTO = {
    "cooldown": "attenzione",
    "scarto":   "testo_terziario",
    "sospeso":  "testo_terziario",
}
LATO_MINIATURA = 64

_CACHE_MINIATURE: Dict[Tuple[str, float], QPixmap] = {}


def _numero(v: Any, decimali: int = 2) -> str:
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


def _miniatura(percorso_str: Optional[str]) -> Optional[QPixmap]:
    if not percorso_str:
        return None
    percorso = Path(percorso_str)
    try:
        chiave = (percorso_str, percorso.stat().st_mtime)
    except OSError:
        return None
    pronta = _CACHE_MINIATURE.get(chiave)
    if pronta is not None:
        return pronta
    grezza = QPixmap(percorso_str)
    if grezza.isNull():
        return None
    piccola = grezza.scaledToWidth(LATO_MINIATURA * 2, Qt.SmoothTransformation)
    piccola.setDevicePixelRatio(2.0)
    if len(_CACHE_MINIATURE) > 400:
        _CACHE_MINIATURE.clear()
    _CACHE_MINIATURE[chiave] = piccola
    return piccola


class ModelloEventi(QAbstractTableModel):
    def __init__(self, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._righe: List[Dict[str, Any]] = []

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        if self._righe:
            alto_sinistra = self.index(0, 0)
            basso_destra = self.index(len(self._righe) - 1, len(COLONNE) - 1)
            self.dataChanged.emit(alto_sinistra, basso_destra)

    def imposta_eventi(self, eventi: List[Dict[str, Any]]) -> None:
        if eventi == self._righe:
            return
        self.beginResetModel()
        self._righe = eventi
        self.endResetModel()

    def evento_a(self, riga: int) -> Optional[Dict[str, Any]]:
        return self._righe[riga] if 0 <= riga < len(self._righe) else None


    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._righe)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLONNE)

    def headerData(self, sezione: int, orientamento: Qt.Orientation, ruolo: int = Qt.DisplayRole):
        if orientamento != Qt.Horizontal:
            return None
        if ruolo == Qt.DisplayRole:
            return COLONNE[sezione]
        if ruolo == Qt.TextAlignmentRole:
            if sezione in (3, 4, 5, 6):
                return Qt.AlignVCenter | Qt.AlignRight
            return Qt.AlignVCenter | Qt.AlignLeft
        return None

    def data(self, indice: QModelIndex, ruolo: int = Qt.DisplayRole):
        if not indice.isValid():
            return None
        e = self._righe[indice.row()]
        col = indice.column()

        if ruolo == Qt.DecorationRole and col == 7:
            return _miniatura(e.get("evidenza"))

        if ruolo == Qt.SizeHintRole and col == 7:
            return QSize(LATO_MINIATURA + 8, int(LATO_MINIATURA * 0.75) + 6)

        if ruolo == Qt.DisplayRole:
            if col == 0:
                return _ora(e.get("istante"))
            if col == 1:
                return e.get("telecamera") or "—"
            if col == 2:
                testo, _classe = etichetta_evento(e)
                return testo
            if col == 3:
                return _numero(e.get("confidenza_a"))
            if col == 4:
                conteggio = e.get("conteggio") or 0
                if not conteggio:
                    return "—"
                minuti = round(e.get("minuti") or 0)
                return f"{conteggio}× / {minuti}′"
            if col == 5:
                return _numero(e.get("punteggio_b")) if e.get("punteggio_b") is not None else "—"
            if col == 6:
                azimut = e.get("azimut")
                if azimut is None:
                    return "—"
                return f"{gradi(azimut)}° {bussola(azimut)}"
            return ""

        if ruolo == Qt.ForegroundRole and col == 2:
            _testo, classe = etichetta_evento(e)
            token = COLORE_EVENTO.get(
                classe, str(FASCIA_STILI.get(classe, FASCIA_STILI["fermo"])["colore"]))
            return QColor(getattr(self._palette, token))

        if ruolo == Qt.TextAlignmentRole and col in (3, 4, 5, 6):
            return Qt.AlignVCenter | Qt.AlignRight

        return None
