# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import stato as statomod
from .configurazione_guidata import apri as apri_configurazione_guidata
from .pagine.guida import PaginaGuida
from .pagine.impostazioni import PaginaImpostazioni
from .pagine.sorveglianza import PaginaSorveglianza
from .pagine.storico import PaginaStorico
from .stile import (
    CHIARA, SCURA, NOME_IMPOSTAZIONE_GEOMETRIA, NOME_IMPOSTAZIONE_TEMA,
    S1, S2, S5, S6, S7, Tipografia, foglio_qss, palette_preferita, imposta_spaziatura,
)
from .widget.barra_stato import BarraStato
from ..motore import Supervisore

PERIODO_STATO_MS = 3000
PERIODO_IMMAGINE_MS = 5000

LARGHEZZA_PREDEFINITA = 1320
ALTEZZA_PREDEFINITA = 840
LARGHEZZA_MINIMA = 960
ALTEZZA_MINIMA = 620

_VOCI_NAVIGAZIONE = ["Sorveglianza", "Storico", "Guida", "Impostazioni"]


def _ora(iso: Optional[str]) -> str:
    if not iso:
        return ""
    try:
        return iso.split("T", 1)[1][:8]
    except (IndexError, AttributeError):
        return str(iso)


class FinestraPrincipale(QMainWindow):
    def __init__(self, motore: Supervisore, tipografia: Tipografia, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._tipografia = tipografia
        self._impostazioni_finestra = QSettings("VAB-CM", "VESTA")
        self._palette = palette_preferita()

        self.setWindowTitle("VESTA: rilevamento fumo")
        self.setMinimumSize(LARGHEZZA_MINIMA, ALTEZZA_MINIMA)
        self._ripristina_geometria()

        centrale = QWidget()
        centrale.setObjectName("Root")
        radice = QHBoxLayout(centrale)
        radice.setContentsMargins(0, 0, 0, 0)
        radice.setSpacing(0)

        radice.addWidget(self._costruisci_barra_laterale())

        colonna = QVBoxLayout()
        colonna.setContentsMargins(0, 0, 0, 0)
        colonna.setSpacing(0)
        self._barra_stato = BarraStato(self._palette)
        colonna.addWidget(self._barra_stato)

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
        for pagina in (self._pagina_sorveglianza, self._pagina_impostazioni):
            pagina.configurazioneGuidataRichiesta.connect(self.apri_configurazione_guidata)

        self._timer_stato = QTimer(self)
        self._timer_stato.setInterval(PERIODO_STATO_MS)
        self._timer_stato.timeout.connect(self._aggiorna_stato)
        self._timer_stato.start()

        self._timer_immagine = QTimer(self)
        self._timer_immagine.setInterval(PERIODO_IMMAGINE_MS)
        self._timer_immagine.timeout.connect(self._aggiorna_immagine)
        self._timer_immagine.start()

        self._aggiorna_stato()
        self._aggiorna_immagine()


    def _ripristina_geometria(self) -> None:
        salvata = self._impostazioni_finestra.value(NOME_IMPOSTAZIONE_GEOMETRIA)
        if salvata is not None and self.restoreGeometry(salvata):
            schermo = self.screen() or QApplication.primaryScreen()
            if schermo and schermo.availableGeometry().intersects(self.frameGeometry()):
                return

        self.resize(LARGHEZZA_PREDEFINITA, ALTEZZA_PREDEFINITA)
        schermo = QApplication.primaryScreen()
        if schermo:
            disponibile = schermo.availableGeometry()
            geometria = self.frameGeometry()
            geometria.moveCenter(disponibile.center())
            self.move(geometria.topLeft())

    def apri_configurazione_guidata(self) -> None:
        if apri_configurazione_guidata(self._motore, self):
            self._pagina_impostazioni.ricarica()
        self._aggiorna_stato()

    def closeEvent(self, evento) -> None:
        self._impostazioni_finestra.setValue(NOME_IMPOSTAZIONE_GEOMETRIA, self.saveGeometry())
        super().closeEvent(evento)


    def _costruisci_barra_laterale(self) -> QFrame:
        barra = QFrame()
        barra.setObjectName("BarraLaterale")
        barra.setFixedWidth(216)
        disposizione = QVBoxLayout(barra)
        disposizione.setContentsMargins(S5, S6, S5, S5)
        disposizione.setSpacing(S1)

        logo = QLabel("VESTA", objectName="Logo")
        imposta_spaziatura(logo, 0.06)
        sottotitolo = QLabel("rilevamento fumo", objectName="LogoSottotitolo")
        disposizione.addWidget(logo)
        disposizione.addWidget(sottotitolo)
        disposizione.addSpacing(S7)

        self._pulsanti_navigazione = []
        for indice, etichetta in enumerate(_VOCI_NAVIGAZIONE):
            pulsante = QPushButton(etichetta)
            pulsante.setObjectName("PulsanteNavigazione")
            pulsante.setCheckable(True)
            pulsante.clicked.connect(lambda _=False, i=indice: self._vai_a(i))
            disposizione.addWidget(pulsante)
            self._pulsanti_navigazione.append(pulsante)
        self._pulsanti_navigazione[0].setChecked(True)

        disposizione.addStretch(1)

        self._etichetta_postazione = QLabel(self._motore.config.postazione, objectName="Postazione")
        self._etichetta_postazione.setWordWrap(True)
        disposizione.addWidget(self._etichetta_postazione)
        disposizione.addSpacing(S2)

        self._btn_tema = QPushButton(self._etichetta_tema())
        self._btn_tema.setObjectName("PulsantePiccolo")
        self._btn_tema.clicked.connect(self._alterna_tema)
        disposizione.addWidget(self._btn_tema)

        return barra

    def _vai_a(self, indice: int) -> None:
        self._pila.setCurrentIndex(indice)
        for i, pulsante in enumerate(self._pulsanti_navigazione):
            pulsante.setChecked(i == indice)


    def _etichetta_tema(self) -> str:
        return "Tema scuro" if self._palette.nome == "chiaro" else "Tema chiaro"

    def _alterna_tema(self) -> None:
        nuova = SCURA if self._palette.nome == "chiaro" else CHIARA
        self._palette = nuova
        self._impostazioni_finestra.setValue(NOME_IMPOSTAZIONE_TEMA, "scuro" if nuova.nome == "scuro" else "chiaro")

        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(foglio_qss(nuova, self._tipografia))

        self._barra_stato.imposta_palette(nuova)
        self._pagina_sorveglianza.imposta_palette(nuova)
        self._pagina_storico.imposta_palette(nuova)
        self._pagina_guida.imposta_palette(nuova)
        self._pagina_impostazioni.imposta_palette(nuova)
        self._btn_tema.setText(self._etichetta_tema())
        self._aggiorna_stato()


    def _aggiorna_stato(self) -> None:
        s = self._motore.istantanea()
        op = statomod.stato_postazione(s)
        ora_testo = f"ultimo fotogramma {_ora(s.get('anteprima_ora'))}" if s.get("anteprima_ora") else ""
        self._barra_stato.aggiorna(op, ora_testo)
        self._etichetta_postazione.setText(s.get("postazione") or self._motore.config.postazione)
        self._pagina_sorveglianza.aggiorna(s)

    def _aggiorna_immagine(self) -> None:
        self._pagina_sorveglianza.aggiorna_immagine(self._motore.ultimo_jpeg)
