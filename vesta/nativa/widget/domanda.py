# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import QMessageBox, QWidget


# Qt senza traduzioni scrive Yes e No in inglese: il pulsante dice cosa succede
def finestra_domanda(genitore: Optional[QWidget], titolo: str, testo: str,
                     conferma: str, annulla: str = "Annulla") -> QMessageBox:
    finestra = QMessageBox(QMessageBox.Question, titolo, testo,
                           QMessageBox.Yes | QMessageBox.No, genitore)
    finestra.button(QMessageBox.Yes).setText(conferma)
    finestra.button(QMessageBox.No).setText(annulla)
    finestra.setDefaultButton(QMessageBox.No)
    return finestra


def chiedi(genitore: Optional[QWidget], titolo: str, testo: str,
           conferma: str, annulla: str = "Annulla") -> bool:
    return finestra_domanda(genitore, titolo, testo, conferma, annulla).exec() == QMessageBox.Yes
