#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/app.py
Il bootstrap: mutex di istanza singola, QApplication, caricamento
tipografia, avvio del motore e della finestra principale.

Sostituisce ApplicazioneVesta.esegui() di server.py, con le stesse due
garanzie: il motore che non parte non deve impedire l'apertura della
finestra (serve comunque per riconfigurare), e il motore si ferma
sull'uscita qualunque sia la strada per cui si esce. La protezione dal
doppio avvio non e' piu' legata a una porta (_chi_occupa in server.py):
qui e' un mutex di sistema nominato, che Windows rilascia da solo se il
processo precedente e' morto senza chiuderlo bene.

Il motore parte da solo qui, non al clic di un pulsante: e' la stessa
scelta del web (esegui() chiamava motore.avvia() prima ancora di aprire il
browser), ed e' quella da cui dipende l'avvio automatico dopo un blackout
(strumenti/avvio_automatico.py fa ripartire il processo, non c'e' nessuno
davanti allo schermo per premere "Avvia vigilanza").
"""

from __future__ import annotations

import ctypes
import sys
from typing import Optional

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from . import stile
from .finestra import MainWindow
from .. import config as cfgmod
from ..config import Config, FILE_CONFIG
from ..motore import MotoreVesta, configura_log, log

NOME_MUTEX = "Global\\VESTA-Sorveglianza"
_ERROR_ALREADY_EXISTS = 183


def _gia_in_esecuzione() -> bool:
    """
    Vero solo se il mutex esiste gia', cioe' se un'altra copia e' viva.

    Fuori da Windows non c'e' `ctypes.windll` e la riga esploderebbe prima
    ancora della finestra: senza mutex si parte e basta, come fa _icona().

    Se invece `CreateMutexW` fallisce (per esempio accesso negato sul
    namespace globale quando la prima copia gira in un'altra sessione) non
    si sa dire se c'e' gia' qualcuno. Si parte lo stesso e si scrive nel
    registro: il guasto da cui questo programma si difende e' il silenzio,
    e rifiutarsi di partire per un dubbio sarebbe peggio di due motori.
    """
    if sys.platform != "win32":
        return False
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, NOME_MUTEX)
    errore = kernel32.GetLastError()
    if not handle:
        log.warning("mutex di istanza singola non creato (errore %s): "
                    "il doppio avvio non e' piu' protetto", errore)
        return False
    return errore == _ERROR_ALREADY_EXISTS


def _cifre_allineate(applicazione: QApplication) -> None:
    """
    Cifre di altezza uguale e di larghezza uguale ("lining" e "tabular"), per
    tutta l'applicazione. Senza, il ripiego serif e' Georgia, che ha le cifre
    di vecchio stile: in un cruscotto di vigilanza "0 / 3" e "2557" vengono
    fuori con i numeri che ballano sopra e sotto la riga di base, e le colonne
    della tabella eventi non si allineano da un ciclo all'altro.
    """
    font = applicazione.font()
    try:
        font.setFeature(QFont.Tag("lnum"), 1)
        font.setFeature(QFont.Tag("tnum"), 1)
    except AttributeError:    # PySide6 < 6.7: si resta con le cifre del font
        return
    applicazione.setFont(font)


def _eccezioni_nel_registro() -> None:
    """
    Un'eccezione non gestita dentro uno slot Qt non ferma l'applicazione: Qt la
    stampa su `sys.stderr` e il timer riparte al giro dopo. Ma VESTA in sede
    gira sotto pythonw.exe, che di `sys.stderr` non ne ha uno -- e' `None` --
    e li' il traccia-errori non va da nessuna parte.

    Il risultato e' il peggiore possibile: la finestra resta aperta mostrando
    numeri vecchi, l'errore si ripete ogni tre secondi, e il pannello Registro,
    che e' esattamente il posto dove si va a guardare quando qualcosa non
    torna, resta pulito. Da qui in avanti finisce nel registro come tutto il
    resto.
    """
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


def _icona(applicazione: QApplication) -> None:
    """Mette l'icona di VESTA sulla finestra e sulla barra delle applicazioni.

    Su Windows la seconda meta' non e' automatica: la barra raggruppa le
    finestre per "AppUserModelID", e un processo Python eredita quello
    dell'interprete. Senza la riga qui sotto VESTA appare in barra col logo di
    Python -- e, peggio, appiccicata a qualunque altro programma Python aperto.
    L'identificativo deve essere impostato prima che si apra la prima finestra.

    Se l'icona non c'e' non e' un motivo per non partire: si perde il logo,
    non la vigilanza.
    """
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
        log.warning("manca %s: la finestra parte senza logo", file_icona)


def esegui(config: Optional[Config] = None) -> int:
    # Il mutex si controlla PRIMA di tutto il resto -- stessa logica del
    # controllo di porta nel web (server.py::esegui): niente da guadagnare
    # caricando modello e telecamera per poi scoprire che c'e' gia' un'altra
    # copia in esecuzione.
    if _gia_in_esecuzione():
        applicazione = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.warning(None, "VESTA", "VESTA e' gia' in esecuzione.")
        return 3

    configura_log()
    cfgmod.prepara_cartelle()
    config = config or Config.carica()
    if not FILE_CONFIG.exists():
        config.salva()

    _eccezioni_nel_registro()

    applicazione = QApplication(sys.argv)
    applicazione.setApplicationName("VESTA")
    applicazione.setOrganizationName("VAB-CM")
    _icona(applicazione)

    # Fusion PRIMA del foglio di stile. Senza, su Windows gira lo stile
    # "windows11", che disegna i controlli a modo suo e ignora meta' del QSS:
    # si vedevano le frecce native degli spinbox in fondo a campi larghissimi.
    # Fusion e' anche l'unico stile identico su tutte le macchine, quindi e'
    # l'unico che permette di giudicare l'aspetto della finestra su una
    # macchina e ritrovarlo uguale su un'altra.
    applicazione.setStyle("Fusion")

    tipografia = stile.carica_tipografia()
    _cifre_allineate(applicazione)
    palette = stile.palette_preferita()
    applicazione.setStyleSheet(stile.foglio_qss(palette, tipografia))

    motore = MotoreVesta(config)
    try:
        motore.avvia()
    except SystemExit as errore:
        log.warning("il motore non e' partito: %s -- la finestra si apre comunque", errore)
    except Exception:
        log.exception("avvio motore fallito -- la finestra si apre comunque")

    applicazione.aboutToQuit.connect(motore.ferma)

    finestra = MainWindow(motore, tipografia)
    finestra.show()

    return applicazione.exec()
