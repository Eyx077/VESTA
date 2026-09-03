#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/pagine/impostazioni.py
Il modulo di configurazione. Porting diretto di caricaConfig()/salvaConfig()/
applicaLimiti() da app.js e dei fieldset di index.html (meno "Rete", sparita
con l'accesso via rete). Stessi automatismi del web, per le stesse ragioni:

- il token Telegram non arriva mai precompilato (campo password sempre vuoto,
  vuoto al salvataggio = "non toccarlo") e qualsiasi campo che torna indietro
  con "***" dentro (il valore mascherato che mostriamo noi) viene scartato
  invece di essere rispedito al motore, altrimenti si scriverebbe la stringa
  "***" sopra un segreto vero;
- i min/max dei numeri vengono da `Config.pubblica()["limiti"]` a ogni
  caricamento, mai da una copia locale -- sono gia' divergenti una volta;
- il modulo si allarga fino al gradino piu' vicino, non si stringe: un limite
  qui piu' severo di quello del motore blocca un valore che il motore
  accetterebbe, e il messaggio d'errore scritto per essere capito non si
  vede mai.
"""

from __future__ import annotations

import math
from typing import Dict

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from ..widget.colonna import Colonna
from ..widget.editor_zone import EditorZone
from ..stile import MARGINE_OMBRA, S2, S3, S4, S5, Palette, applica_ombra
from ...config import Config
from ...motore import MotoreVesta, log

LARGHEZZA_CAMPO = 320      # i campi non si allargano oltre: vedi _riga()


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
    def __init__(self, motore: MotoreVesta, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette
        self._campi: Dict[str, QWidget] = {}
        # Cosa c'era nei campi di testo all'ultimo caricamento: serve a
        # distinguere un campo non toccato da uno modificato male.
        self._caricato: Dict[str, str] = {}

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
        # Margine a destra e in basso perche' l'ombra delle card non venga
        # tagliata dal bordo dell'area scorrevole.
        orlo = MARGINE_OMBRA["sm"]
        colonna.setContentsMargins(0, orlo, orlo, orlo)

        colonna.addWidget(self._costruisci_postazione_sorgente())
        colonna.addWidget(self._costruisci_soglie())
        colonna.addWidget(self._costruisci_geometria())
        colonna.addWidget(self._costruisci_zone())
        colonna.addWidget(self._costruisci_telegram())
        colonna.addWidget(self._costruisci_archivio())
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

    # -- costruzione dei gruppi -------------------------------------------------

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
        # Il campo si ferma a LARGHEZZA_CAMPO e lo spazio che avanza resta
        # vuoto: uno spinbox da tre cifre largo mezzo schermo era la cosa
        # piu' sbagliata di questa pagina.
        riga = QHBoxLayout()
        riga.setSpacing(S4)
        nome = QLabel(etichetta, objectName="EtichettaCampo")
        nome.setMinimumWidth(260)
        nome.setWordWrap(True)
        campo.setFixedWidth(LARGHEZZA_CAMPO)   # fissa, non massima: larghezze
                                              # diverse fanno un bordo destro
                                              # a zig-zag lungo il modulo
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

    def _costruisci_postazione_sorgente(self) -> QFrame:
        g = self._gruppo("Postazione e sorgente")
        self._riga(g, "Nome postazione", self._testo("postazione"))
        self._riga(g, "Sorgente", self._testo(
            "sorgente", segnaposto="rtsp://… oppure 0, una cartella, sintetica"))
        g.layout().addWidget(self._bool("tiling", "analisi a tasselli"))
        self._nota(g, "Il tiling ritaglia la fascia dell'orizzonte a piena "
                      "risoluzione: vede molto meglio il fumo lontano e costa "
                      "circa un secondo in piu' per fotogramma, su sessanta "
                      "disponibili.")
        self._riga(g, "Intervallo fra i fotogrammi (secondi)", self._intero("intervallo_sec"))
        return g

    def _costruisci_soglie(self) -> QFrame:
        g = self._gruppo("Soglie e filtro temporale")
        self._riga(g, "Soglia rete A", self._reale("soglia_modello_a", 0.05))
        self._riga(g, "Soglia verifica B", self._reale("soglia_verifica_b", 0.05))
        self._riga(g, "Persistenza K (rilevazioni)", self._intero("persistenza_k"))
        self._riga(g, "Finestra N (minuti)", self._intero("persistenza_n"))
        self._riga(g, "Cooldown (minuti)", self._intero("cooldown_minuti"))
        self._nota(g, "Alzare K riduce i falsi allarmi e ritarda l'allerta di "
                      "(K−1) minuti. Abbassare la soglia A senza alzare K e' il "
                      "modo piu' rapido per essere sommersi di notifiche.")
        return g

    def _costruisci_geometria(self) -> QFrame:
        g = self._gruppo("Geometria — per dire alla squadra dove guardare")
        self._riga(g, "Campo visivo orizzontale (gradi)", self._reale("fov_gradi", 1.0))
        self._riga(g, "Azimut del centro inquadratura (gradi bussola)",
                   self._reale("azimut_centro", 1.0))
        self._nota(g, "Si calibra una volta sola: punta due riferimenti noti "
                      "sull'orizzonte, misura la loro direzione con una bussola "
                      "e ricava questi due numeri. Senza calibrazione l'allerta "
                      "indica una direzione sbagliata.")
        return g

    def _costruisci_zone(self) -> QFrame:
        g = self._gruppo("Zone da ignorare — camini, strade bianche, la sede")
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

    # -- ciclo di vita -----------------------------------------------------------

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        if not self._editor_zone.ha_fotogramma():
            self._aggiorna_fotogramma_zone()

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._editor_zone.imposta_palette(palette)

    # -- dati -------------------------------------------------------------------

    def _aggiorna_fotogramma_zone(self) -> None:
        dati = self._motore.ultimo_jpeg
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
                # setParent(None) prima di deleteLater: staccato dal layout ma
                # ancora figlio della pagina, l'avviso vecchio resta disegnato
                # dov'era finche' il ciclo eventi non lo elimina, e si vede
                # sovrapposto a quello nuovo.
                widget.setParent(None)
                widget.deleteLater()
        for testo in elenco or []:
            self._avvisi.addWidget(_crea_avviso(testo))

    def _carica(self) -> None:
        pub = self._motore.config.pubblica()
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
        self._editor_zone.imposta_zone(pub.get("zone_ignorate"))
        self._aggiorna_conta_zone()
        self._applica_limiti(pub.get("limiti") or {})
        self._mostra_avvertenze(pub.get("avvertenze"))

    def _applica_limiti(self, limiti: Dict[str, list]) -> None:
        for nome, intervallo in limiti.items():
            campo = self._campi.get(nome)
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
                    continue  # vuoto = non toccare
                if "***" in testo:
                    # Il valore mascherato tornato com'era: non e' stato
                    # cambiato, si scarta ed e' giusto cosi'.
                    #
                    # Ma se e' stato cambiato E contiene ancora *** -- il caso
                    # naturale di chi corregge l'indirizzo della telecamera
                    # senza riscrivere la password, perche' li' c'e' scritto
                    # *** e non si tocca -- scartarlo in silenzio significa
                    # rispondere "salvato e applicato subito" a una modifica
                    # che non e' avvenuta. Su un impianto che si riconfigura
                    # una volta l'anno, lo si scopre mesi dopo.
                    if testo != self._caricato.get(nome):
                        scartati.append(nome)
                    continue
                dati[nome] = testo
            elif isinstance(campo, (QSpinBox, QDoubleSpinBox)):
                dati[nome] = campo.value()
        dati["zone_ignorate"] = self._editor_zone.zone()

        nuova = Config(**vars(self._motore.config))
        try:
            nuova.aggiorna(dati)
        except ValueError as errore:
            self._esito.setText(str(errore))
            return

        # `aggiorna` valida, ma applicare e scrivere possono fallire dopo:
        # disco pieno, file in sola lettura, motore in uno stato strano. Senza
        # questa rete il motore resta con la configurazione nuova applicata a
        # caldo e il file su disco con quella vecchia -- cioe' al prossimo
        # riavvio la modifica sparisce e nessuno sa perche'.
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
