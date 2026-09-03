#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

registro = logging.getLogger("vesta.nativa.lavoro")


class _SegnaliComando(QObject):
    finito = Signal(object)
    fallito = Signal(str)


class ComandoWorker(QRunnable):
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
        except Exception as errore:
            registro.error("comando fallito: %s", traceback.format_exc())
            self.segnali.fallito.emit(str(errore))
        else:
            self.segnali.finito.emit(risultato)
