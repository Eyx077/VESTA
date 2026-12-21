# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QPixmap

from ..stato import etichetta_evento, punto_cardinale, gradi
from ..stile import STILI_STATO, Palette
from ...config import percorso_immagine

COLONNE = ["ora", "telecamera", "esito", "rilevatore", "persistenza", "verifica",
           "azimut", ""]
COLONNA_TELECAMERA = 1

# tre classi di esito che la barra di stato non usa: senza questa tabella
# prenderebbero il colore di "fermo"
COLORE_EVENTO = {
    "pausa":    "attenzione",
    "scartato": "testo_terziario",
    "sospeso":  "testo_terziario",
}
LATO_MINIATURA = 64

_CACHE_MINIATURE: Dict[Tuple[str, float], QPixmap] = {}


def _formatta_numero(v: Any, decimali: int = 2) -> str:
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


def _miniatura(percorso: Optional[Path]) -> Optional[QPixmap]:
    if percorso is None:
        return None
    try:
        chiave = (str(percorso), percorso.stat().st_mtime)
    except OSError:
        return None
    in_cache = _CACHE_MINIATURE.get(chiave)
    if in_cache is not None:
        return in_cache
    originale = QPixmap(str(percorso))
    if originale.isNull():
        return None
    ridotta = originale.scaledToWidth(LATO_MINIATURA * 2, Qt.SmoothTransformation)
    ridotta.setDevicePixelRatio(2.0)
    if len(_CACHE_MINIATURE) > 400:
        _CACHE_MINIATURE.clear()
    _CACHE_MINIATURE[chiave] = ridotta
    return ridotta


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

    def evento_alla_riga(self, riga: int) -> Optional[Dict[str, Any]]:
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
            return _miniatura(percorso_immagine(e.get("immagine")))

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
                return _formatta_numero(e.get("confidenza_rilevatore"))
            if col == 4:
                conteggio = e.get("conteggio") or 0
                if not conteggio:
                    return "—"
                minuti = round(e.get("minuti") or 0)
                return f"{conteggio}× / {minuti}′"
            if col == 5:
                return _formatta_numero(e.get("punteggio_verifica")) if e.get("punteggio_verifica") is not None else "—"
            if col == 6:
                azimut = e.get("azimut")
                if azimut is None:
                    return "—"
                return f"{gradi(azimut)}° {punto_cardinale(azimut)}"
            return ""

        if ruolo == Qt.ForegroundRole and col == 2:
            _testo, classe = etichetta_evento(e)
            token = COLORE_EVENTO.get(
                classe, str(STILI_STATO.get(classe, STILI_STATO["fermo"])["colore"]))
            return QColor(getattr(self._palette, token))

        if ruolo == Qt.TextAlignmentRole and col in (3, 4, 5, 6):
            return Qt.AlignVCenter | Qt.AlignRight

        return None
