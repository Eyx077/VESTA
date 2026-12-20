# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import os
import signal
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# VESTA_DATI si legge all'import di vesta.config: va impostata prima, altrimenti
# storico e immagini della raccolta finiscono nella cartella dati della postazione
DATI = Path(os.environ["DATI"]).resolve()
RADICE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RADICE))
from vesta.percorsi import cartella_dati, file_di_pesi, rilancia_in_ambiente  # noqa: E402
# prima di cambiare VESTA_DATI: il processo rilanciato deve trovare la cartella di sviluppo
_codice = rilancia_in_ambiente(RADICE, Path(__file__).resolve(), sys.argv[1:])
if _codice is not None:
    sys.exit(_codice)
DATI_SVILUPPO = cartella_dati()
os.environ["VESTA_DATI"] = str(DATI)

import cv2  # noqa: E402

from vesta import motore as modulo_motore  # noqa: E402
from vesta.config import Config, Telecamera, maschera_credenziali_nel_testo  # noqa: E402
from vesta.rilevatori import RilevatoreSimulato  # noqa: E402

TELECAMERA = os.environ.get("TELECAMERA", "29")
PRESET = os.environ.get("PRESET", "")
SORGENTE = os.environ.get("SORGENTE") or f"fireweb://{TELECAMERA}@{PRESET}"
ORE = float(os.environ.get("ORE", "6"))
MODO = os.environ.get("MODO", "disattivata")
BUIO = os.environ.get("BUIO", "1") == "1"
FOTOGRAMMI = DATI / "fotogrammi"


def _pesi() -> str:
    if os.environ.get("PESI"):
        return os.environ["PESI"]
    trovati = sorted(p for p in (DATI_SVILUPPO / "pesi").glob("**/*") if file_di_pesi(p))
    return str(trovati[0]) if trovati else ""


# ogni fotogramma letto si salva con l'orario nel nome: riproduci() lo legge da
# lì, e senza l'orario un buco nella raccolta unirebbe minuti lontani
_costruisci = modulo_motore.costruisci_sorgente


def _con_archivio(quale, intervallo):
    sorgente = _costruisci(quale, intervallo)
    leggi = sorgente.leggi

    def leggi_e_salva(quando=None):
        frame = leggi(quando)
        FOTOGRAMMI.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(FOTOGRAMMI / f"{datetime.now():%Y%m%d_%H%M%S}.jpg"), frame,
                    [cv2.IMWRITE_JPEG_QUALITY, 95])
        return frame

    sorgente.leggi = leggi_e_salva
    return sorgente


modulo_motore.costruisci_sorgente = _con_archivio


def main() -> int:
    config = Config(
        telecamere=[Telecamera(nome="FireWeb", sorgente=SORGENTE,
                               modo_verifica=MODO, intervallo_secondi=60,
                               allerte_sospese_al_buio=BUIO)],
        persistenza_k=3, persistenza_n=10, invio_attivo=False,
        rapporto_giornaliero=False, giorni_conservazione=180,
        pesi_personalizzati=_pesi())
    errori = config.errori()
    if errori:
        print("configurazione non valida:", errori, flush=True)
        return 1

    fine = datetime.now() + timedelta(hours=ORE)
    fermato = []
    signal.signal(signal.SIGTERM, lambda *_: fermato.append(True))

    supervisore = modulo_motore.Supervisore(config)
    supervisore.avvia()
    # un rilevatore simulato raccoglierebbe ore di fotogrammi con esiti inventati
    if isinstance(getattr(supervisore.rilevatore, "rilevatore", supervisore.rilevatore),
                  RilevatoreSimulato):
        print("pesi non trovati: impostare PESI con il percorso del file .onnx", flush=True)
        supervisore.ferma()
        return 1
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} avviata: "
          f"{maschera_credenziali_nel_testo(SORGENTE)}, modo {MODO}, buio {BUIO}, fino a {fine:%H:%M}", flush=True)
    try:
        while datetime.now() < fine and not fermato:
            time.sleep(60)
            stato = next(iter(supervisore.motori.values())).istantanea()
            evento = stato.get("ultimo_evento") or {}
            print(f"{datetime.now():%H:%M:%S} cicli {stato.get('cicli')} "
                  f"stato {evento.get('stato')} conteggio {evento.get('conteggio')} "
                  f"errore {maschera_credenziali_nel_testo(str(stato.get('ultimo_errore') or ''))}",
                  flush=True)
    finally:
        supervisore.ferma(attesa=30.0)
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {'fermato' if fermato else 'finita'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
