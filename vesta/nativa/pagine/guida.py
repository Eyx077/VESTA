#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/pagine/guida.py
La Guida: indice a sinistra, testo a destra. Un solo QTextBrowser con tutte
le sezioni gia' dentro (niente ricarica al clic, e' testo statico) e un
QListWidget che scorre al capitolo -- replica `.indice` del web.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QListWidget, QListWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

from ..guida_contenuto import INDICE, testo_completo_html
from ..stile import S4, Palette, Tipografia
from ..widget.colonna import Colonna

LARGHEZZA_INDICE = 240


class PaginaGuida(QWidget):
    def __init__(self, palette: Palette, tipografia: Tipografia, parent=None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._tipografia = tipografia

        esterno = QVBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        contenitore = Colonna(spaziatura=S4)
        esterno.addWidget(contenitore)
        disposizione = QHBoxLayout()
        disposizione.setSpacing(S4)
        contenitore.disposizione.addLayout(disposizione, 1)

        self._indice = QListWidget()
        self._indice.setObjectName("IndiceGuida")
        self._indice.setFixedWidth(LARGHEZZA_INDICE)
        for ancora, etichetta in INDICE:
            voce = QListWidgetItem(etichetta)
            voce.setData(Qt.UserRole, ancora)
            self._indice.addItem(voce)
        disposizione.addWidget(self._indice)

        self._testo = QTextBrowser()
        self._testo.setOpenExternalLinks(False)
        disposizione.addWidget(self._testo, 1)

        self._indice.currentItemChanged.connect(self._vai_alla_sezione)
        self._carica_contenuto()
        if self._indice.count():
            self._indice.setCurrentRow(0)

    def _carica_contenuto(self) -> None:
        self._testo.setHtml(testo_completo_html(self._palette, self._tipografia.serif, self._tipografia.sans))

    def _vai_alla_sezione(self, corrente: QListWidgetItem, _precedente: QListWidgetItem) -> None:
        if corrente is None:
            return
        self._testo.scrollToAnchor(corrente.data(Qt.UserRole))

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._carica_contenuto()
        riga = self._indice.currentRow()
        if riga >= 0:
            self._vai_alla_sezione(self._indice.item(riga), None)
