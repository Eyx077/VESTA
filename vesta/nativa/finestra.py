#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/finestra.py
La finestra principale: barra laterale (pattern nativo desktop, non i tab
orizzontali del web) + fascia di stato fissa sopra ogni schermata + le
quattro pagine in uno QStackedWidget.

Il polling e' qui, non nelle pagine: due QTimer, stessi intervalli del web
(stato ogni 3s, fotogramma ogni 5s -- vedi PERIODO_STATO_MS/PERIODO_FRAME_MS
in app.js). Il motore vive nel suo thread indipendentemente dall'interfaccia;
`istantanea()` e `ultimo_jpeg` si leggono diretti, senza JSON in mezzo.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import stato as statomod
from .pagine.guida import PaginaGuida
from .pagine.impostazioni import PaginaImpostazioni
from .pagine.sorveglianza import PaginaSorveglianza
from .pagine.storico import PaginaStorico
from .stile import (
    CHIARA, SCURA, NOME_IMPOSTAZIONE_GEOMETRIA, NOME_IMPOSTAZIONE_TEMA,
    S1, S2, S5, S6, S7, Tipografia, foglio_qss, palette_preferita, spazia,
)
from .widget.fascia_stato import FasciaStato
from ..motore import MotoreVesta

PERIODO_STATO_MS = 3000
PERIODO_FRAME_MS = 5000

LARGHEZZA_PREDEFINITA = 1320
ALTEZZA_PREDEFINITA = 840
LARGHEZZA_MINIMA = 960
ALTEZZA_MINIMA = 620

_VOCI_NAV = ["Sorveglianza", "Storico", "Guida", "Impostazioni"]


def _ora(iso: Optional[str]) -> str:
    if not iso:
        return ""
    try:
        return iso.split("T", 1)[1][:8]
    except (IndexError, AttributeError):
        return str(iso)


class MainWindow(QMainWindow):
    def __init__(self, motore: MotoreVesta, tipografia: Tipografia, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._tipografia = tipografia
        self._impostazioni_finestra = QSettings("VAB-CM", "VESTA")
        self._palette = palette_preferita()

        self.setWindowTitle("VESTA — vigilanza fumo")
        self.setMinimumSize(LARGHEZZA_MINIMA, ALTEZZA_MINIMA)
        self._ripristina_geometria()

        centrale = QWidget()
        centrale.setObjectName("Root")
        radice = QHBoxLayout(centrale)
        radice.setContentsMargins(0, 0, 0, 0)
        radice.setSpacing(0)

        radice.addWidget(self._costruisci_sidebar())

        colonna = QVBoxLayout()
        colonna.setContentsMargins(0, 0, 0, 0)
        colonna.setSpacing(0)
        self._fascia = FasciaStato(self._palette)
        colonna.addWidget(self._fascia)

        self._pagina_sorveglianza = PaginaSorveglianza(motore, self._palette)
        self._pagina_storico = PaginaStorico(motore, self._palette)
        self._pagina_guida = PaginaGuida(self._palette, tipografia)
        self._pagina_impostazioni = PaginaImpostazioni(motore, self._palette)

        self._pila = QStackedWidget()
        for pagina in (self._pagina_sorveglianza, self._pagina_storico,
                       self._pagina_guida, self._pagina_impostazioni):
            self._pila.addWidget(pagina)
        colonna.addWidget(self._pila, 1)

        radice.addLayout(colonna, 1)
        self.setCentralWidget(centrale)

        self._pagina_sorveglianza.comandoEseguito.connect(self._aggiorna_stato)

        self._timer_stato = QTimer(self)
        self._timer_stato.setInterval(PERIODO_STATO_MS)
        self._timer_stato.timeout.connect(self._aggiorna_stato)
        self._timer_stato.start()

        self._timer_frame = QTimer(self)
        self._timer_frame.setInterval(PERIODO_FRAME_MS)
        self._timer_frame.timeout.connect(self._aggiorna_frame)
        self._timer_frame.start()

        self._aggiorna_stato()
        self._aggiorna_frame()

    # -- geometria ------------------------------------------------------------

    def _ripristina_geometria(self) -> None:
        """
        Posizione e dimensione dell'ultima volta. Se non c'e' niente di
        salvato -- o se quello che c'e' cadrebbe fuori dagli schermi attuali,
        cosa che capita staccando il monitor esterno -- la finestra si apre
        centrata sullo schermo principale. Prima nasceva sempre a 1320x840
        nell'angolo in alto a sinistra, mezza fuori dal bordo.
        """
        salvata = self._impostazioni_finestra.value(NOME_IMPOSTAZIONE_GEOMETRIA)
        if salvata is not None and self.restoreGeometry(salvata):
            schermo = self.screen() or QApplication.primaryScreen()
            if schermo and schermo.availableGeometry().intersects(self.frameGeometry()):
                return

        self.resize(LARGHEZZA_PREDEFINITA, ALTEZZA_PREDEFINITA)
        schermo = QApplication.primaryScreen()
        if schermo:
            disponibile = schermo.availableGeometry()
            cornice = self.frameGeometry()
            cornice.moveCenter(disponibile.center())
            self.move(cornice.topLeft())

    def closeEvent(self, evento) -> None:
        self._impostazioni_finestra.setValue(NOME_IMPOSTAZIONE_GEOMETRIA, self.saveGeometry())
        super().closeEvent(evento)

    # -- barra laterale -----------------------------------------------------

    def _costruisci_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(216)
        disposizione = QVBoxLayout(sidebar)
        disposizione.setContentsMargins(S5, S6, S5, S5)
        disposizione.setSpacing(S1)

        marchio = QLabel("VESTA", objectName="Marchio")
        spazia(marchio, 0.06)
        sotto_marchio = QLabel("vigilanza fumo", objectName="MarchioSotto")
        disposizione.addWidget(marchio)
        disposizione.addWidget(sotto_marchio)
        disposizione.addSpacing(S7)

        self._bottoni_nav = []
        for indice, etichetta in enumerate(_VOCI_NAV):
            bottone = QPushButton(etichetta)
            bottone.setObjectName("NavBottone")
            bottone.setCheckable(True)
            bottone.clicked.connect(lambda _=False, i=indice: self._vai_a(i))
            disposizione.addWidget(bottone)
            self._bottoni_nav.append(bottone)
        self._bottoni_nav[0].setChecked(True)

        disposizione.addStretch(1)

        self._etichetta_postazione = QLabel(self._motore.config.postazione, objectName="Postazione")
        self._etichetta_postazione.setWordWrap(True)
        disposizione.addWidget(self._etichetta_postazione)
        disposizione.addSpacing(S2)

        self._btn_tema = QPushButton(self._etichetta_tema())
        self._btn_tema.setObjectName("Piccolo")
        self._btn_tema.clicked.connect(self._alterna_tema)
        disposizione.addWidget(self._btn_tema)

        return sidebar

    def _vai_a(self, indice: int) -> None:
        self._pila.setCurrentIndex(indice)
        for i, bottone in enumerate(self._bottoni_nav):
            bottone.setChecked(i == indice)

    # -- tema -----------------------------------------------------------------

    def _etichetta_tema(self) -> str:
        return "Tema scuro" if self._palette.nome == "chiaro" else "Tema chiaro"

    def _alterna_tema(self) -> None:
        nuova = SCURA if self._palette.nome == "chiaro" else CHIARA
        self._palette = nuova
        self._impostazioni_finestra.setValue(NOME_IMPOSTAZIONE_TEMA, "scuro" if nuova.nome == "scuro" else "chiaro")

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(foglio_qss(nuova, self._tipografia))

        self._fascia.imposta_palette(nuova)
        self._pagina_sorveglianza.imposta_palette(nuova)
        self._pagina_storico.imposta_palette(nuova)
        self._pagina_guida.imposta_palette(nuova)
        self._pagina_impostazioni.imposta_palette(nuova)
        self._btn_tema.setText(self._etichetta_tema())
        self._aggiorna_stato()

    # -- polling ----------------------------------------------------------------

    def _aggiorna_stato(self) -> None:
        s = self._motore.istantanea()
        op = statomod.stato_operativo(s)
        ora_testo = f"ultimo fotogramma {_ora(s.get('anteprima_ora'))}" if s.get("anteprima_ora") else ""
        self._fascia.aggiorna(op, ora_testo)
        self._etichetta_postazione.setText(s.get("postazione") or self._motore.config.postazione)
        self._pagina_sorveglianza.aggiorna(s)

    def _aggiorna_frame(self) -> None:
        self._pagina_sorveglianza.aggiorna_frame(self._motore.ultimo_jpeg)
