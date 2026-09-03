#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/lavoro.py
Comandi del motore che possono bloccare, eseguiti fuori dal thread Qt.

Il web otteneva questo gratis: una richiesta HTTP non blocca mai la pagina.
Qui una chiamata a `motore.avvia()` (apre la sorgente video),
`motore.ferma()` (si unisce al thread) o un cambio di configurazione che
ricarica il modello ONNX puo' durare da qualche decimo di secondo a qualche
secondo -- abbastanza da congelare visibilmente la finestra se girasse sul
thread principale. `ComandoWorker` la sposta su `QThreadPool`.
"""

from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

registro = logging.getLogger("vesta.nativa.lavoro")


class _SegnaliComando(QObject):
    finito = Signal(object)       # risultato del comando, qualunque esso sia
    fallito = Signal(str)          # messaggio d'errore, gia' in italiano dove possibile


class ComandoWorker(QRunnable):
    """
    Esegue `funzione(*args, **kwargs)` su un thread del pool.
    Chi lo istanzia si collega a `segnali.finito`/`segnali.fallito` PRIMA di
    passarlo a `QThreadPool.globalInstance().start(worker)`.
    """

    def __init__(self, funzione: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._funzione = funzione
        self._args = args
        self._kwargs = kwargs
        self.segnali = _SegnaliComando()

    @Slot()
    def run(self) -> None:
        try:
            risultato = self._funzione(*self._args, **self._kwargs)
        except Exception as errore:  # il motore non deve mai portarsi giu' la UI
            registro.error("comando fallito: %s", traceback.format_exc())
            self.segnali.fallito.emit(str(errore))
        else:
            self.segnali.finito.emit(risultato)
