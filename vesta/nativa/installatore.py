# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Callable, List, Optional

from .. import __version__
from .. import accesso_automatico as aa
from .. import installatore as inst
from ..percorsi import cartella_eseguibile, compilato, risorsa

PASSI = ["Benvenuto", "Destinazione", "Opzioni", "Installazione", "Completata"]
P_BENVENUTO, P_DESTINAZIONE, P_OPZIONI, P_INSTALLAZIONE, P_COMPLETATA = range(5)


def cartella_dati() -> Path:
    return Path(os.environ.get("VESTA_DATI", Path.home() / "VESTA-dati"))


def archivio_incluso() -> Path:
    return risorsa(f"programma/{inst.NOME_ARCHIVIO}")


def dimensione_archivio_mb(archivio: Path) -> Optional[float]:
    try:
        with zipfile.ZipFile(archivio) as pacchetto:
            return sum(v.file_size for v in pacchetto.infolist()) / 1e6
    except (OSError, zipfile.BadZipFile):
        return None


def esegui_installazione(archivio: Path, cartella: Path, desktop: bool, menu_start: bool,
                         avvio_automatico: bool, registra: bool,
                         avanzamento: Optional[inst.Avanzamento] = None,
                         accesso_automatico: bool = False) -> dict:
    precedenti = [c for c in inst.leggi_installazione(cartella).get("collegamenti") or []
                  if Path(c).exists()]
    dati_installazione = inst.installa_programma(archivio, cartella, __version__, avanzamento)

    avvisi: List[str] = []
    registrata = False
    if registra:
        try:
            inst.registra_in_app_installate(cartella, __version__,
                                            dati_installazione["dimensione_kb"])
            registrata = True
        except OSError as errore:
            avvisi.append(f"impossibile registrare VESTA in App installate: {errore}")

    creati, altri = inst.crea_collegamenti(cartella, desktop, menu_start)
    avvisi += altri

    avvio = False
    if avvio_automatico:
        errore = inst.installa_avvio_automatico(cartella)
        avvio = errore is None
        if errore:
            avvisi.append(errore)

    accesso = False
    if avvio and accesso_automatico:
        errore = inst.configura_accesso_automatico(cartella)
        accesso = errore is None
        if errore:
            avvisi.append(errore)

    if not accesso:
        stato = aa.stato_corrente()
        accesso = bool(stato and stato.funziona)

    # un aggiornamento senza collegamenti non deve dimenticare quelli esistenti:
    # puntano allo stesso exe, e la disinstallazione rimuove solo quelli che conosce
    collegamenti = sorted(set(precedenti) | set(creati))
    inst.aggiorna_installazione(cartella, collegamenti=collegamenti, registrata=registrata,
                                avvio_automatico=avvio, accesso_automatico=accesso)
    return {"cartella": str(cartella), "versione": __version__, "avvisi": avvisi,
            "collegamenti": collegamenti, "avvio_automatico": avvio,
            "accesso_automatico": accesso, "registrata": registrata}


ACCESSO_ANCORA_ATTIVO = (
    "accesso automatico a Windows ancora attivo: il PC entra senza password. Per "
    "toglierlo: tasto Windows + R, netplwiz, poi spuntare la richiesta di nome utente "
    "e password")


def domanda_accesso_automatico(stato: Optional[aa.StatoAccesso]) -> Optional[str]:
    # un accesso automatico configurato per un altro utente non l'ha attivato VESTA
    if stato is None or not stato.per_questo_utente:
        return None
    return (f"L'accesso automatico a Windows è attivo per {stato.utente_configurato}: "
            "dopo un riavvio il PC entra senza password. Senza VESTA non serve più, e "
            "conviene disattivarlo (Windows chiederà i permessi di amministratore).")


def disattiva_accesso_automatico() -> Optional[str]:
    try:
        codice = aa.esegui_come_amministratore(*aa.comando_vesta(
            f'accesso-automatico --disattiva --utente "{aa.utente_corrente()}"'))
    except aa.ErroreAccesso as errore:
        return str(errore)
    stato = aa.stato_corrente()
    if stato is not None and stato.attivo:
        return f"è ancora attivo (codice di uscita {codice})"
    return None


def finestra_disinstallazione(versione: str, cartella: Path, domanda: Optional[str]):
    from PySide6.QtWidgets import QCheckBox
    from .widget.domanda import finestra_domanda
    testo = (f"Disinstallare VESTA {versione} da {cartella}?\n\n"
             "Verranno rimossi il programma, i collegamenti e l'avvio automatico.\n\n"
             f"I dati restano in {cartella_dati()}: impostazioni, storico e immagini. "
             "Per eliminarli, cancella manualmente quella cartella.")
    if domanda:
        testo += "\n\n" + domanda
    finestra = finestra_domanda(None, "Disinstalla VESTA", testo, "Disinstalla")
    casella = None
    if domanda:
        casella = QCheckBox("Disattiva anche l'accesso automatico a Windows")
        casella.setChecked(True)
        finestra.setCheckBox(casella)
    return finestra, casella


def _chiudi_splash() -> None:
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass


def _installa_senza_interfaccia(args, archivio: Path) -> int:
    rapporto: dict = {"versione": __version__}
    codice = 1
    try:
        cartella = Path(args.destinazione) if args.destinazione else inst.cartella_predefinita()
        integrazione = not args.senza_integrazione
        rapporto.update(esegui_installazione(archivio, cartella, desktop=integrazione,
                                             menu_start=integrazione,
                                             avvio_automatico=integrazione and args.avvio_automatico,
                                             registra=integrazione))
        rapporto["esito"] = "installata"
        if args.verifica:
            rapporto["diagnostica"] = inst.diagnostica_installata(cartella)
        codice = 0
    except (inst.ErroreInstallazione, OSError) as errore:
        rapporto.update(esito="non_riuscita", errore=str(errore))
    if args.rapporto:
        Path(args.rapporto).write_text(json.dumps(rapporto, indent=2, ensure_ascii=False),
                                       encoding="utf-8")
    return codice


def _prepara_applicazione(identita: str):
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    from . import stile

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(identita)
        except Exception:
            pass
    applicazione = QApplication.instance() or QApplication(sys.argv[:1])
    applicazione.setApplicationName("VESTA")
    applicazione.setOrganizationName("VAB-CM")
    icona = stile.CARTELLA_RISORSE / "icona.ico"
    if icona.exists():
        applicazione.setWindowIcon(QIcon(str(icona)))
    # Fusion prima del QSS: altrimenti su Windows metà del foglio di stile è ignorata
    applicazione.setStyle("Fusion")
    tipografia = stile.carica_tipografia()
    palette = stile.palette_preferita()
    applicazione.setStyleSheet(stile.foglio_qss(palette, tipografia))
    return applicazione


def crea_finestra(archivio: Path):
    from PySide6.QtCore import Qt, QThread, Signal
    from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
                                   QLineEdit, QProgressBar, QPushButton, QStackedWidget,
                                   QVBoxLayout, QWidget)
    from . import stile as s

    class ThreadInstallazione(QThread):
        progresso = Signal(int, str)
        completata = Signal(dict)
        fallita = Signal(str)

        def __init__(self, operazione: Callable[[inst.Avanzamento], dict]):
            super().__init__()
            self._operazione = operazione

        def run(self) -> None:
            def avanzamento(elaborati: int, totale: int, nome: str) -> None:
                self.progresso.emit(int(1000 * elaborati / max(totale, 1)), nome)
            try:
                self.completata.emit(self._operazione(avanzamento))
            except inst.ErroreInstallazione as errore:
                self.fallita.emit(str(errore))
            except Exception as errore:
                self.fallita.emit(f"{type(errore).__name__}: {errore}")

    def etichetta(testo: str, nome: str, a_capo: bool = True) -> QLabel:
        e = QLabel(testo)
        e.setObjectName(nome)
        e.setWordWrap(a_capo)
        return e

    def riquadro(nome: str, testi: List[str]) -> QFrame:
        f = QFrame()
        f.setObjectName(nome)
        l = QVBoxLayout(f)
        l.setContentsMargins(s.S4, s.S3, s.S4, s.S3)
        l.setSpacing(s.S1)
        for t in testi:
            l.addWidget(etichetta(t, ""))
        return f

    def aggiorna_stile(widget: QWidget, nome: str, valore: str) -> None:
        widget.setProperty(nome, valore)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    class FinestraInstallazione(QWidget):
        def __init__(self):
            super().__init__()
            self.setObjectName("Root")
            self.setWindowTitle(f"Installazione di VESTA {__version__}")
            self.setFixedSize(880, 600)
            self.archivio = archivio
            self.dimensione_mb = dimensione_archivio_mb(archivio)
            esistente = inst.cartella_registrata()
            self.installazione_esistente = (esistente if esistente and inst.installazione_valida(esistente)
                                            else None)
            self.installata: Optional[Path] = None
            self._thread: Optional[ThreadInstallazione] = None
            self.scelte_precedenti = (inst.leggi_installazione(self.installazione_esistente)
                                      if self.installazione_esistente else {})
            stato = aa.stato_corrente()
            self.accesso_gia_attivo = stato.utente_configurato if stato and stato.funziona else ""

            radice = QHBoxLayout(self)
            radice.setContentsMargins(0, 0, 0, 0)
            radice.setSpacing(0)
            radice.addWidget(self._barra_laterale())

            destra = QVBoxLayout()
            destra.setContentsMargins(0, 0, 0, 0)
            destra.setSpacing(0)
            self.pila = QStackedWidget()
            for costruttore in (self._benvenuto, self._destinazione, self._opzioni,
                                self._installazione, self._completata):
                self.pila.addWidget(costruttore())
            destra.addWidget(self.pila, 1)
            destra.addWidget(self._barra_pulsanti())
            radice.addLayout(destra, 1)
            self._vai(P_BENVENUTO)

        def _barra_laterale(self) -> QFrame:
            barra = QFrame()
            barra.setObjectName("BarraLaterale")
            barra.setFixedWidth(212)
            l = QVBoxLayout(barra)
            l.setContentsMargins(s.S5, s.S7, s.S4, s.S5)
            l.setSpacing(0)
            l.addWidget(etichetta("VESTA", "Logo"))
            l.addWidget(etichetta("VAB sez. C.M.", "LogoSottotitolo"))
            l.addSpacing(s.S7)
            self.passi = []
            for nome in PASSI:
                passo = etichetta(nome, "Passo", a_capo=False)
                self.passi.append(passo)
                l.addWidget(passo)
                l.addSpacing(s.S1)
            l.addStretch(1)
            l.addWidget(etichetta(f"Versione {__version__}", "PieDiPagina"))
            return barra

        def _pagina(self, titolo: str, sottotitolo: str):
            pagina = QWidget()
            l = QVBoxLayout(pagina)
            l.setContentsMargins(s.S8, s.S7, s.S8, s.S5)
            l.setSpacing(s.S3)
            t = etichetta(titolo, "TitoloPagina")
            d = etichetta(sottotitolo, "SottotitoloPagina")
            l.addWidget(t)
            l.addWidget(d)
            l.addSpacing(s.S3)
            return pagina, l, t, d

        def _benvenuto(self) -> QWidget:
            pagina, l, _, _ = self._pagina(
                f"Installazione di VESTA {__version__}",
                "Rilevamento precoce di incendi boschivi da telecamere fisse: analizza "
                "un fotogramma al minuto e invia un'allerta Telegram quando rileva fumo.")
            scheda = QFrame()
            scheda.setObjectName("Card")
            v = QVBoxLayout(scheda)
            v.setContentsMargins(s.S5, s.S4, s.S5, s.S4)
            v.setSpacing(s.S3)
            spazio = f" Spazio richiesto: {self.dimensione_mb:.0f} MB." if self.dimensione_mb else ""
            for titolo, testo in (
                ("Requisiti",
                 "Python, Qt, OpenCV, ONNX Runtime e il modello di rilevamento sono inclusi "
                 f"nel programma: non occorre installare altro.{spazio}"),
                ("Dati",
                 f"Impostazioni, storico e immagini si trovano in {cartella_dati()}. "
                 "Aggiornamento e disinstallazione non li modificano."),
                ("Permessi",
                 "Non servono privilegi di amministratore: VESTA viene installata per "
                 "l'utente Windows corrente, lo stesso con cui verrà eseguito l'avvio "
                 "automatico."),
            ):
                blocco = QVBoxLayout()
                blocco.setSpacing(2)
                blocco.addWidget(etichetta(titolo, "VoceTitolo"))
                blocco.addWidget(etichetta(testo, "VoceTesto"))
                v.addLayout(blocco)
            l.addWidget(scheda)
            if self.installazione_esistente:
                versione = (inst.leggi_installazione(self.installazione_esistente).get("versione")
                            or "precedente")
                l.addWidget(riquadro("Avviso", [
                    f"Su questo PC è già installata VESTA {versione} in "
                    f"{self.installazione_esistente}. L'installazione la sostituisce; i "
                    "dati non vengono modificati."]))
            l.addStretch(1)
            l.addWidget(etichetta(
                "VESTA non sostituisce la sorveglianza: ogni allerta va verificata prima "
                "di attivare una squadra.", "SezioneNota"))
            return pagina

        def _destinazione(self) -> QWidget:
            pagina, l, _, _ = self._pagina(
                "Cartella di destinazione",
                "La cartella proposta non richiede privilegi di amministratore. Una cartella "
                "diversa deve essere vuota oppure contenere un'installazione di VESTA da "
                "aggiornare.")
            l.addWidget(etichetta("Cartella del programma", "EtichettaCampo"))
            riga = QHBoxLayout()
            riga.setSpacing(s.S2)
            self.campo_cartella = QLineEdit(str(self.installazione_esistente
                                                or inst.cartella_predefinita()))
            self.campo_cartella.textChanged.connect(self._controlla_cartella)
            pulsante_sfoglia = QPushButton("Sfoglia...")
            pulsante_sfoglia.clicked.connect(self._sfoglia)
            riga.addWidget(self.campo_cartella, 1)
            riga.addWidget(pulsante_sfoglia)
            l.addLayout(riga)
            self.nota_cartella = etichetta("", "NotaCampo")
            l.addWidget(self.nota_cartella)
            l.addStretch(1)
            return pagina

        def _opzioni(self) -> QWidget:
            pagina, l, _, _ = self._pagina(
                "Collegamenti e avvio automatico",
                "I collegamenti si possono rimuovere in qualsiasi momento. Avvio e accesso "
                "automatico si cambiano anche in seguito da VESTA, in Impostazioni, "
                "Avvio con Windows.")
            self.desktop = QCheckBox("Crea un collegamento sul desktop")
            self.desktop.setChecked(True)
            self.menu_start = QCheckBox("Crea un collegamento nel menu Start")
            self.menu_start.setChecked(True)
            l.addWidget(self.desktop)
            l.addWidget(self.menu_start)
            l.addSpacing(s.S4)
            divisore = QFrame()
            divisore.setObjectName("Divisore")
            l.addWidget(divisore)
            l.addSpacing(s.S4)
            self.avvio_automatico = QCheckBox("Avvia VESTA all'accesso a Windows")
            self.avvio_automatico.setChecked(
                bool(self.scelte_precedenti.get("avvio_automatico", True)))
            l.addWidget(self.avvio_automatico)
            descrizione = etichetta(
                "Consigliato sul PC della sede; su un PC personale togli la spunta. VESTA "
                "si avvia trenta secondi dopo l'accesso a Windows e, se si chiude per un "
                "errore, viene riavviata ogni minuto. Per essere efficace dopo "
                "un'interruzione di corrente, il PC deve eseguire l'accesso automatico "
                "senza richiedere la password.", "VoceTesto")
            descrizione.setContentsMargins(s.S6, 0, 0, 0)
            l.addWidget(descrizione)
            l.addSpacing(s.S3)
            self.accesso_automatico = QCheckBox("Accedi a Windows automaticamente dopo un riavvio")
            l.addWidget(self.accesso_automatico)
            if self.accesso_gia_attivo:
                # configurarlo di nuovo chiederebbe un'altra volta permessi e password
                self.accesso_automatico.setText(
                    f"Accesso automatico a Windows già attivo per {self.accesso_gia_attivo}")
                self.accesso_automatico.setChecked(True)
                self.accesso_automatico.setEnabled(False)
                testo_nota = "Non serve configurarlo di nuovo."
            else:
                self.accesso_automatico.setChecked(
                    bool(self.scelte_precedenti.get("accesso_automatico", True)))
                testo_nota = (
                    "Senza questa opzione, dopo un'interruzione di corrente Windows si ferma "
                    "alla password e la sorveglianza resta ferma. Alla fine dell'installazione "
                    "Windows chiede i permessi di amministratore e VESTA la password di questo "
                    "utente, che resta cifrata nel sistema.")
                self.avvio_automatico.toggled.connect(self.accesso_automatico.setEnabled)
                self.accesso_automatico.setEnabled(self.avvio_automatico.isChecked())
            nota_accesso = etichetta(testo_nota, "VoceTesto")
            nota_accesso.setContentsMargins(s.S6, 0, 0, 0)
            l.addWidget(nota_accesso)
            l.addStretch(1)
            return pagina

        def _installazione(self) -> QWidget:
            pagina, l, self.titolo_installazione, self.sottotitolo_installazione = self._pagina(
                "Riepilogo", "Verifica le opzioni e premi Installa.")
            self.riepilogo = QLabel()
            self.riepilogo.setObjectName("VoceTesto")
            self.riepilogo.setWordWrap(True)
            self.riepilogo.setTextFormat(Qt.RichText)
            l.addWidget(self.riepilogo)
            l.addSpacing(s.S4)
            self.barra_avanzamento = QProgressBar()
            self.barra_avanzamento.setRange(0, 1000)
            self.barra_avanzamento.setTextVisible(False)
            self.barra_avanzamento.hide()
            l.addWidget(self.barra_avanzamento)
            self.file_in_estrazione = etichetta("", "FileInEstrazione", a_capo=False)
            l.addWidget(self.file_in_estrazione)
            l.addStretch(1)
            return pagina

        def _completata(self) -> QWidget:
            (pagina, self.layout_completata, self.titolo_completata,
             self.sottotitolo_completata) = self._pagina("", "")
            self.corpo_completata = QVBoxLayout()
            self.corpo_completata.setSpacing(s.S3)
            self.layout_completata.addLayout(self.corpo_completata)
            self.layout_completata.addStretch(1)
            self.avvia = QCheckBox("Avvia VESTA")
            self.avvia.setChecked(True)
            self.layout_completata.addWidget(self.avvia)
            return pagina

        def _barra_pulsanti(self) -> QFrame:
            barra = QFrame()
            barra.setObjectName("BarraPulsanti")
            l = QHBoxLayout(barra)
            l.setContentsMargins(s.S8, s.S4, s.S8, s.S4)
            l.setSpacing(s.S2)
            self.annulla = QPushButton("Annulla")
            self.annulla.clicked.connect(self.close)
            self.indietro = QPushButton("Indietro")
            self.indietro.clicked.connect(self._pagina_precedente)
            self.avanti = QPushButton("Avanti")
            self.avanti.setObjectName("Primario")
            self.avanti.setDefault(True)
            self.avanti.clicked.connect(self._pagina_successiva)
            l.addWidget(self.annulla)
            l.addStretch(1)
            l.addWidget(self.indietro)
            l.addWidget(self.avanti)
            return barra

        def _vai(self, indice: int) -> None:
            self.pila.setCurrentIndex(indice)
            for i, passo in enumerate(self.passi):
                aggiorna_stile(passo, "stato", "completato" if i < indice else
                               "attivo" if i == indice else "successivo")
            self.annulla.setVisible(indice != P_COMPLETATA)
            self.indietro.setVisible(P_BENVENUTO < indice < P_COMPLETATA
                                     or (indice == P_COMPLETATA and self.installata is None))
            self.avanti.setText({P_INSTALLAZIONE: "Installa",
                                 P_COMPLETATA: "Fine" if self.installata else "Chiudi"}
                                .get(indice, "Avanti"))
            self.avanti.setEnabled(True)
            if indice == P_DESTINAZIONE:
                self._controlla_cartella()
            if indice == P_INSTALLAZIONE:
                self._prepara_riepilogo()

        def _pagina_precedente(self) -> None:
            indice = self.pila.currentIndex()
            self._vai(P_DESTINAZIONE if indice == P_COMPLETATA else max(P_BENVENUTO, indice - 1))

        def _pagina_successiva(self) -> None:
            indice = self.pila.currentIndex()
            if indice == P_INSTALLAZIONE:
                self._avvia_installazione()
            elif indice == P_COMPLETATA:
                self._concludi()
            else:
                self._vai(indice + 1)

        def _cartella_selezionata(self) -> Path:
            return Path(self.campo_cartella.text().strip().strip('"'))

        def _sfoglia(self) -> None:
            iniziale = self._cartella_selezionata()
            while not iniziale.exists() and iniziale.parent != iniziale:
                iniziale = iniziale.parent
            scelta = QFileDialog.getExistingDirectory(self, "Cartella di destinazione", str(iniziale))
            if not scelta:
                return
            percorso = Path(scelta)
            if percorso.name.lower() != "vesta" and not inst.installazione_valida(percorso):
                percorso = percorso / "VESTA"
            self.campo_cartella.setText(str(percorso))

        def _controlla_cartella(self) -> None:
            cartella = self._cartella_selezionata()
            motivo = inst.motivo_rifiuto_cartella(cartella)
            libero = inst.spazio_libero_mb(cartella)
            if (not motivo and self.dimensione_mb and libero is not None
                    and libero < self.dimensione_mb * 1.1):
                motivo = (f"spazio insufficiente: {libero:.0f} MB liberi, ne servono "
                          f"almeno {self.dimensione_mb * 1.1:.0f}")
            if motivo:
                self.nota_cartella.setText(motivo[0].upper() + motivo[1:] + ".")
                aggiorna_stile(self.nota_cartella, "esito", "errore")
            else:
                if inst.installazione_valida(cartella):
                    versione = inst.leggi_installazione(cartella).get("versione") or "precedente"
                    testo = f"Contiene VESTA {versione}: verrà aggiornata, i dati non vengono modificati."
                else:
                    testo = "Cartella valida."
                if libero is not None:
                    testo += f" Spazio libero: {libero / 1000:.1f} GB.".replace(".", ",", 1)
                self.nota_cartella.setText(testo)
                aggiorna_stile(self.nota_cartella, "esito", "ok")
            if self.pila.currentIndex() == P_DESTINAZIONE:
                self.avanti.setEnabled(motivo is None)

        def _prepara_riepilogo(self) -> None:
            voci = [f"<b>Cartella</b>&nbsp;&nbsp;{self._cartella_selezionata()}"]
            collegamenti = [n for c, n in ((self.desktop, "sul desktop"),
                                           (self.menu_start, "nel menu Start"))
                            if c.isChecked()]
            voci.append("<b>Collegamenti</b>&nbsp;&nbsp;"
                        + (" e ".join(collegamenti) if collegamenti else "nessuno"))
            voci.append("<b>Avvio automatico</b>&nbsp;&nbsp;"
                        + ("attivo, a ogni accesso a Windows" if self.avvio_automatico.isChecked()
                           else "non attivo, VESTA va avviata manualmente"))
            if self.accesso_gia_attivo:
                voci.append("<b>Accesso automatico</b>&nbsp;&nbsp;"
                            f"già attivo per {self.accesso_gia_attivo}")
            elif self.avvio_automatico.isChecked():
                voci.append("<b>Accesso automatico</b>&nbsp;&nbsp;"
                            + ("Windows entra da solo dopo un riavvio (servono i permessi di "
                               "amministratore e la password)" if self.accesso_automatico.isChecked()
                               else "non attivo: dopo un riavvio serve qualcuno che acceda"))
            voci.append(f"<b>Dati</b>&nbsp;&nbsp;{cartella_dati()}, non modificati")
            self.riepilogo.setText("<br><br>".join(voci))
            self.titolo_installazione.setText("Riepilogo")
            self.sottotitolo_installazione.setText("Verifica le opzioni e premi Installa.")
            self.barra_avanzamento.hide()
            self.file_in_estrazione.setText("")

        def _avvia_installazione(self) -> None:
            cartella = self._cartella_selezionata()
            if inst.motivo_rifiuto_cartella(cartella):
                self._vai(P_DESTINAZIONE)
                return
            for pulsante in (self.avanti, self.indietro, self.annulla):
                pulsante.setEnabled(False)
            self.titolo_installazione.setText("Installazione in corso")
            self.sottotitolo_installazione.setText("Non spegnere il PC e non chiudere questa finestra.")
            self.barra_avanzamento.setValue(0)
            self.barra_avanzamento.show()
            desktop, menu = self.desktop.isChecked(), self.menu_start.isChecked()
            avvio = self.avvio_automatico.isChecked()
            accesso = avvio and self.accesso_automatico.isChecked() and not self.accesso_gia_attivo

            def operazione(avanzamento: inst.Avanzamento) -> dict:
                return esegui_installazione(self.archivio, cartella, desktop, menu, avvio,
                                            registra=True, avanzamento=avanzamento,
                                            accesso_automatico=accesso)

            self._thread = ThreadInstallazione(operazione)
            self._thread.progresso.connect(self._aggiorna_progresso)
            self._thread.completata.connect(self._installazione_completata)
            self._thread.fallita.connect(self._installazione_fallita)
            self._thread.start()

        def _aggiorna_progresso(self, millesimi: int, nome: str) -> None:
            self.barra_avanzamento.setValue(millesimi)
            if millesimi >= 1000:
                self.file_in_estrazione.setText("Configurazione in corso...")
            else:
                metrica = self.file_in_estrazione.fontMetrics()
                self.file_in_estrazione.setText(metrica.elidedText(
                    nome, Qt.ElideMiddle, max(200, self.file_in_estrazione.width())))

        def _svuota_completata(self) -> None:
            while self.corpo_completata.count():
                elemento = self.corpo_completata.takeAt(0)
                precedente = elemento.widget()
                if precedente is not None:
                    # deleteLater da solo lascia il widget precedente visibile fino
                    # al ciclo di eventi successivo, sopra quello nuovo
                    precedente.hide()
                    precedente.deleteLater()

        def _installazione_completata(self, esito: dict) -> None:
            self.installata = Path(esito["cartella"])
            self._svuota_completata()
            self.titolo_completata.setText("Installazione completata")
            self.sottotitolo_completata.setText(f"VESTA è installata in {self.installata}.")
            righe = []
            n = len(esito.get("collegamenti") or [])
            righe.append("1 collegamento creato" if n == 1 else
                         f"{n} collegamenti creati" if n else "Nessun collegamento creato")
            righe[-1] += ("; VESTA è registrata in App installate di Windows."
                          if esito.get("registrata") else ".")
            if esito.get("avvio_automatico"):
                righe.append("Avvio automatico attivo: VESTA si avvia trenta secondi dopo "
                             "ogni accesso a Windows.")
            if esito.get("avvio_automatico") and esito.get("accesso_automatico"):
                righe.append("Accesso automatico attivo: dopo un'interruzione di corrente "
                             "Windows entra da solo e VESTA riparte.")
            for riga in righe:
                self.corpo_completata.addWidget(etichetta(riga, "VoceTesto"))
            if esito.get("avvisi"):
                self.corpo_completata.addWidget(riquadro("Avviso", esito["avvisi"]))
            self.corpo_completata.addSpacing(s.S3)
            self.corpo_completata.addWidget(etichetta("Primo avvio", "VoceTitolo"))
            self.corpo_completata.addWidget(etichetta(
                "Al primo avvio si apre la configurazione guidata: telecamera, direzione "
                "e gruppo Telegram, con una prova per ciascuno.", "VoceTesto"))
            self.avvia.show()
            self._thread = None
            self._vai(P_COMPLETATA)

        def _installazione_fallita(self, messaggio: str) -> None:
            self.installata = None
            self._svuota_completata()
            self.titolo_completata.setText("Installazione non riuscita")
            self.sottotitolo_completata.setText(
                "L'eventuale installazione precedente non è stata modificata.")
            self.corpo_completata.addWidget(riquadro("AvvisoGrave", [messaggio]))
            self.avvia.hide()
            self._thread = None
            for pulsante in (self.avanti, self.indietro, self.annulla):
                pulsante.setEnabled(True)
            self._vai(P_COMPLETATA)

        def _concludi(self) -> None:
            if self.installata and self.avvia.isChecked():
                try:
                    inst.avvia_vesta(self.installata)
                except OSError:
                    pass
            self.close()

        def closeEvent(self, evento) -> None:
            # durante l'estrazione la nuova cartella è incompleta e quella
            # precedente non è ancora stata spostata: chiudere ora lascerebbe
            # una cartella .aggiornamento orfana
            if self._thread is not None and self._thread.isRunning():
                evento.ignore()
                return
            evento.accept()

    return FinestraInstallazione()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="VESTA-setup",
                                description="Installa VESTA su questo PC")
    p.add_argument("--silenzioso", action="store_true",
                   help="installazione senza interfaccia grafica")
    p.add_argument("--destinazione", help="cartella di installazione")
    p.add_argument("--archivio",
                   help="archivio del programma da installare al posto di quello incluso")
    p.add_argument("--senza-integrazione", action="store_true",
                   help="nessun collegamento, nessuna voce in App installate, nessun avvio automatico")
    p.add_argument("--avvio-automatico", action="store_true",
                   help="attiva l'avvio automatico all'accesso a Windows")
    p.add_argument("--verifica", action="store_true",
                   help="esegue 'diagnostica' sulla VESTA installata e ne riporta l'esito")
    p.add_argument("--rapporto", help="file JSON in cui scrivere l'esito dell'installazione")
    args, _ = p.parse_known_args(argv)

    archivio = Path(args.archivio) if args.archivio else archivio_incluso()
    if args.silenzioso:
        _chiudi_splash()
        return _installa_senza_interfaccia(args, archivio)

    applicazione = _prepara_applicazione("VAB-CM.VESTA.Installatore")
    from PySide6.QtWidgets import QMessageBox
    if not archivio.is_file():
        _chiudi_splash()
        QMessageBox.critical(None, "VESTA",
                             f"Installatore incompleto: archivio del programma non trovato ({archivio}).")
        return 1
    finestra = crea_finestra(archivio)
    finestra.show()
    _chiudi_splash()
    return applicazione.exec()


def esegui_disinstallazione(argv=None) -> int:
    p = argparse.ArgumentParser(prog="VESTA.exe disinstalla",
                                description="Rimuove VESTA da questo PC, conservando i dati")
    p.add_argument("--silenzioso", action="store_true",
                   help="disinstallazione senza interfaccia grafica")
    args = p.parse_args(argv)
    cartella = cartella_eseguibile()

    if args.silenzioso:
        try:
            avvisi = inst.disinstalla_programma(cartella)
            # senza interfaccia non si può chiedere il permesso di amministratore
            if domanda_accesso_automatico(aa.stato_corrente()):
                avvisi.append(ACCESSO_ANCORA_ATTIVO)
            for avviso in avvisi:
                print(f"  [!] {avviso}")
            return 0
        except inst.ErroreInstallazione as errore:
            print(f"\n  {errore}\n")
            return 1

    _prepara_applicazione("VAB-CM.VESTA")
    from PySide6.QtWidgets import QMessageBox
    if not (compilato() and inst.installazione_valida(cartella)):
        QMessageBox.information(
            None, "VESTA",
            "Questa copia di VESTA non è stata installata con l'installatore: per "
            "rimuoverla è sufficiente eliminarne la cartella.")
        return 2
    # prima della richiesta dei permessi: con VESTA aperta la disinstallazione si
    # fermerebbe dopo aver già disattivato l'accesso automatico
    if inst.processi_nella_cartella(cartella):
        QMessageBox.warning(None, "VESTA", "VESTA è in esecuzione: chiudila e riprova.")
        return 1
    versione = inst.leggi_installazione(cartella).get("versione") or __version__
    finestra, casella = finestra_disinstallazione(versione, cartella,
                                                  domanda_accesso_automatico(aa.stato_corrente()))
    if finestra.exec() != QMessageBox.Yes:
        return 1
    avvisi_accesso = []
    if casella is not None and casella.isChecked():
        errore = disattiva_accesso_automatico()
        if errore:
            from .widget.domanda import chiedi
            if not chiedi(None, "Disinstalla VESTA",
                          f"L'accesso automatico a Windows non è stato disattivato: {errore}.\n\n"
                          "Dopo la disinstallazione si potrà togliere solo a mano, con "
                          "netplwiz. Disinstallare comunque VESTA?", "Disinstalla comunque"):
                return 1
            avvisi_accesso.append(ACCESSO_ANCORA_ATTIVO)
    try:
        avvisi = inst.disinstalla_programma(cartella) + avvisi_accesso
    except inst.ErroreInstallazione as errore:
        QMessageBox.warning(None, "VESTA", str(errore))
        return 1
    testo = "VESTA è stata disinstallata. La cartella del programma verrà rimossa entro pochi secondi."
    if avvisi:
        testo += "\n\nOperazioni da completare manualmente:\n- " + "\n- ".join(avvisi)
    QMessageBox.information(None, "VESTA", testo)
    return 0
