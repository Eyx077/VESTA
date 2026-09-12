#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Avvia la sorveglianza. Ci si arriva da 'vesta.py avvia' o da VESTA.bat.

    python vesta.py avvia                          usa la configurazione salvata
    python vesta.py avvia --sorgente sintetica     dimostrazione senza telecamera
    python vesta.py avvia --sorgente rtsp://...    telecamera IP
    python vesta.py avvia --diagnostica            dice cosa c'e' e cosa manca, ed esce
"""

from __future__ import annotations

import argparse
import json
import sys

from . import config as cfgmod
from dataclasses import replace

from .config import Config


def percorso_pesi_diagnostica():
    from .motore import percorso_pesi_configurati
    try:
        return percorso_pesi_configurati(Config.carica())
    except Exception:
        return None


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Project VESTA - rilevamento precoce di incendi boschivi",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--sorgente", help="rtsp://…, indice USB (0), cartella, file video, 'sintetica'")
    p.add_argument("--postazione", help="nome della postazione mostrato nelle allerte")
    p.add_argument("--diagnostica", action="store_true", help="stampa lo stato dell'ambiente ed esce")
    return p


def main(argv=None) -> int:
    cfgmod.forza_utf8()
    args = parser().parse_args(argv)

    if args.diagnostica:
        d = cfgmod.diagnostica()
        d["pesi"] = str(percorso_pesi_diagnostica() or "")
        testo = json.dumps(d, indent=2, ensure_ascii=False)
        print(testo)
        # l'exe e' compilato senza console: qui print() non arriva a nessuno.
        # Il file e' l'unico modo per chi assiste la postazione di vedere questo
        # esito, e l'unico modo per la CI di sapere se la build e' viva
        scritto = cfgmod.CARTELLA_DATI / "diagnostica.json"
        try:
            cfgmod.prepara_cartelle()
            scritto.write_text(testo, encoding="utf-8")
            print(f"\n  scritta anche in {scritto}")
        except OSError as errore:
            print(f"\n  non scrivibile in {scritto}: {errore}")
        mancanti = [k for k, v in d["moduli"].items() if v is None]
        if mancanti:
            print(f"\n  mancano: {', '.join(mancanti)}")
            print("  -> apri VESTA.bat e scegli 'Installa o aggiorna VESTA'")
        return 0

    config = Config.carica()
    if args.sorgente:
        # qui siamo sulla riga di comando: fermarsi subito con il messaggio e'
        # giusto, dentro al supervisore no
        from .sorgenti import SorgenteSconosciuta, costruisci_sorgente
        try:
            costruisci_sorgente(args.sorgente, config.intervallo_sec)
        except SorgenteSconosciuta as errore:
            raise SystemExit(f"\n  {errore}\n")
        # --sorgente non aggiunge una telecamera: le sostituisce tutte, o una prova
        # continuerebbe a interrogare le telecamere vere della postazione
        config.telecamere = [replace(config.telecamere[0], sorgente=args.sorgente,
                                     attiva=True)]
    if args.postazione:  config.postazione = args.postazione

    from .nativa import app as nativa_app
    return nativa_app.esegui(config)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nchiuso.")
        sys.exit(0)
