# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import logging
import traceback
from typing import Any, Callable, Set

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal, Slot

registro = logging.getLogger("vesta.nativa.esecutore")

# QThreadPool possiede il QRunnable e lo distrugge appena run() ritorna. Se il
# chiamante non lo tiene, muore anche self.segnali e il segnale in coda verso il
# thread grafico sparisce: chi attende finito/fallito resta disabilitato per sempre.
_in_esecuzione: Set["EsecutoreComando"] = set()


class _SegnaliComando(QObject):
    finito = Signal(object)
    fallito = Signal(str)


class EsecutoreComando(QRunnable):
    def __init__(self, funzione: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self._funzione = funzione
        self._args = args
        self._kwargs = kwargs
        self.segnali = _SegnaliComando()
        _in_esecuzione.add(self)
        self.segnali.finito.connect(self._rilascia)
        self.segnali.fallito.connect(self._rilascia)

    def _rilascia(self, *_: Any) -> None:
        # non adesso: siamo dentro l'emissione, e togliere l'ultimo riferimento
        # distruggerebbe self.segnali mentre Qt sta ancora chiamando gli slot
        QTimer.singleShot(0, lambda: _in_esecuzione.discard(self))

    @Slot()
    def run(self) -> None:
        try:
            risultato = self._funzione(*self._args, **self._kwargs)
        except Exception as errore:
            registro.error("comando non riuscito: %s", traceback.format_exc())
            self.segnali.fallito.emit(str(errore))
        else:
            self.segnali.finito.emit(risultato)


def esegui(funzione: Callable[[], Any], al_termine: Callable[[Any], None],
           al_fallimento: Callable[[str], None]) -> EsecutoreComando:
    esecutore = EsecutoreComando(funzione)
    esecutore.segnali.finito.connect(al_termine)
    esecutore.segnali.fallito.connect(al_fallimento)
    QThreadPool.globalInstance().start(esecutore)
    return esecutore
