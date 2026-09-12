#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import QThreadPool, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QTableView,
    QVBoxLayout, QWidget,
)

from ..lavoro import ComandoWorker
from ..stile import S1, S2, S3, S4, S5, Palette, applica_ombra
from ..widget.colonna import Colonna
from ..widget.tabella_eventi import COLONNA_TELECAMERA, COLONNE, ModelloEventi
from ... import config as cfgmod
from ...config import FILE_LOG, maschera_credenziali_ovunque
from ...motore import Supervisore

PERIODO_AGGIORNAMENTO_MS = 3000
LIMITE_RIGHE = 100


def _diagnostica_completa(motore=None) -> Dict[str, Any]:
    # la config arriva dal motore, non dal disco: Config.carica() ripara un
    # config.json rotto riscrivendolo, e una pagina che voleva solo guardare non
    # deve toccare la configurazione della postazione
    d = cfgmod.diagnostica(getattr(motore, "config", None))
    # il rilevatore che gira DAVVERO, non quello che la config farebbe caricare:
    # se i pesi spariscono dopo l'avvio il motore ripiega sul finto, e un
    # pannello che intanto nomina un .onnx direbbe che VESTA sorveglia
    rilevatore = getattr(motore, "rilevatore", None)
    if rilevatore is not None:
        d["modello_in_uso"] = getattr(rilevatore, "nome", "?")
        d["finto"] = "FINTO" in str(getattr(rilevatore, "nome", ""))
    d["cartella_dati"] = str(cfgmod.CARTELLA_DATI)
    d["pesi_trovati"] = [str(p.relative_to(cfgmod.CARTELLA_PESI))
                         for p in sorted(cfgmod.CARTELLA_PESI.glob("**/*"))
                         if p.is_file() and p.suffix in {".pt", ".onnx", ".gz"}]
    return d


def _leggi_registro(righe: int = 200) -> List[str]:
    if not FILE_LOG.exists():
        return ["il registro non e' ancora stato creato"]
    testo = FILE_LOG.read_text(encoding="utf-8", errors="replace")
    ultime = testo.splitlines()[-righe:]
    return [maschera_credenziali_ovunque(r) for r in ultime] or ["il registro e' vuoto"]


class _Kpi(QFrame):
    def __init__(self, etichetta: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CardIncassata")
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S4, S3, S4, S3)
        disposizione.setSpacing(S1)
        self._valore = QLabel("—", self)
        self._valore.setObjectName("CardValore")
        nome = QLabel(etichetta, self)
        nome.setObjectName("CardSotto")
        nome.setWordWrap(True)
        disposizione.addWidget(self._valore)
        disposizione.addWidget(nome)

    def imposta(self, valore: Any) -> None:
        self._valore.setText(str(valore))


class PaginaStorico(QWidget):
    def __init__(self, motore: Supervisore, palette: Palette, parent=None) -> None:
        super().__init__(parent)
        self._motore = motore
        self._palette = palette

        esterno = QVBoxLayout(self)
        esterno.setContentsMargins(0, 0, 0, 0)
        scorrevole = QScrollArea()
        scorrevole.setWidgetResizable(True)
        scorrevole.setFrameShape(QScrollArea.NoFrame)
        esterno.addWidget(scorrevole)
        colonna = Colonna(spaziatura=S5, larghezza_massima=0)
        scorrevole.setWidget(colonna)
        radice = colonna.disposizione

        pannello_misure = self._pannello("Misure", "ultimi 7 giorni")
        riga_kpi = QHBoxLayout()
        riga_kpi.setSpacing(S3)
        self._kpi_cicli = _Kpi("fotogrammi analizzati")
        self._kpi_allerte = _Kpi("allerte inviate")
        self._kpi_algiorno = _Kpi("allerte al giorno")
        self._kpi_scartati = _Kpi("fermate dalla verifica fisica")
        for kpi in (self._kpi_cicli, self._kpi_allerte, self._kpi_algiorno, self._kpi_scartati):
            riga_kpi.addWidget(kpi, 1)
        pannello_misure.layout().addLayout(riga_kpi)
        radice.addWidget(pannello_misure)

        self._solo_allerte = QCheckBox("solo allerte")
        self._scelta_telecamera = QComboBox()
        self._scelta_telecamera.setMinimumWidth(180)
        self._scelta_telecamera.hide()
        filtri = QWidget()
        riga_filtri = QHBoxLayout(filtri)
        riga_filtri.setContentsMargins(0, 0, 0, 0)
        riga_filtri.setSpacing(S3)
        riga_filtri.addWidget(self._scelta_telecamera)
        riga_filtri.addWidget(self._solo_allerte)
        pannello_eventi = self._pannello("Flusso eventi", "", extra=filtri)

        self._modello_eventi = ModelloEventi(palette)
        self._tabella = QTableView()
        self._tabella.setModel(self._modello_eventi)
        self._tabella.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._tabella.setEditTriggers(QAbstractItemView.NoEditTriggers)
        intestazione = self._tabella.horizontalHeader()
        for indice in range(len(COLONNE)):
            intestazione.setSectionResizeMode(
                indice,
                QHeaderView.Stretch if COLONNE[indice] == "esito" else QHeaderView.ResizeToContents)
        intestazione.setHighlightSections(False)
        self._tabella.verticalHeader().hide()
        self._tabella.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self._tabella.setAlternatingRowColors(True)
        self._tabella.setShowGrid(False)
        self._tabella.setMinimumHeight(400)
        pannello_eventi.layout().addWidget(self._tabella, 1)
        radice.addWidget(pannello_eventi, 1)

        pannello_sistema = self._pannello("Sistema", "")
        self._diagnostica_form = QFormLayout()
        self._diagnostica_form.setLabelAlignment(Qt.AlignLeft)
        self._diagnostica_form.setFieldGrowthPolicy(QFormLayout.FieldsStayAtSizeHint)
        self._diagnostica_form.setHorizontalSpacing(S5)
        self._diagnostica_form.setVerticalSpacing(S2)
        pannello_sistema.layout().addLayout(self._diagnostica_form)
        radice.addWidget(pannello_sistema)

        pannello_registro = self._pannello("Registro", "")
        riga_registro = QHBoxLayout()
        riga_registro.addWidget(QLabel(
            "Quello che VESTA scrive quando qualcosa non va. Le password della "
            "telecamera non ci finiscono.", objectName="SezioneNota"), 1)
        self._btn_log = QPushButton("Mostra le ultime righe")
        self._btn_log.setObjectName("Piccolo")
        riga_registro.addWidget(self._btn_log)
        pannello_registro.layout().addLayout(riga_registro)
        self._registro = QPlainTextEdit()
        self._registro.setObjectName("Registro")
        self._registro.setReadOnly(True)
        self._registro.setMaximumBlockCount(2000)
        self._registro.setMinimumHeight(240)
        self._registro.hide()
        pannello_registro.layout().addWidget(self._registro)
        radice.addWidget(pannello_registro)

        self._tabella.setColumnHidden(COLONNA_TELECAMERA, True)
        self._telecamere_viste: List[str] = []

        self._solo_allerte.toggled.connect(lambda _: self._aggiorna_eventi())
        self._scelta_telecamera.currentIndexChanged.connect(lambda _: self._aggiorna_eventi())
        self._btn_log.clicked.connect(self._mostra_registro)

        self._timer = QTimer(self)
        self._timer.setInterval(PERIODO_AGGIORNAMENTO_MS)
        self._timer.timeout.connect(self._aggiorna_tutto)

        self._aggiorna_diagnostica()


    def _pannello(self, titolo: str, nota: str, extra: Optional[QWidget] = None) -> QFrame:
        riquadro = QFrame()
        riquadro.setObjectName("Card")
        applica_ombra(riquadro, self._palette, "sm")
        disposizione = QVBoxLayout(riquadro)
        disposizione.setContentsMargins(S5, S4, S5, S4)
        disposizione.setSpacing(S3)
        testa = QHBoxLayout()
        testa.addWidget(QLabel(titolo, objectName="SezioneTitolo"))
        testa.addStretch(1)
        if nota:
            testa.addWidget(QLabel(nota, objectName="SezioneNota"))
        if extra is not None:
            testa.addWidget(extra)
        disposizione.addLayout(testa)
        return riquadro


    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._aggiorna_tutto()
        # non nel timer da tre secondi: costa un giro di CARTELLA_PESI, e la
        # riga dice cosa gira adesso, che cambia solo riavviando il motore
        self._aggiorna_diagnostica()
        self._timer.start()

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._timer.stop()

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._modello_eventi.imposta_palette(palette)


    def _aggiorna_tutto(self) -> None:
        self._aggiorna_kpi()
        self._aggiorna_telecamere()
        self._aggiorna_eventi()

    def _aggiorna_telecamere(self) -> None:
        try:
            viste = self._motore.storico.telecamere_viste()
        except Exception:
            return
        if viste == self._telecamere_viste:
            return
        self._telecamere_viste = viste
        scelta = self._scelta_telecamera.currentData()
        # ricostruire la lista fa scattare currentIndexChanged: senza il blocco
        # ogni giro d'aggiornamento rileggerebbe lo storico due volte
        self._scelta_telecamera.blockSignals(True)
        self._scelta_telecamera.clear()
        self._scelta_telecamera.addItem("tutte le telecamere", None)
        for nome in viste:
            self._scelta_telecamera.addItem(nome, nome)
        indice = self._scelta_telecamera.findData(scelta)
        self._scelta_telecamera.setCurrentIndex(max(0, indice))
        self._scelta_telecamera.blockSignals(False)
        una_sola = len(viste) < 2
        self._scelta_telecamera.setVisible(not una_sola)
        self._tabella.setColumnHidden(COLONNA_TELECAMERA, una_sola)

    def _aggiorna_kpi(self) -> None:
        r = self._motore.storico.riepilogo(7)
        self._kpi_cicli.imposta(r.get("cicli", "—"))
        self._kpi_allerte.imposta(r.get("allerte", "—"))
        self._kpi_algiorno.imposta(r.get("allerte_al_giorno", "—"))
        self._kpi_scartati.imposta(r.get("scartati_da_B", "—"))

    def _aggiorna_eventi(self) -> None:
        eventi = self._motore.storico.ultimi(LIMITE_RIGHE, self._solo_allerte.isChecked(),
                                             self._scelta_telecamera.currentData())
        self._modello_eventi.imposta_eventi(eventi)

    def _aggiorna_diagnostica(self) -> None:
        d = _diagnostica_completa(self._motore)
        m = d.get("moduli") or {}

        while self._diagnostica_form.rowCount():
            self._diagnostica_form.removeRow(0)

        def _riga(etichetta: str, valore: str) -> None:
            self._diagnostica_form.addRow(QLabel(etichetta, objectName="EtichettaCampo"), QLabel(valore))

        versione = d.get("vesta", "?")
        if d.get("revisione"):
            versione += f" · {d['revisione']}"
        _riga("VESTA", versione)
        _riga("macchina", str(d.get("macchina", "?")))
        _riga("sistema", str(d.get("sistema", "?")))
        _riga("python", str(d.get("python", "?")))
        _riga("CPU / RAM", f"{d.get('cpu_nuclei', '?')} nuclei · {d.get('ram_gb', '?')} GB")
        _riga("buffer analisi", f"{d.get('lato_analisi_consigliato', '?')} px")
        _riga("onnxruntime", m.get("onnxruntime") or "assente")
        _riga("opencv", m.get("opencv") or "assente")
        _riga("PySide6", m.get("PySide6") or "assente")
        # requests non serve ad analizzare ma a spedire: senza, VESTA rileva e
        # non avvisa, e chi sta in sede legge questo pannello, non un terminale
        _riga("requests", m.get("requests") or "assente — nessuna allerta partira'")
        # QUALE rete e' caricata, non quali file ci sono in VESTA-dati: nel
        # pacchetto compilato i pesi stanno dentro il programma, e "nessuno --
        # esegui installa" sarebbe falso due volte, perche' congelata
        # "installa" non e' nemmeno un comando che esiste
        _riga("rete in uso",
              "il modello di prova: NON rileva incendi veri" if d.get("finto")
              else str(d.get("pesi") or "nessuna — VESTA non sta sorvegliando"))
        pesi = d.get("pesi_trovati") or []
        if pesi:
            _riga("altri pesi sul disco", "\n".join(pesi))
        _riga("cartella dati", str(d.get("cartella_dati", "")))

    def _mostra_registro(self) -> None:
        self._btn_log.setEnabled(False)
        self._registro.show()
        self._registro.setPlainText("…")
        worker = ComandoWorker(_leggi_registro, 200)

        def _finito(righe: List[str]) -> None:
            self._registro.setPlainText("\n".join(righe))
            self._btn_log.setEnabled(True)

        def _fallito(errore: str) -> None:
            self._registro.setPlainText(f"registro non leggibile: {errore}")
            self._btn_log.setEnabled(True)

        worker.segnali.finito.connect(_finito)
        worker.segnali.fallito.connect(_fallito)
        QThreadPool.globalInstance().start(worker)
