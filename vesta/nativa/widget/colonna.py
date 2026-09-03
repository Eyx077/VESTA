#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/widget/colonna.py
La colonna di contenuto a larghezza massima: l'equivalente nativo di
`.contenuto{max-width:var(--colonna);margin:0 auto}` del foglio web.

Senza questo, su un monitor da 2500 px una casella per il numero di minuti
diventa larga milleseicento pixel e la tabella degli eventi si rannicchia a
sinistra con mezzo schermo vuoto accanto. Nel web il limite c'era; nel
porting nativo era sparito, ed e' il motivo per cui le schermate sembravano
sparse invece che composte.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from ..stile import COLONNA


class Colonna(QWidget):
    """
    Un contenitore che centra il proprio contenuto e non lo lascia allargare
    oltre `larghezza_massima`. Si usa come radice di una pagina:

        radice = QVBoxLayout(self)
        radice.setContentsMargins(0, 0, 0, 0)
        colonna = Colonna()
        radice.addWidget(colonna)
        colonna.disposizione.addWidget(...)      # il contenuto vero

    `disposizione` e' il QVBoxLayout in cui mettere le cose: si scrive come
    prima, cambia solo dove si appende.

    `larghezza_massima=0` toglie il tetto. Serve ai cruscotti -- Sorveglianza
    e Storico -- che a schermo intero devono usare tutto: piu' immagine della
    telecamera e piu' righe di eventi in vista. Il tetto resta dove si legge
    (Impostazioni e Guida): una riga di testo lunga duemila pixel non e' "piu'
    grande", e' illeggibile.
    """

    def __init__(self, larghezza_massima: int = COLONNA,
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

        # I due allungamenti ai lati sono quello che fa il `margin:0 auto`.
        # Il peso sbilanciato (1000 contro 1) serve perche' Qt distribuisce lo
        # spazio in eccesso in proporzione allo stretch: cosi' finche' la
        # colonna sta sotto la larghezza massima se lo prende praticamente
        # tutto -- su una finestra stretta occupa tutto, come e' giusto -- e
        # solo quando sbatte contro il tetto l'avanzo torna ai due lati, in
        # parti uguali, e la colonna resta centrata.
        esterno.addStretch(1)
        esterno.addWidget(self._interno, 1000)
        esterno.addStretch(1)
