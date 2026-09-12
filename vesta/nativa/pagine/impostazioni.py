#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import math
import re
from typing import Any, Dict, List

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
VALORI_PROVATI = ("soglia_modello_a", "soglia_verifica_b", "scadenza_verifica_b",
                  "persistenza_k", "persistenza_n", "cooldown_minuti")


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

        testa = QHBoxLayout()
        titolo = QLabel("Impostazioni")
        titolo.setObjectName("SezioneTitolo")
        testa.addWidget(titolo)
        testa.addStretch(1)
        testa.addWidget(QLabel("alcune richiedono il riavvio della vigilanza",
                                objectName="SezioneNota"))
        radice.addLayout(testa)

        self._avvisi = QVBoxLayout()
        self._avvisi.setSpacing(S2)
        radice.addLayout(self._avvisi)

        scorrevole = QScrollArea()
        scorrevole.setWidgetResizable(True)
        scorrevole.setFrameShape(QScrollArea.NoFrame)
        contenuto = QWidget()
        colonna = QVBoxLayout(contenuto)
        colonna.setSpacing(S4)
        orlo = MARGINE_OMBRA["sm"]
        colonna.setContentsMargins(0, orlo, orlo, orlo)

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

    def _reale(self, nome: str, passo: float) -> QDoubleSpinBox:
        campo = QDoubleSpinBox()
        campo.setDecimals(2)
        campo.setSingleStep(passo)
        campo.setRange(0.0, 999999.0)
        self._campi[nome] = campo
        return campo

    def _bool(self, nome: str, etichetta: str) -> QCheckBox:
        campo = QCheckBox(etichetta)
        self._campi[nome] = campo
        return campo

    def _costruisci_postazione(self) -> QFrame:
        g = self._gruppo("Postazione")
        self._riga(g, "Nome postazione", self._testo("postazione"))
        g.layout().addWidget(self._bool("tiling", "analisi a tasselli"))
        self._nota(g, "Il tiling ritaglia la fascia dell'orizzonte a piena "
                      "risoluzione. Misurato su 18 incendi FIgLib: un incendio "
                      "in piu' su 18 e mezzo minuto prima, pagati con quasi il "
                      "triplo dei falsi positivi su cielo pulito e da tre a "
                      "tredici volte il calcolo per fotogramma. Non e' una "
                      "scelta ovvia: spegnilo se la postazione manda piu' "
                      "falsi allarmi di quanti la squadra ne sopporti.")
        self._riga(g, "Intervallo fra i fotogrammi (secondi)", self._intero("intervallo_sec"))
        return g

    def _costruisci_soglie(self) -> QFrame:
        g = self._gruppo("Soglie e filtro temporale")
        self._riga(g, "Soglia rete A", self._reale("soglia_modello_a", 0.05))
        self._riga(g, "Soglia verifica B", self._reale("soglia_verifica_b", 0.05))
        self._riga(g, "Scadenza verifica B (minuti)", self._intero("scadenza_verifica_b"))
        self._riga(g, "Persistenza K (rilevazioni)", self._intero("persistenza_k"))
        self._riga(g, "Finestra N (minuti)", self._intero("persistenza_n"))
        self._riga(g, "Cooldown (minuti)", self._intero("cooldown_minuti"))
        comandi = QHBoxLayout()
        btn_provati = QPushButton("Riporta ai valori provati")
        btn_provati.setObjectName("Piccolo")
        btn_provati.clicked.connect(self._valori_provati)
        comandi.addWidget(btn_provati)
        comandi.addStretch(1)
        g.layout().addLayout(comandi)
        self._nota(g, "Alzare K riduce i falsi allarmi e ritarda l'allerta di "
                      "(K−1) minuti. Abbassare la soglia A senza alzare K e' il "
                      "modo piu' rapido per essere sommersi di notifiche.\n"
                      "La scadenza dice per quanti minuti la verifica B puo' "
                      "trattenere un'allerta che la persistenza ha gia' confermato: "
                      "passati quelli l'allerta parte lo stesso, dichiarando che B "
                      "non era d'accordo. A zero, B torna a poter vietare per sempre.\n"
                      "Il pulsante rimette i valori di fabbrica: un config.json gia' "
                      "scritto non li riceve mai da solo, e resta con quelli di "
                      "quando e' nato. Li vedi qui prima di salvare.")
        return g

    def _valori_provati(self) -> None:
        fabbrica = Config()
        cambiati = []
        for nome in VALORI_PROVATI:
            campo = self._campi.get(nome)
            atteso = getattr(fabbrica, nome)
            if campo is None or campo.value() == atteso:
                continue
            cambiati.append(f"{ETICHETTE.get(nome, nome)}: "
                            f"{campo.value():g} → {atteso:g}")
            campo.setValue(atteso)
        self._esito.setText("erano gia' i valori di fabbrica" if not cambiati
                            else "da salvare — " + "; ".join(cambiati))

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
            ("Rinomina", "Cambia il nome della telecamera scelta", self._rinomina_telecamera),
            ("Rimuovi", "Toglie la telecamera scelta dalla postazione", self._rimuovi_telecamera),
        ):
            bottone = QPushButton(testo)
            bottone.setObjectName("Piccolo")
            bottone.setToolTip(aiuto)
            bottone.setAccessibleDescription(aiuto)
            bottone.clicked.connect(azione)
            scelta.addWidget(bottone, 0)
        scelta.addStretch(1)
        g.layout().addLayout(scelta)

        self._t_sorgente = QLineEdit()
        self._t_sorgente.setPlaceholderText("rtsp://… oppure 0, una cartella, sintetica")
        self._riga(g, "Sorgente", self._t_sorgente)
        self._t_attiva = QCheckBox("in vigilanza")
        g.layout().addWidget(self._t_attiva)
        self._t_fov = QDoubleSpinBox()
        self._t_fov.setDecimals(2)
        self._t_fov.setSingleStep(1.0)
        self._t_fov.setRange(0.0, 999999.0)
        self._riga(g, "Campo visivo orizzontale (gradi)", self._t_fov)
        self._t_azimut = QDoubleSpinBox()
        self._t_azimut.setDecimals(2)
        self._t_azimut.setSingleStep(1.0)
        self._t_azimut.setRange(0.0, 999999.0)
        self._riga(g, "Azimut del centro inquadratura (gradi bussola)", self._t_azimut)
        self._t_coordinate = QLineEdit()
        self._t_coordinate.setPlaceholderText("43.812345, 11.012345 — vuoto: nessuna mappa")
        self._riga(g, "Dove sta la telecamera (lat, lon)", self._t_coordinate)

        self._scelta_telecamera.currentIndexChanged.connect(self._cambia_telecamera)
        self._nota(g, "Ogni telecamera ha la sua sorgente, la sua calibrazione e le "
                      "sue zone da ignorare; le soglie e il filtro temporale valgono "
                      "per tutte. Le telecamere girano insieme, una per thread: una "
                      "che si guasta non ferma le altre.\n"
                      "Le coordinate della telecamera si copiano da una mappa e "
                      "servono all'allerta: il messaggio porta il link al punto di "
                      "vista e alla direzione. Restano una DIREZIONE, non una "
                      "posizione del fuoco: la distanza VESTA non la sa.\n"
                      "La geometria si calibra una volta sola, telecamera per "
                      "telecamera: punta due riferimenti noti sull'orizzonte, misura "
                      "la loro direzione con una bussola e ricava questi due numeri. "
                      "Senza calibrazione l'allerta indica una direzione sbagliata.")
        return g

    def _cambia_telecamera(self) -> None:
        indice = self._scelta_telecamera.currentIndex()
        if indice == self._indice_telecamera:
            return
        self._raccogli_telecamera()
        self._mostra_telecamera(indice)

    def _raccogli_telecamera(self) -> None:
        if not (0 <= self._indice_telecamera < len(self._telecamere)):
            return
        voce = self._telecamere[self._indice_telecamera]
        voce["sorgente"] = self._t_sorgente.text()
        voce["attiva"] = self._t_attiva.isChecked()
        voce["fov_gradi"] = self._t_fov.value()
        voce["azimut_centro"] = self._t_azimut.value()
        lat, lon, errore = _leggi_coordinate(self._t_coordinate.text())
        if errore:
            # le coordinate storte non si buttano in silenzio: si tiene il testo
            # com'e' e il salvataggio si rifiuta, dicendo cosa non va
            self._errore_coordinate = f"{voce.get('nome')}: {errore}"
        else:
            self._errore_coordinate = ""
            voce["latitudine"], voce["longitudine"] = lat, lon
        voce["zone_ignorate"] = self._editor_zone.zone()

    def _mostra_telecamera(self, indice: int) -> None:
        self._indice_telecamera = indice
        voce = self._telecamere[indice] if 0 <= indice < len(self._telecamere) else {}
        self._t_sorgente.setText(str(voce.get("sorgente") or ""))
        self._t_attiva.setChecked(bool(voce.get("attiva", True)))
        self._t_fov.setValue(float(voce.get("fov_gradi") or 0.0))
        self._t_azimut.setValue(float(voce.get("azimut_centro") or 0.0))
        lat, lon = voce.get("latitudine"), voce.get("longitudine")
        self._t_coordinate.setText(f"{float(lat):.6f}, {float(lon):.6f}"
                                   if lat is not None and lon is not None else "")
        self._errore_coordinate = ""
        self._editor_zone.imposta_zone(voce.get("zone_ignorate"))
        self._aggiorna_conta_zone()
        # le zone si disegnano sul fotogramma di QUESTA telecamera: con quello
        # della telecamera di prima si marcherebbe il cielo sbagliato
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

    def _nome_libero(self, proposto: str, salta: int = -1) -> bool:
        return not any(str(v.get("nome")) == proposto
                       for i, v in enumerate(self._telecamere) if i != salta)

    def _aggiungi_telecamera(self) -> None:
        if len(self._telecamere) >= MAX_TELECAMERE:
            self._esito.setText(f"il massimo e' {MAX_TELECAMERE} telecamere: oltre, "
                                f"un fotogramma al minuto non ci sta piu'.")
            return
        self._raccogli_telecamera()
        numero = len(self._telecamere) + 1
        while not self._nome_libero(f"Telecamera {numero}"):
            numero += 1
        self._telecamere.append({"nome": f"Telecamera {numero}", "sorgente": "0",
                                 "attiva": True, "fov_gradi": 60.0,
                                 "azimut_centro": 0.0, "zone_ignorate": []})
        self._elenca_telecamere(len(self._telecamere) - 1)
        self._esito.setText("telecamera aggiunta: scrivi la sorgente e salva.")

    def _rinomina_telecamera(self) -> None:
        indice = self._indice_telecamera
        if not (0 <= indice < len(self._telecamere)):
            return
        vecchio = str(self._telecamere[indice].get("nome") or "")
        nuovo, fatto = QInputDialog.getText(self, "Rinomina telecamera",
                                            "Nome della telecamera:", text=vecchio)
        nuovo = (nuovo or "").strip()
        if not fatto or not nuovo or nuovo == vecchio:
            return
        if not self._nome_libero(nuovo, salta=indice):
            self._esito.setText(f"c'e' gia' una telecamera che si chiama {nuovo}.")
            return
        self._raccogli_telecamera()
        self._telecamere[indice]["nome"] = nuovo
        self._elenca_telecamere(indice)
        self._esito.setText("rinominata: lo storico di prima resta sotto il nome "
                            "vecchio, che e' quello che era vero quando e' successo.")

    def _rimuovi_telecamera(self) -> None:
        indice = self._indice_telecamera
        if not (0 <= indice < len(self._telecamere)):
            return
        if len(self._telecamere) <= 1:
            self._esito.setText("serve almeno una telecamera: per spegnerla "
                                "temporaneamente togli la spunta 'in vigilanza'.")
            return
        nome = str(self._telecamere[indice].get("nome") or "")
        domanda = (f"Togliere {nome} dalla postazione?\n\n"
                   f"Le sue zone e la sua calibrazione si perdono. Gli eventi "
                   f"gia' registrati restano nello storico.")
        if QMessageBox.question(self, "Togliere la telecamera?", domanda,
                                QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) != QMessageBox.Yes:
            return
        self._telecamere.pop(indice)
        self._indice_telecamera = -1
        self._elenca_telecamere(min(indice, len(self._telecamere) - 1))
        self._esito.setText(f"{nome} tolta: salva per applicare.")

    def _costruisci_zone(self) -> QFrame:
        g = self._gruppo("Zone da ignorare — della telecamera scelta qui sopra")
        self._editor_zone = EditorZone(self._palette)
        g.layout().addWidget(self._editor_zone)

        comandi = QHBoxLayout()
        btn_annulla = QPushButton("Togli l'ultima")
        btn_annulla.setObjectName("Piccolo")
        btn_annulla.clicked.connect(self._editor_zone.togli_ultima)
        btn_pulisci = QPushButton("Togli tutte")
        btn_pulisci.setObjectName("Piccolo")
        btn_pulisci.clicked.connect(self._editor_zone.pulisci)
        btn_aggiorna = QPushButton("Aggiorna fotogramma")
        btn_aggiorna.setObjectName("Piccolo")
        btn_aggiorna.clicked.connect(self._aggiorna_fotogramma_zone)
        comandi.addWidget(btn_annulla)
        comandi.addWidget(btn_pulisci)
        comandi.addWidget(btn_aggiorna)
        comandi.addStretch(1)
        self._conta_zone = QLabel("", objectName="SezioneNota")
        comandi.addWidget(self._conta_zone)
        g.layout().addLayout(comandi)

        self._editor_zone.zoneModificate.connect(self._aggiorna_conta_zone)
        self._nota(g, "Trascina un rettangolo su quello che non deve mai far "
                      "scattare un'allerta. Un camino che fuma ogni sera "
                      "d'inverno, una strada bianca che alza polvere, il tetto "
                      "della sede: sono i falsi allarmi che fanno spegnere un "
                      "sistema come questo dopo una settimana. Le zone si "
                      "salvano con il resto delle impostazioni, in coordinate "
                      "relative: restano buone anche se un giorno cambia la "
                      "risoluzione della telecamera. Vale il centro del "
                      "riquadro rilevato: un pennacchio che parte dentro la "
                      "zona e sale fuori viene visto.")
        return g

    def _costruisci_telegram(self) -> QFrame:
        g = self._gruppo("Allerta Telegram")
        self._riga(g, "Token del bot", self._testo(
            "telegram_token", password=True, segnaposto="lascia vuoto per non cambiarlo"))
        self._riga(g, "Chat ID", self._testo("telegram_chat_id"))
        g.layout().addWidget(self._bool(
            "invio_reale", "invio reale (senza spunta scrive solo nel registro)"))
        g.layout().addWidget(self._bool(
            "battito", "battito quotidiano — un messaggio al giorno anche quando non succede niente"))
        self._riga(g, "Ora del battito", self._intero("battito_ora"))
        self._nota(g, "Il battito non serve a chi lo riceve: serve perche' se "
                      "NON arriva si sappia che VESTA e' ferma. Senza, il "
                      "silenzio di un computer spento e' identico al silenzio "
                      "di tre mesi di vigilanza tranquilla. Dice quanti "
                      "fotogrammi ha analizzato nelle ultime 24 ore e quante "
                      "allerte sono partite.")
        return g

    def _costruisci_archivio(self) -> QFrame:
        g = self._gruppo("Archivio — quanto tenere sul disco")
        self._riga(g, "Giorni di diagnostica da conservare", self._intero("giorni_diagnostica"))
        self._nota(g, "Le allerte non si cancellano mai, con le loro foto: sono "
                      "il verbale di cosa ha visto VESTA e quando. Questo numero "
                      "riguarda solo i minuti in cui non c'era niente, che a un "
                      "fotogramma al minuto sono 1440 righe al giorno e "
                      "crescono per sempre. La potatura gira una volta al "
                      "giorno e lascia scritto nel registro quanto ha tolto.")
        return g


    def _costruisci_aspetto(self) -> QFrame:
        g = self._gruppo("Aspetto")
        # NON passa da self._campi: e' una preferenza della finestra, non un campo di Config
        self._movimento = QCheckBox("ferma il pallino che pulsa")
        self._movimento.setChecked(movimento_ridotto())
        self._movimento.setAccessibleDescription(
            "Toglie l'unica animazione dell'interfaccia; il colore dello stato resta")
        self._movimento.toggled.connect(imposta_movimento_ridotto)
        g.layout().addWidget(self._movimento)
        self._nota(g, "Il pallino della fascia lampeggia finche' c'e' qualcosa da "
                      "guardare. Su una postazione accesa tutto il giorno puo' "
                      "dare fastidio: qui si spegne senza perdere il colore, che "
                      "e' quello che porta l'informazione.")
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

    def _aggiorna_conta_zone(self) -> None:
        n = self._editor_zone.conteggio()
        if n:
            parola = "zona" if n == 1 else "zone"
            self._conta_zone.setText(f"{n} {parola} — si salvano col modulo")
        else:
            self._conta_zone.setText("nessuna zona: tutta l'inquadratura viene analizzata")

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

    def _carica(self) -> None:
        pub = self._motore.config.pubblica()
        indice_scelto = max(0, self._indice_telecamera)
        for nome, campo in self._campi.items():
            valore = pub.get(nome)
            if isinstance(campo, QCheckBox):
                campo.setChecked(bool(valore))
            elif isinstance(campo, QLineEdit):
                if campo.echoMode() == QLineEdit.Password:
                    campo.clear()
                else:
                    testo = "" if valore is None else str(valore)
                    campo.setText(testo)
                    self._caricato[nome] = testo
            elif isinstance(campo, (QSpinBox, QDoubleSpinBox)):
                campo.setValue(valore if valore is not None else 0)
        self._telecamere = [dict(t) for t in (pub.get("telecamere") or [])]
        self._indice_telecamera = -1
        self._applica_limiti(pub.get("limiti") or {})
        self._elenca_telecamere(indice_scelto)
        self._mostra_avvertenze(pub.get("avvertenze"))

    def _applica_limiti(self, limiti: Dict[str, list]) -> None:
        per_telecamera = {"fov_gradi": self._t_fov, "azimut_centro": self._t_azimut}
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

    def _salva(self) -> None:
        dati = {}
        scartati = []
        for nome, campo in self._campi.items():
            if isinstance(campo, QCheckBox):
                dati[nome] = campo.isChecked()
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
        self._raccogli_telecamera()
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
                vera = precedenti.get(str(voce.get("nome")))
                if vera is None:
                    scartati.append(f"sorgente di {voce.get('nome')}")
                    continue
                voce["sorgente"] = vera
            telecamere.append(voce)
        dati["telecamere"] = telecamere

        nuova = Config(**vars(self._motore.config))
        try:
            nuova.aggiorna(dati)
        except ValueError as errore:
            self._esito.setText(str(errore))
            return

        try:
            pesanti = self._motore.applica_config(nuova)
        except Exception as errore:
            log.exception("applicazione della configurazione fallita")
            self._esito.setText(f"non applicata: {errore}. La vigilanza continua "
                                f"con le impostazioni di prima.")
            return
        try:
            nuova.salva()
        except Exception as errore:
            log.exception("scrittura della configurazione fallita")
            self._esito.setText(f"applicata adesso ma NON salvata su disco "
                                f"({errore}): al prossimo riavvio si torna "
                                f"alle impostazioni di prima.")
            return

        messaggio = (f"salvato — riavvia la vigilanza per applicare: {', '.join(pesanti)}"
                     if pesanti else "salvato e applicato subito")
        if scartati:
            messaggio += (f" — ATTENZIONE: {', '.join(scartati)} contiene ancora "
                          f"*** e non e' stato cambiato. Riscrivilo per intero, "
                          f"password compresa.")
        self._esito.setText(messaggio)
        self._carica()
