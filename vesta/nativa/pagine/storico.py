# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

from typing import Any, Dict, List, Optional

from PySide6.QtCore import QThreadPool, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QTableView,
    QVBoxLayout, QWidget,
)

from ..esecutore import EsecutoreComando
from ..stile import S1, S2, S3, S4, S5, Palette, applica_ombra
from ..widget.colonna import Colonna
from ..widget.tabella_eventi import COLONNA_TELECAMERA, COLONNE, ModelloEventi
from ... import config as cfgmod
from ...config import FILE_LOG, maschera_credenziali_nel_testo
from ...motore import Supervisore

PERIODO_AGGIORNAMENTO_MS = 3000
LIMITE_RIGHE = 100


def _diagnostica_completa(motore=None) -> Dict[str, Any]:
    # la config arriva dal motore, non dal disco: Config.carica() ripara un
    # config.json rotto riscrivendolo, e una pagina che voleva solo guardare non
    # deve toccare la configurazione della postazione
    d = cfgmod.diagnostica(getattr(motore, "config", None))
    # il rilevatore effettivamente in esecuzione, non quello che la config farebbe
    # caricare: se i pesi spariscono dopo l'avvio il motore passa al rilevatore
    # simulato, e un pannello che intanto nomina un .onnx direbbe che VESTA sorveglia
    rilevatore = getattr(motore, "rilevatore", None)
    if rilevatore is not None:
        d["modello_in_uso"] = getattr(rilevatore, "nome", "?")
        d["simulato"] = bool(getattr(rilevatore, "simulato", False))
    d["cartella_dati"] = str(cfgmod.CARTELLA_DATI)
    d["pesi_trovati"] = [str(p.relative_to(cfgmod.CARTELLA_PESI))
                         for p in sorted(cfgmod.CARTELLA_PESI.glob("**/*"))
                         if p.is_file() and p.suffix in {".pt", ".onnx", ".gz"}]
    return d


def _leggi_registro(righe: int = 200) -> List[str]:
    if not FILE_LOG.exists():
        return ["il registro non è ancora stato creato"]
    testo = FILE_LOG.read_text(encoding="utf-8", errors="replace")
    ultime = testo.splitlines()[-righe:]
    return [maschera_credenziali_nel_testo(r) for r in ultime] or ["il registro è vuoto"]


class _IndicatoreRiepilogo(QFrame):
    def __init__(self, etichetta: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CardInterna")
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(S4, S3, S4, S3)
        disposizione.setSpacing(S1)
        self._valore = QLabel("—", self)
        self._valore.setObjectName("CardValore")
        nome = QLabel(etichetta, self)
        nome.setObjectName("CardDescrizione")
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
        riga_indicatori = QHBoxLayout()
        riga_indicatori.setSpacing(S3)
        self._ind_cicli = _IndicatoreRiepilogo("fotogrammi analizzati")
        self._ind_allerte = _IndicatoreRiepilogo("allerte inviate")
        self._ind_al_giorno = _IndicatoreRiepilogo("allerte al giorno")
        self._ind_scartati = _IndicatoreRiepilogo("scartati dalla verifica temporale")
        self._ind_criterio = _IndicatoreRiepilogo("allerte del criterio in prova, non inviate")
        self._ind_criterio.setToolTip(
            "Criterio della luminosità, in prova: dove la verifica temporale non vede "
            "variazioni, controlla se la zona si è schiarita rispetto ai dintorni. "
            "Sulle sequenze FIgLib rileva 24 incendi su 30 invece di 22. Le sue allerte "
            "non vengono inviate: sono nello storico, con l'immagine, per giudicarle "
            "sulla telecamera reale prima di adottarlo.")
        for indicatore in (self._ind_cicli, self._ind_allerte, self._ind_al_giorno,
                           self._ind_scartati, self._ind_criterio):
            riga_indicatori.addWidget(indicatore, 1)
        pannello_misure.layout().addLayout(riga_indicatori)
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
        pannello_eventi = self._pannello("Eventi", "", extra=filtri)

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
            "Messaggi di funzionamento e di errore di VESTA. Le password delle "
            "telecamere vengono mascherate.", objectName="SezioneNota"), 1)
        self._btn_log = QPushButton("Mostra le ultime righe")
        self._btn_log.setObjectName("PulsantePiccolo")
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
        self._telecamere_registrate: List[str] = []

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
        intestazione = QHBoxLayout()
        intestazione.addWidget(QLabel(titolo, objectName="SezioneTitolo"))
        intestazione.addStretch(1)
        if nota:
            intestazione.addWidget(QLabel(nota, objectName="SezioneNota"))
        if extra is not None:
            intestazione.addWidget(extra)
        disposizione.addLayout(intestazione)
        return riquadro


    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self._aggiorna_tutto()
        # non nel timer da tre secondi: costa una scansione di CARTELLA_PESI, e la
        # riga mostra il modello in uso, che cambia solo riavviando il motore
        self._aggiorna_diagnostica()
        self._timer.start()

    def hideEvent(self, evento) -> None:
        super().hideEvent(evento)
        self._timer.stop()

    def imposta_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._modello_eventi.imposta_palette(palette)


    def _aggiorna_tutto(self) -> None:
        self._aggiorna_indicatori()
        self._aggiorna_telecamere()
        self._aggiorna_eventi()

    def _aggiorna_telecamere(self) -> None:
        try:
            registrate = self._motore.storico.telecamere_registrate()
        except Exception:
            return
        if registrate == self._telecamere_registrate:
            return
        self._telecamere_registrate = registrate
        scelta = self._scelta_telecamera.currentData()
        # ricostruire la lista fa scattare currentIndexChanged: senza il blocco
        # ogni aggiornamento rileggerebbe lo storico due volte
        self._scelta_telecamera.blockSignals(True)
        self._scelta_telecamera.clear()
        self._scelta_telecamera.addItem("tutte le telecamere", None)
        for nome in registrate:
            self._scelta_telecamera.addItem(nome, nome)
        indice = self._scelta_telecamera.findData(scelta)
        self._scelta_telecamera.setCurrentIndex(max(0, indice))
        self._scelta_telecamera.blockSignals(False)
        una_sola = len(registrate) < 2
        self._scelta_telecamera.setVisible(not una_sola)
        self._tabella.setColumnHidden(COLONNA_TELECAMERA, una_sola)

    def _aggiorna_indicatori(self) -> None:
        r = self._motore.storico.riepilogo(7)
        self._ind_cicli.imposta(r.get("cicli", "—"))
        self._ind_allerte.imposta(r.get("allerte", "—"))
        self._ind_al_giorno.imposta(r.get("allerte_al_giorno", "—"))
        self._ind_scartati.imposta(r.get("scartati_verifica", "—"))
        self._ind_criterio.imposta(r.get("allerte_criterio_luminosita", "—"))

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
        _riga("computer", str(d.get("computer", "?")))
        _riga("sistema", str(d.get("sistema", "?")))
        _riga("python", str(d.get("python", "?")))
        _riga("CPU / RAM", f"{d.get('cpu_core', '?')} core · {d.get('ram_gb', '?')} GB")
        _riga("larghezza di analisi", f"{d.get('larghezza_analisi_consigliata', '?')} px")
        _riga("onnxruntime", m.get("onnxruntime") or "assente")
        _riga("opencv", m.get("opencv") or "assente")
        _riga("PySide6", m.get("PySide6") or "assente")
        # requests non serve all'analisi ma all'invio: senza, VESTA rileva e non
        # avvisa, e chi è in sede legge questo pannello, non un terminale
        _riga("requests", m.get("requests") or "assente: le allerte non possono essere inviate")
        # quale modello è caricato, non quali file ci sono in VESTA-dati:
        # nell'eseguibile i pesi sono inclusi nel programma, e "nessuno, eseguire
        # installa" sarebbe falso due volte: lì il comando "installa" non esiste
        _riga("modello in uso",
              "rilevatore simulato: non rileva incendi reali" if d.get("simulato")
              else str(d.get("pesi") or "nessuno: VESTA non sta sorvegliando"))
        pesi = d.get("pesi_trovati") or []
        if pesi:
            _riga("altri pesi sul disco", "\n".join(pesi))
        _riga("cartella dati", str(d.get("cartella_dati", "")))
        if d.get("accesso_automatico"):
            _riga("accesso automatico", str(d["accesso_automatico"]))

    def _mostra_registro(self) -> None:
        self._btn_log.setEnabled(False)
        self._registro.show()
        self._registro.setPlainText("…")
        esecutore = EsecutoreComando(_leggi_registro, 200)

        def _finito(righe: List[str]) -> None:
            self._registro.setPlainText("\n".join(righe))
            self._btn_log.setEnabled(True)

        def _fallito(errore: str) -> None:
            self._registro.setPlainText(f"registro non leggibile: {errore}")
            self._btn_log.setEnabled(True)

        esecutore.segnali.finito.connect(_finito)
        esecutore.segnali.fallito.connect(_fallito)
        QThreadPool.globalInstance().start(esecutore)
