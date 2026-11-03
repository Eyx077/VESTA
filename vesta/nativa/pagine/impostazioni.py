#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import math
import re
from typing import Any, Dict, List

from PySide6.QtCore import Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea, QSpinBox,
    QVBoxLayout, QWidget,
)

from ..widget.colonna import Colonna
from ..widget.editor_zone import EditorZone
from ..stile import (MARGINE_OMBRA, S2, S3, S4, S5, Palette, applica_ombra,
                      imposta_movimento_ridotto, movimento_ridotto)
from ...config import ETICHETTE, MAX_TELECAMERE, Config
from ...motore import Supervisore, log

LARGHEZZA_CAMPO = 320
VALORI_PREDEFINITI = ("soglia_rilevamento", "soglia_verifica", "scadenza_verifica",
                      "persistenza_k", "persistenza_n", "pausa_allerte_minuti")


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

    def __init__(self, motore: Supervisore, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._campi: Dict[str, QWidget] = {}
        self._caricato: Dict[str, str] = {}
        self._telecamere: List[Dict[str, Any]] = []
        self._indice_telecamera = -1
        self._errore_coordinate = ""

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
        colonna.addWidget(self._costruisci_soglie())
        colonna.addWidget(self._costruisci_telegram())
        colonna.addWidget(self._costruisci_archivio())
        colonna.addWidget(self._costruisci_aspetto())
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
        g.layout().addWidget(self._casella("analisi_a_tasselli", "analisi a tasselli"))
        self._nota(g, "L'analisi a tasselli esamina la banda dell'orizzonte a piena "
                      "risoluzione. Alla soglia predefinita, su 30 incendi FIgLib, "
                      "ne rileva 19 invece dei 22 dell'inquadratura intera, con quasi "
                      "il triplo dei falsi positivi su cielo sereno e un calcolo per "
                      "fotogramma fino a tredici volte maggiore. Per questo è spenta "
                      "per impostazione predefinita.")
        self._riga(g, "Intervallo fra i fotogrammi (secondi)", self._intero("intervallo_secondi"))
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
        comandi = QHBoxLayout()
        btn_predefiniti = QPushButton("Ripristina valori predefiniti")
        btn_predefiniti.setObjectName("PulsantePiccolo")
        btn_predefiniti.clicked.connect(self._ripristina_valori_predefiniti)
        comandi.addWidget(btn_predefiniti)
        comandi.addStretch(1)
        g.layout().addLayout(comandi)
        self._nota(g, "Alzare K riduce i falsi allarmi ma perde gli incendi il cui "
                      "pennacchio si sposta fra le celle: misurato su quattro "
                      "sequenze, K=3 le rileva tutte, K=6 solo due. Abbassare la "
                      "soglia di rilevamento senza alzare K moltiplica le notifiche.\n"
                      "La scadenza indica per quanti minuti la verifica temporale può "
                      "trattenere un'allerta già confermata dalla persistenza: "
                      "trascorso questo tempo VESTA invia l'allerta lo stesso e "
                      "segnala che la verifica non l'ha confermata. Con valore zero "
                      "la verifica può bloccare l'allerta senza limite di tempo.\n"
                      "Il pulsante ripristina i valori predefiniti: un config.json "
                      "esistente non li riceve e conserva quelli con cui l'hai "
                      "creato. I nuovi valori compaiono qui prima del "
                      "salvataggio.")
        return g

    def _ripristina_valori_predefiniti(self) -> None:
        predefinita = Config()
        cambiati = []
        for nome in VALORI_PREDEFINITI:
            campo = self._campi.get(nome)
            atteso = getattr(predefinita, nome)
            if campo is None or campo.value() == atteso:
                continue
            cambiati.append(f"{ETICHETTE.get(nome, nome)}: "
                            f"{campo.value():g} → {atteso:g}")
            campo.setValue(atteso)
        self._esito.setText("i valori predefiniti sono già impostati" if not cambiati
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
        self._t_buio = QCheckBox("sospendi le allerte con il buio")
        self._t_buio.setToolTip("Di notte l'analisi prosegue ma nessuna allerta parte. "
                                "Serve a una telecamera senza verifica temporale, dove "
                                "le luci ferme generano allerte false.")
        g.layout().addWidget(self._t_buio)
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
                      "proprie, e può avere una verifica temporale e un intervallo "
                      "diversi da quelli generali: per esempio la verifica "
                      "disattivata solo su un preset FireWeb. Le soglie e il "
                      "filtro di persistenza valgono per tutte. "
                      "Le telecamere funzionano in parallelo, una per thread: un "
                      "guasto su una non ferma le altre.\n"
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
        # le zone si disegnano sul fotogramma di QUESTA telecamera: con quello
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
        if QMessageBox.question(self, "Rimuovere la telecamera?", domanda,
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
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
        g.layout().addWidget(self._casella(
            "rapporto_giornaliero", "rapporto giornaliero: un messaggio al giorno anche in assenza di eventi"))
        self._riga(g, "Ora del rapporto giornaliero", self._intero("ora_rapporto_giornaliero"))
        self._riga(g, "Controllo esterno (indirizzo)", self._testo(
            "url_controllo_esterno", password=True,
            segnaposto="https://hc-ping.com/… · lascia vuoto per non cambiarlo"))
        self._nota(g, "Il rapporto giornaliero serve a riconoscere un guasto: se NON "
                      "arriva, VESTA è ferma. Senza, il silenzio di un computer "
                      "spento è indistinguibile da mesi di sorveglianza senza eventi. "
                      "Riporta quanti fotogrammi sono stati analizzati nelle ultime "
                      "24 ore e quante allerte sono state inviate.\n"
                      "Il controllo esterno avvisa invece entro pochi minuti: VESTA "
                      "contatta ogni 5 minuti un servizio come Healthchecks.io, che "
                      "scrive al gruppo Telegram se il segnale smette di arrivare "
                      "(PC spento, rete assente) o se VESTA dichiara la sorveglianza "
                      "degradata. Sul servizio: periodo 5 minuti, margine 10.")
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
        # NON passa da self._campi: è una preferenza della finestra, non un campo di Config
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

        try:
            da_riavviare = self._motore.applica_config(nuova)
        except Exception as errore:
            log.exception("applicazione della configurazione fallita")
            self._esito.setText(f"configurazione non applicata: {errore}. La sorveglianza "
                                f"prosegue con le impostazioni precedenti.")
            return
        try:
            nuova.salva()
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
