#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- avvia.py
Avvia la sorveglianza. Ci si arriva da 'vesta.py avvia' o da VESTA.bat.

    python avvia.py                          usa la configurazione salvata
    python avvia.py --sorgente sintetica     dimostrazione senza telecamera
    python avvia.py --sorgente rtsp://...    telecamera IP
    python avvia.py --lan                    visibile dagli altri PC e dal telefono
    python avvia.py --diagnostica            dice cosa c'e' e cosa manca, ed esce
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from vesta import config as cfgmod
from vesta.config import Config, FILE_CONFIG


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Project VESTA - rilevamento precoce di incendi boschivi",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--sorgente", help="rtsp://…, indice USB (0), cartella, file video, 'sintetica'")
    p.add_argument("--porta", type=int)
    p.add_argument("--lan", action="store_true", help="raggiungibile dagli altri PC della rete")
    p.add_argument("--postazione", help="nome della postazione mostrato nelle allerte")
    p.add_argument("--niente-browser", action="store_true", help="non aprire il browser da solo")
    p.add_argument("--diagnostica", action="store_true", help="stampa lo stato dell'ambiente ed esce")
    return p


def main(argv=None) -> int:
    cfgmod.forza_utf8()
    args = parser().parse_args(argv)

    if args.diagnostica:
        d = cfgmod.diagnostica()
        print(json.dumps(d, indent=2, ensure_ascii=False))
        mancanti = [k for k, v in d["moduli"].items() if v is None]
        if mancanti:
            print(f"\n  mancano: {', '.join(mancanti)}")
            print("  -> apri VESTA.bat e scegli 'Installa o aggiorna VESTA'")
        return 0

    config = Config.carica()
    if args.sorgente:    config.sorgente = args.sorgente
    if args.porta:       config.porta = args.porta
    if args.postazione:  config.postazione = args.postazione
    if args.lan:         config.ascolta_lan = True
    if args.niente_browser: config.apri_browser = False

    cfgmod.prepara_cartelle()
    if not FILE_CONFIG.exists():
        config.salva()

    from vesta.server import crea_applicazione
    crea_applicazione(config).esegui()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nchiuso.")
        sys.exit(0)
