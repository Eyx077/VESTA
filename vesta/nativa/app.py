# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import ctypes
import sys
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import stile
from .finestra import FinestraPrincipale
from .. import config as cfgmod
from .. import percorsi
from ..config import Config, FILE_CONFIG, da_configurare
from ..motore import Supervisore, configura_log, log

NOME_MUTEX = percorsi.nome_mutex()
_ERROR_ALREADY_EXISTS = 183


def _gia_in_esecuzione() -> bool:
    if sys.platform != "win32":
        return False
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, NOME_MUTEX)
    errore = kernel32.GetLastError()
    if not handle:
        log.warning("mutex di istanza singola non creato (errore %s): "
                    "l'avvio di una seconda istanza non è impedito", errore)
        return False
    return errore == _ERROR_ALREADY_EXISTS


def _cifre_tabellari(applicazione: QApplication) -> None:
    font = applicazione.font()
    try:
        font.setFeature(QFont.Tag("lnum"), 1)
        font.setFeature(QFont.Tag("tnum"), 1)
    except AttributeError:
        return
    applicazione.setFont(font)


def _registra_eccezioni_non_gestite() -> None:
    precedente = sys.excepthook

    def su_registro(tipo, valore, traccia):
        log.error("eccezione non gestita nell'interfaccia",
                  exc_info=(tipo, valore, traccia))
        if precedente is not None:
            try:
                precedente(tipo, valore, traccia)
            except Exception:
                pass

    sys.excepthook = su_registro


def _imposta_icona(applicazione: QApplication) -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "VAB-CM.VESTA")
        except Exception:
            log.debug("identificativo per la barra delle applicazioni non impostato",
                      exc_info=True)

    file_icona = stile.CARTELLA_RISORSE / "icona.ico"
    if file_icona.exists():
        applicazione.setWindowIcon(QIcon(str(file_icona)))
    else:
        log.warning("file %s mancante: la finestra si apre senza icona", file_icona)


def esegui(config: Optional[Config] = None) -> int:
    if _gia_in_esecuzione():
        applicazione = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.warning(None, "VESTA", "VESTA è già in esecuzione.")
        return 3

    # prima di crea_cartelle e salva: dopo, la cartella nuova ha già un config.json
    precedenti = percorsi.dati_precedenti()
    configura_log()
    cfgmod.crea_cartelle()
    config = config or Config.carica()
    if not FILE_CONFIG.exists():
        config.salva()

    _registra_eccezioni_non_gestite()

    applicazione = QApplication(sys.argv)
    applicazione.setApplicationName("VESTA")
    applicazione.setOrganizationName("VAB-CM")
    _imposta_icona(applicazione)

    # Fusion prima del QSS: altrimenti su Windows metà del foglio di stile è ignorata
    applicazione.setStyle("Fusion")

    tipografia = stile.carica_tipografia()
    _cifre_tabellari(applicazione)
    palette = stile.palette_preferita()
    applicazione.setStyleSheet(stile.foglio_qss(palette, tipografia))

    motore = Supervisore(config)
    # senza configurazione la sorveglianza partirebbe sulla webcam del PC, o
    # andrebbe in GUASTO dove non c'è: parte alla fine della configurazione guidata
    primo_avvio = da_configurare(config)
    try:
        if not primo_avvio:
            motore.avvia()
    except SystemExit as errore:
        log.warning("motore non avviato: %s. La finestra si apre comunque", errore)
    except Exception:
        log.exception("avvio del motore non riuscito. La finestra si apre comunque")

    applicazione.aboutToQuit.connect(motore.ferma)

    finestra = FinestraPrincipale(motore, tipografia)
    finestra.show()
    if precedenti:
        testo = (f"VESTA avviata dal codice sorgente usa una cartella nuova, "
                 f"{cfgmod.CARTELLA_DATI}. Impostazioni, telecamere e storico di prima "
                 f"sono in {precedenti}, la cartella della VESTA installata: per una "
                 f"postazione installare VESTA con il programma di installazione.")
        log.warning(testo)
        QTimer.singleShot(0, lambda: QMessageBox.information(finestra, "VESTA", testo))
    if primo_avvio:
        QTimer.singleShot(0, finestra.apri_configurazione_guidata)

    return applicazione.exec()
