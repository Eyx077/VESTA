# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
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

    def _vai_alla_sezione(self, voce: QListWidgetItem, _precedente: QListWidgetItem) -> None:
        if voce is None:
            return
        self._testo.scrollToAnchor(voce.data(Qt.UserRole))

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._carica_contenuto()
        riga = self._indice.currentRow()
        if riga >= 0:
            self._vai_alla_sezione(self._indice.item(riga), None)
