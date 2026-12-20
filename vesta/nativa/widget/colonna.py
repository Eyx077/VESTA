# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ..stile import LARGHEZZA_CONTENUTO


class Colonna(QWidget):
    def __init__(self, larghezza_massima: int = LARGHEZZA_CONTENUTO,
                 margini: tuple = (24, 20, 24, 20), spaziatura: int = 16,
                 parent=None) -> None:
        super().__init__(parent)

        esterno = QHBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        esterno.setSpacing(0)

        self._interno = QWidget(self)
        if larghezza_massima:
            self._interno.setMaximumWidth(larghezza_massima)

        self.disposizione = QVBoxLayout(self._interno)
        self.disposizione.setContentsMargins(*margini)
        self.disposizione.setSpacing(spaziatura)

        esterno.addStretch(1)
        esterno.addWidget(self._interno, 1000)
        esterno.addStretch(1)
