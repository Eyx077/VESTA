#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/nodo.py
Il client leggerissimo per il PC della sede.

    python avvia.py --modo nodo
    python -m strumenti.nodo --sorgente rtsp://… --centrale http://192.168.1.50:8321

COSA FA E COSA NON FA
---------------------
Fa: apre la telecamera allo scoccare del minuto, prende UN fotogramma, lo
comprime in JPEG e lo spedisce alla centrale.
Non fa: nessuna inferenza, nessun modello, nessun torch, nessun onnxruntime.

Dipendenze: opencv-python e requests. Bastano ~40 MB e 150 MB di RAM.
Gira su qualunque cosa: il PC che avete in sede, un mini-PC da 60 euro,
un Raspberry Pi 3.

TRAFFICO
--------
Un fotogramma 1920x1080 in JPEG all'85% pesa ~200 kB. Uno al minuto fa
12 MB all'ora, 290 MB al giorno. Su una LAN e' niente; su una chiavetta 4G
conviene abbassare --qualita a 70 e ridimensionare a 1280 (~90 MB al giorno).

SE LA RETE CADE
---------------
I fotogrammi vengono accodati su disco e rispediti quando la centrale torna.
Non si perde niente, ma l'allerta arriva in ritardo: per questo la centrale
ha il watchdog, che si accorge del silenzio e avvisa.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2

from vesta.config import CARTELLA_DATI, Config
from vesta.sorgenti import FrameNonDisponibile, costruisci_sorgente

CARTELLA_CODA = CARTELLA_DATI / "coda-nodo"
MAX_IN_CODA = 240          # quattro ore di arretrato, poi si buttano i piu' vecchi


def _comprimi(frame, qualita: int, lato_max: int) -> bytes:
    if lato_max and frame.shape[1] > lato_max:
        k = lato_max / frame.shape[1]
        frame = cv2.resize(frame, (lato_max, int(frame.shape[0] * k)))
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(qualita)])
    if not ok:
        raise FrameNonDisponibile("compressione JPEG fallita")
    return buf.tobytes()


def _spedisci(dati: bytes, url: str, nodo: str, chiave: str, timeout: float = 25.0) -> bool:
    import requests
    risposta = requests.post(
        url.rstrip("/") + "/api/nodo/frame",
        files={"immagine": ("frame.jpg", dati, "image/jpeg")},
        data={"nodo": nodo, "chiave": chiave},
        timeout=timeout,
    )
    if risposta.status_code == 403:
        raise SystemExit("La centrale ha rifiutato la chiave del nodo. "
                         "Deve essere identica nelle due configurazioni.")
    return risposta.ok


def _accoda(dati: bytes, quando: datetime) -> None:
    CARTELLA_CODA.mkdir(parents=True, exist_ok=True)
    (CARTELLA_CODA / f"{quando:%Y%m%d_%H%M%S}.jpg").write_bytes(dati)
    arretrati = sorted(CARTELLA_CODA.glob("*.jpg"))
    for vecchio in arretrati[:-MAX_IN_CODA]:
        vecchio.unlink(missing_ok=True)


def _svuota_coda(url: str, nodo: str, chiave: str, massimo: int = 5) -> int:
    if not CARTELLA_CODA.exists():
        return 0
    inviati = 0
    for percorso in sorted(CARTELLA_CODA.glob("*.jpg"))[:massimo]:
        try:
            if _spedisci(percorso.read_bytes(), url, nodo, chiave):
                percorso.unlink(missing_ok=True)
                inviati += 1
            else:
                break
        except Exception:
            break
    return inviati


def esegui_nodo(config: Config, qualita: int = 85, lato_max: int = 1920) -> int:
    try:
        import requests  # noqa: F401
    except ImportError:
        raise SystemExit("Serve requests:  pip install requests")

    sorgente = costruisci_sorgente(config.sorgente, config.intervallo_sec)
    try:
        sorgente.apri()
    except Exception as exc:
        print(f"  [!] sorgente non pronta: {exc}")

    nodo = config.postazione or "nodo"
    print(f"""
  ┌──────────────────────────────────────────────────────────┐
  │  PROJECT VESTA — nodo di cattura                         │
  └──────────────────────────────────────────────────────────┘
   nodo         {nodo}
   sorgente     {sorgente.nome}
   centrale     {config.centrale_url}
   intervallo   {config.intervallo_sec}s

   Nessuna inferenza qui: cattura e spedisce, nient'altro.
   Ctrl+C per chiudere.
""")

    falliti = 0
    try:
        while True:
            adesso = datetime.now()
            try:
                frame = sorgente.leggi(adesso)
                dati = _comprimi(frame, qualita, lato_max)
            except FrameNonDisponibile as exc:
                print(f"  {adesso:%H:%M:%S}  telecamera muta: {exc}")
                time.sleep(max(5, config.intervallo_sec - (time.time() % config.intervallo_sec)))
                continue

            try:
                if _spedisci(dati, config.centrale_url, nodo, config.chiave_nodo):
                    recuperati = _svuota_coda(config.centrale_url, nodo, config.chiave_nodo)
                    extra = f"  (+{recuperati} arretrati)" if recuperati else ""
                    print(f"  {adesso:%H:%M:%S}  inviato {len(dati)/1024:.0f} kB{extra}")
                    falliti = 0
                else:
                    raise RuntimeError("la centrale ha risposto con un errore")
            except SystemExit:
                raise
            except Exception as exc:
                falliti += 1
                _accoda(dati, adesso)
                in_coda = len(list(CARTELLA_CODA.glob('*.jpg')))
                print(f"  {adesso:%H:%M:%S}  centrale irraggiungibile ({exc}). "
                      f"Accodato: {in_coda} in attesa.")

            attesa = max(2.0, config.intervallo_sec - (time.time() % config.intervallo_sec))
            time.sleep(attesa)
    except KeyboardInterrupt:
        print("\n  nodo chiuso.")
    finally:
        sorgente.chiudi()
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Nodo di cattura VESTA (nessuna inferenza)")
    p.add_argument("--sorgente", help="rtsp://…, indice USB, cartella, 'sintetica'")
    p.add_argument("--centrale", help="URL della centrale, es. http://192.168.1.50:8321")
    p.add_argument("--nome", help="nome del nodo mostrato dalla centrale")
    p.add_argument("--chiave", help="chiave condivisa con la centrale")
    p.add_argument("--intervallo", type=int, help="secondi fra una cattura e l'altra")
    p.add_argument("--qualita", type=int, default=85, help="qualita' JPEG (70 su rete lenta)")
    p.add_argument("--lato-max", type=int, default=1920, help="ridimensiona se piu' largo di cosi'")
    args = p.parse_args(argv)

    config = Config.carica()
    config.modo = "nodo"
    if args.sorgente:   config.sorgente = args.sorgente
    if args.centrale:   config.centrale_url = args.centrale
    if args.nome:       config.postazione = args.nome
    if args.chiave:     config.chiave_nodo = args.chiave
    if args.intervallo: config.intervallo_sec = args.intervallo
    return esegui_nodo(config, args.qualita, args.lato_max)


if __name__ == "__main__":
    sys.exit(main())
