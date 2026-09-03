#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/widget/tabella_eventi.py
Il flusso eventi dello Storico: un QAbstractTableModel che legge
`motore.storico.ultimi()` cosi' com'e' -- niente JSON in mezzo, e' gia' un
elenco di dict Python.

Il web ridisegnava le miniature via `/api/evidenza/{id}?mini=1`, che
ricomprimeva il JPEG lato server per non spedire 750 kB su HTTP per ogni
riga. Qui non c'e' nessun HTTP di mezzo: si carica il file direttamente con
QPixmap (i plugin immagine di Qt leggono JPEG di serie) e si scala in
finestra. La cache resta, ma su QPixmap gia' pronte, non su bytes JPEG.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QPixmap

from ..stato import etichetta_evento, bussola, gradi
from ..stile import FASCIA_STILI, Palette

COLONNE = ["ora", "esito", "rete A", "persistenza", "verifica B", "azimut", ""]

# `etichetta_evento` restituisce tre classi che la fascia di stato non ha --
# nello storico esistono esiti che non sono mai uno stato del motore. Senza
# questa tabella cadevano tutte sul ripiego spento di FASCIA_STILI, e
# un'allerta soppressa dal cooldown si leggeva come un falso positivo
# buttato via. I colori sono quelli che avevano nel web (.et-cooldown era
# giallo, .et-scarto e .et-sospeso gia' grigi).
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
    # "2026-09-02T14:03:11.123456" -> "14:03:11"; formato gia' ordinabile,
    # non serve datetime.fromisoformat solo per tagliare una stringa.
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
    # Disegnata a 128 px e dichiarata a densita' doppia: resta nitida sugli
    # schermi fitti e occupa 64 px logici. Senza il rapporto Qt la disegnava
    # larga il doppio, e in una riga alta trenta pixel di quella foto si
    # vedeva una striscia orizzontale -- cielo, un filo di verde -- che non
    # somigliava a niente.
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
        """Sostituisce le righe -- ma solo se sono davvero cambiate.

        Storico richiama questo metodo ogni tre secondi, e un
        `beginResetModel` invalida gli indici persistenti: la vista perde la
        selezione e torna in cima. Chi scorre indietro nella lista degli eventi
        per capire cosa e' successo stanotte viene rispedito all'inizio prima
        di finire di leggere -- e in un pannello che serve proprio a guardare
        indietro, e' un difetto che rende inutile la funzione.

        Il confronto e' sul contenuto intero, non su un'impronta: le righe sono
        poche centinaia di dizionari di valori semplici, costa meno del
        ridisegno che evita, e non ha il caso limite dell'impronta uguale con
        dentro qualcosa di diverso.
        """
        if eventi == self._righe:
            return
        self.beginResetModel()
        self._righe = eventi
        self.endResetModel()

    def evento_a(self, riga: int) -> Optional[Dict[str, Any]]:
        return self._righe[riga] if 0 <= riga < len(self._righe) else None

    # -- QAbstractTableModel ---------------------------------------------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._righe)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLONNE)

    def headerData(self, sezione: int, orientamento: Qt.Orientation, ruolo: int = Qt.DisplayRole):
        if orientamento != Qt.Horizontal:
            return None
        if ruolo == Qt.DisplayRole:
            return COLONNE[sezione]
        # L'intestazione si allinea come la colonna che intesta: senza questo
        # Qt la centra, e i numeri allineati a destra finiscono sotto un
        # titolo che galleggia in mezzo.
        if ruolo == Qt.TextAlignmentRole:
            if sezione in (2, 3, 4, 5):
                return Qt.AlignVCenter | Qt.AlignRight
            return Qt.AlignVCenter | Qt.AlignLeft
        return None

    def data(self, indice: QModelIndex, ruolo: int = Qt.DisplayRole):
        if not indice.isValid():
            return None
        e = self._righe[indice.row()]
        col = indice.column()

        if ruolo == Qt.DecorationRole and col == 6:
            return _miniatura(e.get("evidenza"))

        if ruolo == Qt.SizeHintRole and col == 6:
            # I fotogrammi sono panoramici: l'altezza della miniatura la detta
            # la larghezza, non un quadrato.
            return QSize(LATO_MINIATURA + 8, int(LATO_MINIATURA * 0.75) + 6)

        if ruolo == Qt.DisplayRole:
            if col == 0:
                return _ora(e.get("istante"))
            if col == 1:
                testo, _classe = etichetta_evento(e)
                return testo
            if col == 2:
                return _numero(e.get("confidenza_a"))
            if col == 3:
                conteggio = e.get("conteggio") or 0
                if not conteggio:
                    return "—"
                minuti = round(e.get("minuti") or 0)
                return f"{conteggio}× / {minuti}′"
            if col == 4:
                return _numero(e.get("punteggio_b")) if e.get("punteggio_b") is not None else "—"
            if col == 5:
                azimut = e.get("azimut")
                if azimut is None:
                    return "—"
                return f"{gradi(azimut)}° {bussola(azimut)}"
            return ""

        if ruolo == Qt.ForegroundRole and col == 1:
            _testo, classe = etichetta_evento(e)
            # "colore": il token del testo, non la velatura di sfondo — qui
            # si sta colorando la parola dentro una cella.
            token = COLORE_EVENTO.get(
                classe, str(FASCIA_STILI.get(classe, FASCIA_STILI["fermo"])["colore"]))
            return QColor(getattr(self._palette, token))

        if ruolo == Qt.TextAlignmentRole and col in (2, 3, 4, 5):
            return Qt.AlignVCenter | Qt.AlignRight

        return None
