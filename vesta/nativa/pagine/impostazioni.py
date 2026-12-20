# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import math
import re
import sys
from datetime import datetime
from typing import Any, Callable, Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox,
    QVBoxLayout, QWidget,
)

from ..esecutore import esegui
from ..widget.colonna import Colonna
from ..widget.domanda import chiedi
from ..widget.editor_zone import EditorZone
from ..stile import (MARGINE_OMBRA, S2, S3, S4, S5, Palette, applica_ombra,
                      imposta_movimento_ridotto, movimento_ridotto)
from ...config import (CHIAVI_AVANZATE, CHIAVI_AVANZATE_TELECAMERA, ETICHETTE,
                       MAX_TELECAMERE, NOMI_LEGGIBILI, Config, Telecamera,
                       descrivi_modifica, differenze, leggi_modifiche)
from ...motore import Supervisore, log
from ...notifiche import invia_messaggio_di_prova, spiega_errore_telegram

LARGHEZZA_CAMPO = 320
VALORI_PREDEFINITI = ("soglia_rilevamento", "soglia_verifica", "scadenza_verifica",
                      "persistenza_k", "persistenza_n", "pausa_allerte_minuti",
                      "intervallo_secondi", "analisi_a_tasselli", "modo_verifica")
VOCI_REGISTRO = 20
AVVIO_WINDOWS = sys.platform == "win32"


_COORDINATE = re.compile(
    r"^\s*(-?\d+(?:[.,]\d+)?)\s*[;,\s]\s*(-?\d+(?:[.,]\d+)?)\s*$")


def _leggi_coordinate(testo: str):
    testo = (testo or "").strip()
    if not testo:
        return None, None, ""
    trovato = _COORDINATE.match(testo)
    if not trovato:
        return None, None, ("le coordinate si scrivono 'latitudine, longitudine' "
                            "in gradi decimali: 43.812345, 11.012345")
    lat, lon = (float(g.replace(",", ".")) for g in trovato.groups())
    return lat, lon, ""


def _crea_avviso(testo: str) -> QFrame:
    riquadro = QFrame()
    riquadro.setObjectName("Avviso")
    disposizione = QVBoxLayout(riquadro)
    disposizione.setContentsMargins(S3, S2, S3, S2)
    etichetta = QLabel(testo)
    etichetta.setWordWrap(True)
    disposizione.addWidget(etichetta)
    return riquadro


class PaginaImpostazioni(QWidget):
    configurazioneGuidataRichiesta = Signal()
    # attributo di classe: le prove lo sostituiscono sull'istanza, senza rete
    invia_prova = staticmethod(invia_messaggio_di_prova)

    def __init__(self, motore: Supervisore, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._campi: Dict[str, QWidget] = {}
        self._caricato: Dict[str, str] = {}
        self._telecamere: List[Dict[str, Any]] = []
        self._indice_telecamera = -1
        self._errore_coordinate = ""
        self._stato_avvio_windows: Dict[str, Any] = {}
        self._registra_installazione = False

        esterno = QVBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        contenitore = Colonna(spaziatura=S3)
        esterno.addWidget(contenitore)
        radice = contenitore.disposizione

        intestazione = QHBoxLayout()
        titolo = QLabel("Impostazioni")
        titolo.setObjectName("SezioneTitolo")
        intestazione.addWidget(titolo)
        intestazione.addStretch(1)
        intestazione.addWidget(QLabel("alcune richiedono il riavvio della sorveglianza",
                                      objectName="SezioneNota"))
        guidata = QPushButton("Configurazione guidata")
        aiuto = ("Telecamera con prova dell'immagine, direzione e gruppo Telegram, "
                 "un passo alla volta")
        guidata.setToolTip(aiuto)
        guidata.setAccessibleDescription(aiuto)
        guidata.clicked.connect(self.configurazioneGuidataRichiesta)
        intestazione.addWidget(guidata)
        radice.addLayout(intestazione)

        self._avvisi = QVBoxLayout()
        self._avvisi.setSpacing(S2)
        radice.addLayout(self._avvisi)

        scorrevole = QScrollArea()
        scorrevole.setWidgetResizable(True)
        scorrevole.setFrameShape(QScrollArea.NoFrame)
        contenuto = QWidget()
        colonna = QVBoxLayout(contenuto)
        colonna.setSpacing(S4)
        margine = MARGINE_OMBRA["sm"]
        colonna.setContentsMargins(0, margine, margine, margine)

        colonna.addWidget(self._costruisci_postazione())
        colonna.addWidget(self._costruisci_telecamere())
        colonna.addWidget(self._costruisci_zone())
        colonna.addWidget(self._costruisci_telegram())
        self._avvio_windows = None
        if AVVIO_WINDOWS:
            colonna.addWidget(self._costruisci_avvio_windows())
        colonna.addWidget(self._costruisci_aspetto())
        colonna.addLayout(self._costruisci_interruttore_avanzate())
        colonna.addWidget(self._costruisci_avanzate())
        colonna.addStretch(1)

        scorrevole.setWidget(contenuto)
        radice.addWidget(scorrevole, 1)

        riga_salva = QHBoxLayout()
        self._btn_salva = QPushButton("Salva")
        self._btn_salva.setObjectName("Primario")
        self._btn_salva.clicked.connect(self._salva)
        riga_salva.addWidget(self._btn_salva)
        riga_salva.addStretch(1)
        radice.addLayout(riga_salva)

        self._esito = QLabel("")
        self._esito.setObjectName("SezioneNota")
        self._esito.setWordWrap(True)
        radice.addWidget(self._esito)

        self._carica()


    def _gruppo(self, titolo: str) -> QFrame:
        riquadro = QFrame()
        riquadro.setObjectName("Card")
        applica_ombra(riquadro, self._palette, "sm")
        disposizione = QVBoxLayout(riquadro)
        disposizione.setContentsMargins(S5, S4, S5, S4)
        disposizione.setSpacing(S2)
        etichetta = QLabel(titolo)
        etichetta.setObjectName("SezioneTitolo")
        disposizione.addWidget(etichetta)
        return riquadro

    def _riga(self, gruppo: QFrame, etichetta: str, campo: QWidget) -> None:
        riga = QHBoxLayout()
        riga.setSpacing(S4)
        nome = QLabel(etichetta, objectName="EtichettaCampo")
        nome.setMinimumWidth(260)
        nome.setWordWrap(True)
        campo.setFixedWidth(LARGHEZZA_CAMPO)
        riga.addWidget(nome)
        riga.addWidget(campo, 0)
        riga.addStretch(1)
        gruppo.layout().addLayout(riga)

    def _nota(self, gruppo: QFrame, testo: str) -> None:
        etichetta = QLabel(testo, objectName="SezioneNota")
        etichetta.setWordWrap(True)
        gruppo.layout().addWidget(etichetta)

    def _testo(self, nome: str, password: bool = False, segnaposto: str = "") -> QLineEdit:
        campo = QLineEdit()
        if password:
            campo.setEchoMode(QLineEdit.Password)
        if segnaposto:
            campo.setPlaceholderText(segnaposto)
        self._campi[nome] = campo
        return campo

    def _intero(self, nome: str) -> QSpinBox:
        campo = QSpinBox()
        campo.setRange(0, 999999)
        self._campi[nome] = campo
        return campo

    def _decimale(self, nome: str, passo: float) -> QDoubleSpinBox:
        campo = QDoubleSpinBox()
        campo.setDecimals(2)
        campo.setSingleStep(passo)
        campo.setRange(0.0, 999999.0)
        self._campi[nome] = campo
        return campo

    def _scelta(self, nome: str, voci) -> QComboBox:
        campo = QComboBox()
        for valore, testo in voci:
            campo.addItem(testo, valore)
        campo.setAccessibleName(ETICHETTE.get(nome, nome))
        self._campi[nome] = campo
        return campo

    def _casella(self, nome: str, etichetta: str) -> QCheckBox:
        campo = QCheckBox(etichetta)
        self._campi[nome] = campo
        return campo

    def _costruisci_postazione(self) -> QFrame:
        g = self._gruppo("Postazione")
        self._riga(g, "Nome postazione", self._testo("postazione"))
        self._nota(g, "Compare in ogni messaggio Telegram.")
        return g

    def _costruisci_analisi(self) -> QFrame:
        g = self._gruppo("Analisi")
        self._riga(g, "Intervallo fra i fotogrammi (secondi)", self._intero("intervallo_secondi"))
        g.layout().addWidget(self._casella("analisi_a_tasselli", "analisi a tasselli"))
        self._nota(g, "L'analisi a tasselli esamina la banda dell'orizzonte a piena "
                      "risoluzione. Alla soglia predefinita, su 30 incendi FIgLib, "
                      "ne rileva 19 invece dei 22 dell'inquadratura intera, con quasi "
                      "il triplo dei falsi positivi su cielo sereno e un calcolo per "
                      "fotogramma fino a tredici volte maggiore. Per questo è spenta "
                      "per impostazione predefinita.")
        return g

    def _costruisci_soglie(self) -> QFrame:
        g = self._gruppo("Soglie e filtro temporale")
        self._riga(g, "Soglia di rilevamento", self._decimale("soglia_rilevamento", 0.05))
        self._riga(g, "Soglia della verifica temporale", self._decimale("soglia_verifica", 0.05))
        self._riga(g, "Scadenza della verifica temporale (minuti)", self._intero("scadenza_verifica"))
        self._riga(g, "Verifica temporale", self._scelta("modo_verifica", (
            ("richiesta", "richiesta (predefinito)"),
            ("scadenza_anche_statico", "scade anche senza variazioni"),
            ("disattivata", "disattivata"),
        )))
        self._riga(g, "Persistenza K (rilevamenti)", self._intero("persistenza_k"))
        self._riga(g, "Finestra N (minuti)", self._intero("persistenza_n"))
        self._riga(g, "Pausa dopo l'allerta (minuti)", self._intero("pausa_allerte_minuti"))
        self._nota(g, "Alzare K riduce i falsi allarmi ma perde gli incendi il cui "
                      "pennacchio si sposta fra le celle: misurato su quattro "
                      "sequenze, K=3 le rileva tutte, K=6 solo due. Abbassare la "
                      "soglia di rilevamento senza alzare K moltiplica le notifiche.\n"
                      "La scadenza indica per quanti minuti la verifica temporale può "
                      "trattenere un'allerta già confermata dalla persistenza: "
                      "trascorso questo tempo VESTA invia l'allerta lo stesso e "
                      "segnala che la verifica non l'ha confermata. Con valore zero "
                      "la verifica può bloccare l'allerta senza limite di tempo.")
        return g

    def _valore_campo(self, nome: str) -> Any:
        campo = self._campi[nome]
        if isinstance(campo, QCheckBox):
            return campo.isChecked()
        if isinstance(campo, QComboBox):
            return campo.currentData()
        return campo.value()

    def _imposta_campo(self, nome: str, valore: Any) -> None:
        campo = self._campi[nome]
        if isinstance(campo, QCheckBox):
            campo.setChecked(bool(valore))
        elif isinstance(campo, QComboBox):
            campo.setCurrentIndex(max(0, campo.findData(valore)))
        else:
            campo.setValue(valore)

    @staticmethod
    def _testo_valore(valore: Any) -> str:
        if isinstance(valore, bool):
            return "sì" if valore else "no"
        return f"{valore:g}" if isinstance(valore, (int, float)) else str(valore)

    def _ripristina_valori_predefiniti(self) -> None:
        predefinita = Config()
        cambiati = []
        for nome in VALORI_PREDEFINITI:
            if nome not in self._campi:
                continue
            attuale, atteso = self._valore_campo(nome), getattr(predefinita, nome)
            if attuale == atteso:
                continue
            cambiati.append(f"{ETICHETTE.get(nome, nome)}: {self._testo_valore(attuale)} "
                            f"→ {self._testo_valore(atteso)}")
            self._imposta_campo(nome, atteso)
        # un modo di verifica o un intervallo scelti per una telecamera
        # scavalcano quelli generali appena ripristinati
        self._leggi_campi_telecamera()
        for voce in self._telecamere:
            for campo in ("modo_verifica", "intervallo_secondi"):
                if voce.get(campo) is not None:
                    cambiati.append(f"{voce.get('nome')}, {NOMI_LEGGIBILI[campo].lower()}: "
                                    f"come l'impostazione generale")
                    voce[campo] = None
        self._mostra_telecamera(self._indice_telecamera)
        self._esito.setText("i valori consigliati sono già impostati" if not cambiati
                            else "da salvare: " + "; ".join(cambiati))

    def _costruisci_telecamere(self) -> QFrame:
        g = self._gruppo("Telecamere")
        scelta = QHBoxLayout()
        scelta.setSpacing(S2)
        self._scelta_telecamera = QComboBox()
        self._scelta_telecamera.setFixedWidth(LARGHEZZA_CAMPO)
        self._scelta_telecamera.setAccessibleName("Telecamera da modificare")
        scelta.addWidget(self._scelta_telecamera, 0)
        for testo, aiuto, azione in (
            ("Aggiungi", "Aggiunge una telecamera alla postazione", self._aggiungi_telecamera),
            ("Rinomina", "Cambia il nome della telecamera selezionata", self._rinomina_telecamera),
            ("Rimuovi", "Rimuove la telecamera selezionata dalla postazione", self._rimuovi_telecamera),
        ):
            pulsante = QPushButton(testo)
            pulsante.setObjectName("PulsantePiccolo")
            pulsante.setToolTip(aiuto)
            pulsante.setAccessibleDescription(aiuto)
            pulsante.clicked.connect(azione)
            scelta.addWidget(pulsante, 0)
        scelta.addStretch(1)
        g.layout().addLayout(scelta)

        self._t_sorgente = QLineEdit()
        self._t_sorgente.setPlaceholderText("rtsp://… oppure 0, una cartella, sintetica")
        self._riga(g, "Sorgente", self._t_sorgente)
        self._t_attiva = QCheckBox("attiva")
        g.layout().addWidget(self._t_attiva)
        self._t_campo_visivo = QDoubleSpinBox()
        self._t_campo_visivo.setDecimals(2)
        self._t_campo_visivo.setSingleStep(1.0)
        self._t_campo_visivo.setRange(0.0, 999999.0)
        self._riga(g, "Campo visivo orizzontale (gradi)", self._t_campo_visivo)
        self._t_azimut = QDoubleSpinBox()
        self._t_azimut.setDecimals(2)
        self._t_azimut.setSingleStep(1.0)
        self._t_azimut.setRange(0.0, 999999.0)
        self._riga(g, "Azimut del centro dell'inquadratura (gradi)", self._t_azimut)
        self._t_coordinate = QLineEdit()
        self._t_coordinate.setPlaceholderText("43.812345, 11.012345 (vuoto: nessuna mappa)")
        self._riga(g, "Posizione della telecamera (lat, lon)", self._t_coordinate)

        self._scelta_telecamera.currentIndexChanged.connect(self._cambia_telecamera)
        self._nota(g, "Ogni telecamera ha sorgente, calibrazione e zone escluse "
                      "proprie. Le telecamere funzionano in parallelo: un guasto su "
                      "una non ferma le altre.\n"
                      "Le coordinate si copiano da una mappa e vengono usate "
                      "nell'allerta: il messaggio contiene il link al punto di "
                      "osservazione e la direzione. Indicano una DIREZIONE, non la "
                      "posizione del fuoco: VESTA non conosce la distanza.\n"
                      "La geometria si calibra una sola volta per ogni telecamera: "
                      "individua due riferimenti noti sull'orizzonte, misurane la "
                      "direzione con una bussola e ricava questi due valori. Senza "
                      "calibrazione l'allerta indica una direzione errata.")
        return g

    def _cambia_telecamera(self) -> None:
        indice = self._scelta_telecamera.currentIndex()
        if indice == self._indice_telecamera:
            return
        self._leggi_campi_telecamera()
        self._mostra_telecamera(indice)

    def _leggi_campi_telecamera(self) -> None:
        if not (0 <= self._indice_telecamera < len(self._telecamere)):
            return
        voce = self._telecamere[self._indice_telecamera]
        voce["sorgente"] = self._t_sorgente.text()
        voce["attiva"] = self._t_attiva.isChecked()
        voce["allerte_sospese_al_buio"] = self._t_buio.isChecked()
        voce["modo_verifica"] = self._t_modo_verifica.currentData()
        voce["intervallo_secondi"] = self._t_intervallo.value() or None
        voce["campo_visivo_gradi"] = self._t_campo_visivo.value()
        voce["azimut_centro"] = self._t_azimut.value()
        lat, lon, errore = _leggi_coordinate(self._t_coordinate.text())
        if errore:
            # coordinate non valide non si scartano in silenzio: il testo resta
            # invariato e il salvataggio viene rifiutato indicando il motivo
            self._errore_coordinate = f"{voce.get('nome')}: {errore}"
        else:
            self._errore_coordinate = ""
            voce["latitudine"], voce["longitudine"] = lat, lon
        voce["zone_escluse"] = self._editor_zone.zone()

    def _mostra_telecamera(self, indice: int) -> None:
        self._indice_telecamera = indice
        voce = self._telecamere[indice] if 0 <= indice < len(self._telecamere) else {}
        self._t_sorgente.setText(str(voce.get("sorgente") or ""))
        self._t_attiva.setChecked(bool(voce.get("attiva", True)))
        self._t_buio.setChecked(bool(voce.get("allerte_sospese_al_buio", False)))
        indice = self._t_modo_verifica.findData(voce.get("modo_verifica"))
        self._t_modo_verifica.setCurrentIndex(max(0, indice))
        self._t_intervallo.setValue(int(voce.get("intervallo_secondi") or 0))
        self._t_campo_visivo.setValue(float(voce.get("campo_visivo_gradi") or 0.0))
        self._t_azimut.setValue(float(voce.get("azimut_centro") or 0.0))
        lat, lon = voce.get("latitudine"), voce.get("longitudine")
        self._t_coordinate.setText(f"{float(lat):.6f}, {float(lon):.6f}"
                                   if lat is not None and lon is not None else "")
        self._errore_coordinate = ""
        self._editor_zone.imposta_zone(voce.get("zone_escluse"))
        self._aggiorna_numero_zone()
        # le zone si disegnano sul fotogramma di questa telecamera: con quello
        # della telecamera precedente si escluderebbe l'area sbagliata
        self._aggiorna_fotogramma_zone()

    def _elenca_telecamere(self, indice: int) -> None:
        self._scelta_telecamera.blockSignals(True)
        self._scelta_telecamera.clear()
        for voce in self._telecamere:
            self._scelta_telecamera.addItem(str(voce.get("nome") or "?"))
        indice = max(0, min(indice, len(self._telecamere) - 1))
        self._scelta_telecamera.setCurrentIndex(indice)
        self._scelta_telecamera.blockSignals(False)
        self._mostra_telecamera(indice)

    def _nome_libero(self, proposto: str, escludi: int = -1) -> bool:
        return not any(str(v.get("nome")) == proposto
                       for i, v in enumerate(self._telecamere) if i != escludi)

    def _aggiungi_telecamera(self) -> None:
        if len(self._telecamere) >= MAX_TELECAMERE:
            self._esito.setText(f"il numero massimo è {MAX_TELECAMERE} telecamere: oltre, "
                                f"non si garantisce un fotogramma al minuto.")
            return
        self._leggi_campi_telecamera()
        numero = len(self._telecamere) + 1
        while not self._nome_libero(f"Telecamera {numero}"):
            numero += 1
        self._telecamere.append({"nome": f"Telecamera {numero}", "sorgente": "0",
                                 "attiva": True, "campo_visivo_gradi": 60.0,
                                 "azimut_centro": 0.0, "zone_escluse": []})
        self._elenca_telecamere(len(self._telecamere) - 1)
        self._esito.setText("telecamera aggiunta: inserisci la sorgente e salva.")

    def _rinomina_telecamera(self) -> None:
        indice = self._indice_telecamera
        if not (0 <= indice < len(self._telecamere)):
            return
        vecchio = str(self._telecamere[indice].get("nome") or "")
        nuovo, confermato = QInputDialog.getText(self, "Rinomina telecamera",
                                                 "Nome della telecamera:", text=vecchio)
        nuovo = (nuovo or "").strip()
        if not confermato or not nuovo or nuovo == vecchio:
            return
        if not self._nome_libero(nuovo, escludi=indice):
            self._esito.setText(f"esiste già una telecamera con il nome {nuovo}.")
            return
        self._leggi_campi_telecamera()
        self._telecamere[indice]["nome"] = nuovo
        self._elenca_telecamere(indice)
        self._esito.setText("telecamera rinominata: gli eventi già registrati restano "
                            "associati al nome precedente.")

    def _rimuovi_telecamera(self) -> None:
        indice = self._indice_telecamera
        if not (0 <= indice < len(self._telecamere)):
            return
        if len(self._telecamere) <= 1:
            self._esito.setText("serve almeno una telecamera: per disattivarla "
                                "temporaneamente togli la spunta 'attiva'.")
            return
        nome = str(self._telecamere[indice].get("nome") or "")
        domanda = (f"Rimuovere {nome} dalla postazione?\n\n"
                   f"Le zone escluse e la calibrazione andranno perse. Gli eventi "
                   f"già registrati restano nello storico.")
        if not chiedi(self, "Rimuovere la telecamera?", domanda, "Rimuovi"):
            return
        self._telecamere.pop(indice)
        self._indice_telecamera = -1
        self._elenca_telecamere(min(indice, len(self._telecamere) - 1))
        self._esito.setText(f"{nome} rimossa: salva per applicare.")

    def _costruisci_zone(self) -> QFrame:
        g = self._gruppo("Zone escluse della telecamera selezionata")
        self._editor_zone = EditorZone(self._palette)
        g.layout().addWidget(self._editor_zone)

        comandi = QHBoxLayout()
        btn_rimuovi_ultima = QPushButton("Rimuovi l'ultima")
        btn_rimuovi_ultima.setObjectName("PulsantePiccolo")
        btn_rimuovi_ultima.clicked.connect(self._editor_zone.rimuovi_ultima)
        btn_rimuovi_tutte = QPushButton("Rimuovi tutte")
        btn_rimuovi_tutte.setObjectName("PulsantePiccolo")
        btn_rimuovi_tutte.clicked.connect(self._editor_zone.rimuovi_tutte)
        btn_aggiorna = QPushButton("Aggiorna fotogramma")
        btn_aggiorna.setObjectName("PulsantePiccolo")
        btn_aggiorna.clicked.connect(self._aggiorna_fotogramma_zone)
        comandi.addWidget(btn_rimuovi_ultima)
        comandi.addWidget(btn_rimuovi_tutte)
        comandi.addWidget(btn_aggiorna)
        comandi.addStretch(1)
        self._numero_zone = QLabel("", objectName="SezioneNota")
        comandi.addWidget(self._numero_zone)
        g.layout().addLayout(comandi)

        self._editor_zone.zoneModificate.connect(self._aggiorna_numero_zone)
        self._nota(g, "Trascina un rettangolo sulle aree che non devono mai generare "
                      "un'allerta: un camino che fuma ogni sera d'inverno, una strada "
                      "sterrata che solleva polvere, il tetto della sede. Sono i falsi "
                      "allarmi che portano a disattivare un sistema come questo. Le "
                      "zone si salvano con le altre impostazioni, in coordinate "
                      "relative: restano valide anche se cambia la risoluzione della "
                      "telecamera. Conta il centro del riquadro rilevato: un "
                      "pennacchio che parte dentro la zona e sale oltre viene "
                      "comunque rilevato.")
        return g

    def _costruisci_telegram(self) -> QFrame:
        g = self._gruppo("Notifiche Telegram")
        self._riga(g, "Token del bot", self._testo(
            "telegram_token", password=True, segnaposto="lascia vuoto per non cambiarlo"))
        self._riga(g, "Chat ID", self._testo("telegram_chat_id"))
        g.layout().addWidget(self._casella(
            "invio_attivo", "invio attivo (senza spunta le allerte vengono solo registrate)"))
        comandi = QHBoxLayout()
        self._btn_prova_telegram = QPushButton("Invia messaggio di prova")
        self._btn_prova_telegram.setObjectName("PulsantePiccolo")
        aiuto = "Usa il token e il Chat ID scritti qui sopra, anche prima di salvarli"
        self._btn_prova_telegram.setToolTip(aiuto)
        self._btn_prova_telegram.setAccessibleDescription(aiuto)
        self._btn_prova_telegram.clicked.connect(self._invia_prova_telegram)
        comandi.addWidget(self._btn_prova_telegram)
        comandi.addStretch(1)
        g.layout().addLayout(comandi)
        self._esito_telegram = QLabel("", objectName="SezioneNota")
        self._esito_telegram.setWordWrap(True)
        g.layout().addWidget(self._esito_telegram)
        g.layout().addWidget(self._casella(
            "rapporto_giornaliero", "rapporto giornaliero: un messaggio al giorno anche in assenza di eventi"))
        self._riga(g, "Ora del rapporto giornaliero", self._intero("ora_rapporto_giornaliero"))
        self._nota(g, "Il rapporto giornaliero serve a riconoscere un guasto: se NON "
                      "arriva, VESTA è ferma. Senza, il silenzio di un computer "
                      "spento è indistinguibile da mesi di sorveglianza senza eventi. "
                      "Riporta quanti fotogrammi sono stati analizzati nelle ultime "
                      "24 ore, quante allerte sono state inviate e chi ha cambiato "
                      "le impostazioni.")
        return g

    def _costruisci_controllo_esterno(self) -> QFrame:
        g = self._gruppo("Controllo esterno")
        self._riga(g, "Indirizzo", self._testo(
            "url_controllo_esterno", password=True,
            segnaposto="https://hc-ping.com/… · lascia vuoto per non cambiarlo"))
        self._nota(g, "Avvisa entro pochi minuti: VESTA contatta ogni 5 minuti un "
                      "servizio come Healthchecks.io, che scrive al gruppo Telegram se "
                      "il segnale smette di arrivare (PC spento, rete assente) o se "
                      "VESTA dichiara la sorveglianza degradata. Sul servizio: periodo "
                      "5 minuti, margine 10.")
        return g

    def _costruisci_telecamera_avanzata(self) -> QFrame:
        g = self._gruppo("Verifica e intervallo della telecamera selezionata")
        # non registrati in self._campi: sono campi della telecamera, letti e
        # scritti con gli altri in _leggi_campi_telecamera
        self._t_modo_verifica = QComboBox()
        for valore, testo in ((None, "come l'impostazione generale"),
                              ("richiesta", "richiesta"),
                              ("scadenza_anche_statico", "scade anche senza variazioni"),
                              ("disattivata", "disattivata")):
            self._t_modo_verifica.addItem(testo, valore)
        self._t_modo_verifica.setAccessibleName("Verifica temporale di questa telecamera")
        self._riga(g, "Verifica temporale di questa telecamera", self._t_modo_verifica)
        self._t_intervallo = QSpinBox()
        self._t_intervallo.setRange(0, 999999)
        self._t_intervallo.setSpecialValueText("come l'impostazione generale")
        self._riga(g, "Intervallo di questa telecamera (secondi)", self._t_intervallo)
        self._t_buio = QCheckBox("sospendi le allerte con il buio")
        self._t_buio.setToolTip("Di notte l'analisi prosegue ma nessuna allerta parte. "
                                "Serve a una telecamera senza verifica temporale, dove "
                                "le luci ferme generano allerte false.")
        g.layout().addWidget(self._t_buio)
        self._nota(g, "Valgono per la telecamera scelta in Telecamere: per esempio la "
                      "verifica disattivata solo su un preset FireWeb. Le soglie e il "
                      "filtro di persistenza valgono per tutte.")
        return g

    def _costruisci_registro(self) -> QFrame:
        g = self._gruppo("Registro delle modifiche")
        self._registro = QLabel("", objectName="SezioneNota")
        self._registro.setWordWrap(True)
        self._registro.setTextFormat(Qt.PlainText)
        g.layout().addWidget(self._registro)
        self._nota(g, f"Le ultime {VOCI_REGISTRO} modifiche, con l'utente di Windows "
                      f"che le ha salvate. Il registro completo è il file "
                      f"modifiche.jsonl nella cartella dei dati di VESTA.")
        return g

    def _costruisci_interruttore_avanzate(self) -> QHBoxLayout:
        riga = QHBoxLayout()
        riga.setSpacing(S3)
        self._btn_avanzate = QPushButton("Mostra impostazioni avanzate")
        self._btn_avanzate.setCheckable(True)
        self._btn_avanzate.toggled.connect(self._mostra_avanzate)
        riga.addWidget(self._btn_avanzate)
        self._riepilogo_avanzate = QLabel("", objectName="SezioneNota")
        self._riepilogo_avanzate.setWordWrap(True)
        riga.addWidget(self._riepilogo_avanzate, 1)
        return riga

    def _costruisci_avanzate(self) -> QWidget:
        self._avanzate = QWidget()
        colonna = QVBoxLayout(self._avanzate)
        colonna.setContentsMargins(0, 0, 0, 0)
        colonna.setSpacing(S4)
        avviso = QFrame()
        avviso.setObjectName("AvvisoGrave")
        disposizione = QVBoxLayout(avviso)
        disposizione.setContentsMargins(S3, S2, S3, S2)
        testo = QLabel("Valori misurati su 30 incendi reali: cambiarli peggiora quasi "
                       "sempre il rilevamento. Prima di salvare VESTA chiede conferma, "
                       "e ogni modifica viene registrata e segnalata nel rapporto "
                       "giornaliero su Telegram.")
        testo.setWordWrap(True)
        disposizione.addWidget(testo)
        comandi = QHBoxLayout()
        btn_predefiniti = QPushButton("Ripristina i valori consigliati")
        btn_predefiniti.setObjectName("PulsantePiccolo")
        btn_predefiniti.clicked.connect(self._ripristina_valori_predefiniti)
        comandi.addWidget(btn_predefiniti)
        comandi.addStretch(1)
        disposizione.addLayout(comandi)
        colonna.addWidget(avviso)
        colonna.addWidget(self._costruisci_analisi())
        colonna.addWidget(self._costruisci_soglie())
        colonna.addWidget(self._costruisci_telecamera_avanzata())
        colonna.addWidget(self._costruisci_controllo_esterno())
        colonna.addWidget(self._costruisci_archivio())
        colonna.addWidget(self._costruisci_registro())
        self._avanzate.setVisible(False)
        return self._avanzate

    def _mostra_avanzate(self, visibili: bool) -> None:
        self._avanzate.setVisible(visibili)
        self._btn_avanzate.setText("Nascondi impostazioni avanzate" if visibili
                                   else "Mostra impostazioni avanzate")

    def _costruisci_avvio_windows(self) -> QFrame:
        g = self._gruppo("Avvio con Windows")
        self._avvio_windows = {}
        for chiave, titolo in (("avvio", "Avvio automatico di VESTA"),
                               ("accesso", "Accesso automatico a Windows")):
            riga = QHBoxLayout()
            riga.setSpacing(S4)
            nome = QLabel(titolo, objectName="EtichettaCampo")
            nome.setMinimumWidth(260)
            stato = QLabel("…", objectName="SezioneNota")
            stato.setWordWrap(True)
            pulsante = QPushButton("…")
            pulsante.setObjectName("PulsantePiccolo")
            pulsante.clicked.connect(lambda _=False, c=chiave: self._comando_avvio_windows(c))
            riga.addWidget(nome)
            riga.addWidget(stato, 1)
            riga.addWidget(pulsante)
            g.layout().addLayout(riga)
            self._avvio_windows[chiave] = (stato, pulsante)
        self._nota(g, "Sul PC della postazione servono entrambi: dopo un'interruzione di "
                      "corrente Windows entra da solo e VESTA riparte senza nessuno "
                      "presente. Per l'accesso automatico Windows chiede i permessi di "
                      "amministratore e VESTA la password dell'utente, che resta cifrata "
                      "nel sistema. Conviene un utente Windows dedicato alla postazione.")
        return g

    def _costruisci_archivio(self) -> QFrame:
        g = self._gruppo("Archivio e conservazione dei dati")
        self._riga(g, "Giorni di conservazione", self._intero("giorni_conservazione"))
        self._nota(g, "Le allerte e le relative immagini non vengono mai cancellate: "
                      "documentano cosa ha rilevato VESTA e quando. Questo valore "
                      "riguarda solo i cicli senza eventi, che a un fotogramma al "
                      "minuto sono 1440 righe al giorno. La pulizia viene eseguita "
                      "una volta al giorno e riporta nel registro quanto ha eliminato.")
        return g


    def _costruisci_aspetto(self) -> QFrame:
        g = self._gruppo("Aspetto")
        # non passa da self._campi: è una preferenza della finestra, non un campo di Config
        self._movimento = QCheckBox("Disattiva l'animazione dell'indicatore")
        self._movimento.setChecked(movimento_ridotto())
        self._movimento.setAccessibleDescription(
            "Disattiva l'unica animazione dell'interfaccia; il colore dello stato resta visibile")
        self._movimento.toggled.connect(imposta_movimento_ridotto)
        g.layout().addWidget(self._movimento)
        self._nota(g, "L'indicatore della barra di stato lampeggia finché c'è una "
                      "situazione da controllare. Su una postazione accesa tutto il "
                      "giorno può risultare fastidioso: qui si disattiva mantenendo "
                      "il colore, che porta l'informazione.")
        return g

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        if not self._editor_zone.ha_fotogramma():
            self._aggiorna_fotogramma_zone()
        self._aggiorna_avvio_windows()

    def _esegui(self, funzione: Callable[[], Any], al_termine: Callable[[Any], None],
                al_fallimento: Callable[[str], None]) -> None:
        esegui(funzione, al_termine, al_fallimento)

    def _conferma(self, testo: str) -> bool:
        return chiedi(self, "Impostazioni misurate", testo, "Salva comunque")

    def _invia_prova_telegram(self) -> None:
        # il campo del token resta vuoto se non lo si cambia: vale quello salvato
        token = (self._campi["telegram_token"].text().strip()
                 or self._motore.config.telegram_token)
        chat = self._campi["telegram_chat_id"].text().strip()
        if not token or not chat:
            self._esito_telegram.setText("Servono il token del bot e il Chat ID.")
            return
        postazione = (self._campi["postazione"].text().strip()
                      or self._motore.config.postazione)
        self._btn_prova_telegram.setEnabled(False)
        self._esito_telegram.setText("Invio…")
        self._esegui(lambda: self.invia_prova(token, chat, postazione),
                     self._prova_telegram_conclusa, self._prova_telegram_fallita)

    def _prova_telegram_conclusa(self, esito) -> None:
        self._btn_prova_telegram.setEnabled(True)
        if not esito.consegnato:
            self._esito_telegram.setText(spiega_errore_telegram(esito.dettaglio))
            return
        testo = "Messaggio inviato: controlla che sia arrivato nel gruppo."
        if not self._campi["invio_attivo"].isChecked():
            testo += " Spunta invio attivo e premi Salva, altrimenti le allerte non partono."
        self._esito_telegram.setText(testo)

    def _prova_telegram_fallita(self, errore: str) -> None:
        self._btn_prova_telegram.setEnabled(True)
        self._esito_telegram.setText(spiega_errore_telegram(errore))

    def _aggiorna_avvio_windows(self) -> None:
        if self._avvio_windows is None:
            return

        def leggi():
            from strumenti import avvio_automatico
            from ...accesso_automatico import stato_corrente
            return avvio_automatico.stato_attivita(), stato_corrente()

        self._esegui(leggi, self._mostra_avvio_windows,
                     lambda errore: log.warning("stato dell'avvio con Windows non letto: %s",
                                                errore))

    def _mostra_avvio_windows(self, stati) -> None:
        avvio, accesso = stati
        self._stato_avvio_windows = {"avvio": avvio,
                                     "accesso": "attivo" if accesso and accesso.funziona
                                     else "non pronto"}
        stato, pulsante = self._avvio_windows["avvio"]
        testo, comando = {
            "attiva": ("attivo: VESTA si avvia trenta secondi dopo l'accesso a Windows e "
                       "si riavvia se si chiude", "Disattiva"),
            "altra copia": ("avvia un'altra copia di VESTA, in un'altra cartella", "Correggi"),
        }.get(avvio, ("non attivo: dopo un riavvio del PC VESTA resta chiusa", "Attiva"))
        stato.setText(testo)
        pulsante.setText(comando)
        stato, pulsante = self._avvio_windows["accesso"]
        if accesso is None:
            stato.setText("stato non leggibile")
            pulsante.setText("Configura")
        elif accesso.funziona:
            stato.setText(f"attivo per {accesso.utente_configurato}")
            pulsante.setText("Disattiva")
        else:
            stato.setText("non pronto: " + accesso.descrizione())
            pulsante.setText("Configura")
        for _, pulsante in self._avvio_windows.values():
            pulsante.setEnabled(True)
        if self._registra_installazione:
            self._registra_installazione = False
            self._aggiorna_installazione(avvio == "attiva",
                                         bool(accesso and accesso.funziona))

    @staticmethod
    def _aggiorna_installazione(avvio: bool, accesso: bool) -> None:
        # la disinstallazione e l'aggiornamento leggono da qui le scelte fatte
        from ... import installatore as inst
        from ...percorsi import cartella_eseguibile, compilato
        cartella = cartella_eseguibile()
        if compilato() and inst.installazione_valida(cartella):
            try:
                inst.aggiorna_installazione(cartella, avvio_automatico=avvio,
                                            accesso_automatico=accesso)
            except OSError as errore:
                log.warning("installazione.json non aggiornato: %s", errore)

    def _comando_avvio_windows(self, chiave: str) -> None:
        stato = self._stato_avvio_windows.get(chiave)
        if chiave == "avvio":
            from strumenti import avvio_automatico
            funzione = (avvio_automatico.rimuovi_attivita if stato == "attiva"
                        else avvio_automatico.installa_attivita)
        else:
            azione = "--disattiva" if stato == "attivo" else "--configura"

            def funzione():
                from ... import accesso_automatico as aa
                eseguibile, parametri = aa.comando_vesta(
                    f'accesso-automatico {azione} --utente "{aa.utente_corrente()}"')
                try:
                    codice = aa.esegui_come_amministratore(eseguibile, parametri)
                except aa.ErroreAccesso as errore:
                    return str(errore)
                return None if codice == 0 else "non completato, vedi il messaggio di Windows"
        for _, pulsante in self._avvio_windows.values():
            pulsante.setEnabled(False)
        self._esito.setText("Windows potrebbe chiedere i permessi di amministratore…"
                            if chiave == "accesso" else "")

        def concluso(errore) -> None:
            self._esito.setText(f"Avvio con Windows: {errore}" if errore else
                                "Avvio con Windows aggiornato.")
            self._registra_installazione = True
            self._aggiorna_avvio_windows()

        def fallito(errore: str) -> None:
            self._esito.setText(f"Avvio con Windows: {errore}")
            self._aggiorna_avvio_windows()

        self._esegui(funzione, concluso, fallito)

    def _aggiorna_riepilogo_avanzate(self) -> None:
        config, predefinita, telecamera = self._motore.config, Config(), Telecamera()
        diverse = [NOMI_LEGGIBILI.get(c, c) for c in CHIAVI_AVANZATE
                   if getattr(config, c) != getattr(predefinita, c)]
        diverse += [f"{t.nome}, {NOMI_LEGGIBILI.get(c, c).lower()}"
                    for t in config.telecamere for c in CHIAVI_AVANZATE_TELECAMERA
                    if getattr(t, c) != getattr(telecamera, c)]
        if not diverse:
            testo = "Tutte le impostazioni avanzate hanno i valori consigliati."
        elif len(diverse) == 1:
            testo = f"1 impostazione avanzata diversa dal valore consigliato: {diverse[0]}."
        else:
            testo = (f"{len(diverse)} impostazioni avanzate diverse dai valori "
                     f"consigliati: {', '.join(diverse)}.")
        self._riepilogo_avanzate.setText(testo)

    def _aggiorna_registro(self) -> None:
        righe = []
        for voce in reversed(leggi_modifiche()[-VOCI_REGISTRO:]):
            try:
                quando = datetime.fromisoformat(voce["istante"]).strftime("%d/%m/%Y %H:%M")
            except (KeyError, ValueError):
                quando = "?"
            modifiche = "; ".join(descrivi_modifica(m) for m in voce.get("modifiche") or [])
            righe.append(f"{quando} · {voce.get('utente') or '?'} "
                         f"({voce.get('origine') or 'origine sconosciuta'}): {modifiche}")
        self._registro.setText("\n".join(righe) or "Nessuna modifica registrata.")

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._editor_zone.imposta_palette(palette)


    def _aggiorna_fotogramma_zone(self) -> None:
        voce = (self._telecamere[self._indice_telecamera]
                if 0 <= self._indice_telecamera < len(self._telecamere) else {})
        dati = self._motore.ultimo_jpeg_di(voce.get("nome")) or self._motore.ultimo_jpeg
        if not dati:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(dati, "JPG"):
            self._editor_zone.imposta_fotogramma(pixmap)

    def _aggiorna_numero_zone(self) -> None:
        n = self._editor_zone.conteggio()
        if n:
            sostantivo = "zona" if n == 1 else "zone"
            self._numero_zone.setText(f"{n} {sostantivo}, da salvare con le impostazioni")
        else:
            self._numero_zone.setText("nessuna zona: tutta l'inquadratura viene analizzata")

    def _mostra_avvertenze(self, elenco) -> None:
        while self._avvisi.count():
            elemento = self._avvisi.takeAt(0)
            widget = elemento.widget()
            if widget:
                # setParent(None) prima di deleteLater: staccato subito, distrutto poi
                widget.setParent(None)
                widget.deleteLater()
        for testo in elenco or []:
            self._avvisi.addWidget(_crea_avviso(testo))

    def ricarica(self) -> None:
        self._carica()
        self._esito.setText("")

    def _carica(self) -> None:
        valori = self._motore.config.dati_mascherati()
        indice_scelto = max(0, self._indice_telecamera)
        for nome, campo in self._campi.items():
            valore = valori.get(nome)
            if isinstance(campo, QCheckBox):
                campo.setChecked(bool(valore))
            elif isinstance(campo, QLineEdit):
                if campo.echoMode() == QLineEdit.Password:
                    campo.clear()
                else:
                    testo = "" if valore is None else str(valore)
                    campo.setText(testo)
                    self._caricato[nome] = testo
            elif isinstance(campo, QComboBox):
                indice = campo.findData(valore)
                campo.setCurrentIndex(indice if indice >= 0 else 0)
            elif isinstance(campo, (QSpinBox, QDoubleSpinBox)):
                campo.setValue(valore if valore is not None else 0)
        self._telecamere = [dict(t) for t in (valori.get("telecamere") or [])]
        self._indice_telecamera = -1
        self._applica_limiti(valori.get("limiti") or {})
        self._elenca_telecamere(indice_scelto)
        self._mostra_avvertenze(valori.get("avvertenze"))
        self._aggiorna_riepilogo_avanzate()
        self._aggiorna_registro()

    def _applica_limiti(self, limiti: Dict[str, list]) -> None:
        per_telecamera = {"campo_visivo_gradi": self._t_campo_visivo, "azimut_centro": self._t_azimut}
        for nome, intervallo in limiti.items():
            campo = per_telecamera.get(nome) or self._campi.get(nome)
            if not isinstance(campo, (QSpinBox, QDoubleSpinBox)):
                continue
            minimo, massimo = intervallo
            passo = campo.singleStep() or 1
            nuovo_min = math.floor(minimo / passo) * passo
            nuovo_max = math.ceil(massimo / passo) * passo
            if isinstance(campo, QSpinBox):
                campo.setMinimum(int(nuovo_min))
                campo.setMaximum(int(nuovo_max))
            else:
                campo.setMinimum(float(nuovo_min))
                campo.setMaximum(float(nuovo_max))
        # il minimo resta 0, il valore che vuol dire "come l'impostazione
        # generale": un valore fra 1 e il minimo vero lo rifiuta Config.errori()
        if "intervallo_secondi" in limiti:
            self._t_intervallo.setMaximum(int(limiti["intervallo_secondi"][1]))

    def _salva(self) -> None:
        dati = {}
        scartati = []
        for nome, campo in self._campi.items():
            if isinstance(campo, QCheckBox):
                dati[nome] = campo.isChecked()
            elif isinstance(campo, QComboBox):
                dati[nome] = campo.currentData()
            elif isinstance(campo, QLineEdit):
                testo = campo.text()
                if campo.echoMode() == QLineEdit.Password and testo == "":
                    continue
                if "***" in testo:
                    if testo != self._caricato.get(nome):
                        scartati.append(nome)
                    continue
                dati[nome] = testo
            elif isinstance(campo, (QSpinBox, QDoubleSpinBox)):
                dati[nome] = campo.value()
        self._leggi_campi_telecamera()
        if self._errore_coordinate:
            self._esito.setText(self._errore_coordinate)
            return
        precedenti = {t.nome: t.sorgente for t in self._motore.config.telecamere}
        telecamere = []
        for voce in self._telecamere:
            voce = dict(voce)
            # la sorgente arriva mascherata: riscriverla sopra gli asterischi
            # salverebbe *** al posto della password RTSP
            if "***" in str(voce.get("sorgente") or ""):
                originale = precedenti.get(str(voce.get("nome")))
                if originale is None:
                    scartati.append(f"sorgente di {voce.get('nome')}")
                    continue
                voce["sorgente"] = originale
            telecamere.append(voce)
        dati["telecamere"] = telecamere

        nuova = Config(**vars(self._motore.config))
        try:
            nuova.aggiorna(dati)
        except ValueError as errore:
            self._esito.setText(str(errore))
            return
        misurate = [m for m in differenze(self._motore.config, nuova) if m.get("avanzata")]
        if misurate and not self._conferma(
                "Stai cambiando impostazioni misurate su 30 incendi reali:\n\n- "
                + "\n- ".join(descrivi_modifica(m) for m in misurate)
                + "\n\nCambiarle peggiora quasi sempre il rilevamento, e la modifica "
                  "comparirà nel rapporto giornaliero. Salvare comunque?"):
            self._esito.setText("Non salvato: nessuna impostazione è cambiata.")
            return

        try:
            da_riavviare = self._motore.applica_config(nuova)
        except Exception as errore:
            log.exception("applicazione della configurazione fallita")
            self._esito.setText(f"configurazione non applicata: {errore}. La sorveglianza "
                                f"prosegue con le impostazioni precedenti.")
            return
        try:
            nuova.salva(origine="impostazioni")
        except Exception as errore:
            log.exception("scrittura della configurazione fallita")
            self._esito.setText(f"configurazione applicata ma NON salvata su disco "
                                f"({errore}): al prossimo riavvio tornano le "
                                f"impostazioni precedenti.")
            return

        messaggio = (f"salvato; riavviare la sorveglianza per applicare: {', '.join(da_riavviare)}"
                     if da_riavviare else "salvato e applicato")
        if scartati:
            messaggio += (f". ATTENZIONE: {', '.join(scartati)} contiene ancora "
                          f"*** e non è stato modificato. Reinseriscilo per intero, "
                          f"password compresa.")
        self._esito.setText(messaggio)
        self._carica()
