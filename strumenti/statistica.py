# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import math
from typing import Optional, Tuple

Z_95 = 1.959963984540054


def intervallo_wilson(successi: int, prove: int, z: float = Z_95) -> Optional[Tuple[float, float]]:
    # con 30 sequenze l'intervallo normale esce da [0, 1] e diventa simmetrico
    # dove non lo è: Wilson resta corretto anche vicino a 0 e a n
    if prove <= 0:
        return None
    p = successi / prove
    denominatore = 1 + z * z / prove
    centro = (p + z * z / (2 * prove)) / denominatore
    semiampiezza = (z / denominatore) * math.sqrt(p * (1 - p) / prove + z * z / (4 * prove * prove))
    return max(0.0, centro - semiampiezza), min(1.0, centro + semiampiezza)


def _cumulata_poisson(k: int, lam: float) -> float:
    termine = math.exp(-lam)
    totale = termine
    for i in range(1, k + 1):
        termine *= lam / i
        totale += termine
    return totale


def limite_superiore_poisson(eventi: int, esposizione: float, livello: float = 0.95) -> Optional[float]:
    # zero falsi allarmi in poche ore non vuol dire zero al giorno: il limite
    # superiore esatto dice quanti ne sono compatibili con quello che si è visto
    if esposizione <= 0:
        return None
    alfa = 1 - livello
    basso, alto = 0.0, max(10.0, 10.0 * (eventi + 1))
    for _ in range(200):
        medio = (basso + alto) / 2
        if _cumulata_poisson(eventi, medio) > alfa:
            basso = medio
        else:
            alto = medio
    return alto / esposizione


def mcnemar_esatto(solo_prima: int, solo_dopo: int) -> float:
    # conta solo le sequenze discordanti: due varianti che rilevano gli stessi
    # incendi non si distinguono, qualunque sia il totale
    n = solo_prima + solo_dopo
    if n == 0:
        return 1.0
    k = min(solo_prima, solo_dopo)
    coda = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * coda)
