#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta.py
L'unico comando. Tutto il resto passa da qui.

    python vesta.py                    avvia la sorveglianza
    python vesta.py installa           installa o aggiorna le dipendenze
    python vesta.py dati --scarica     scarica i pesi Pyronear
    python vesta.py collauda ...       misura ritardo e falsi allarmi
    python vesta.py prove              esegue le prove automatiche
    python vesta.py diagnostica        dice cosa c'e' e cosa manca

Prima c'erano sette file .bat e sei comandi Python diversi. Chi doveva usare
VESTA in sede doveva sapere QUALE. Adesso c'e' VESTA.bat da cliccare, e questo
file sotto per chi preferisce il terminale.

UNA REGOLA CHE VALE PIU' DI TUTTE
---------------------------------
Gli import pesanti (cv2, onnxruntime, fastapi) stanno DENTRO le funzioni dei
sottocomandi, mai in cima. Cosi' 'vesta.py installa' funziona anche su una
macchina dove non c'e' ancora niente installato -- che e' esattamente il
momento in cui serve. Se qualcuno sposta un import qui sopra, l'installatore
smette di partire proprio quando dovrebbe.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent
sys.path.insert(0, str(RADICE))


# =============================================================================
# SOTTOCOMANDI
# =============================================================================

def _avvia(resto: list) -> int:
    from avvia import main as avvia_main
    return avvia_main(resto)


def _diagnostica(resto: list) -> int:
    from avvia import main as avvia_main
    return avvia_main(["--diagnostica"])


def _dati(resto: list) -> int:
    from strumenti.setup import main as setup_main
    return setup_main(resto)


def _collauda(resto: list) -> int:
    from strumenti.collauda import main as collauda_main
    return collauda_main(resto)


def _prove(resto: list) -> int:
    from prove.test_vesta import main as prove_main
    return prove_main()


def _installa(resto: list) -> int:
    """
    Installa le dipendenze e, se mancano, scarica i pesi.

    Non c'e' piu' niente da scegliere: un solo file di requisiti, un solo
    backend. L'unica accortezza e' togliere di mezzo 'opencv-python' se c'e',
    perche' va in conflitto con la variante headless che usiamo noi (due
    pacchetti che forniscono lo stesso modulo cv2).
    """
    p = argparse.ArgumentParser(prog="vesta.py installa")
    p.add_argument("--niente-pesi", action="store_true",
                   help="installa le dipendenze ma non scaricare i modelli")
    args = p.parse_args(resto)

    requisiti = RADICE / "requisiti.txt"
    if not requisiti.exists():
        print(f"  [!] non trovo {requisiti}")
        return 1

    def pip(*argomenti: str) -> int:
        return subprocess.call([sys.executable, "-m", "pip", *argomenti])

    print("\n  Aggiorno pip …")
    pip("install", "--upgrade", "pip", "--quiet")

    # opencv-python e opencv-python-headless non possono convivere
    try:
        import cv2  # noqa: F401
        from importlib.metadata import distributions
        installati = {d.metadata["Name"].lower() for d in distributions()
                      if d.metadata and d.metadata.get("Name")}
        if "opencv-python" in installati:
            print("  Tolgo 'opencv-python' (va in conflitto con la variante headless) …")
            pip("uninstall", "-y", "opencv-python")
    except Exception:
        pass

    print(f"  Installo da {requisiti.name} …\n")
    if pip("install", "-r", str(requisiti)) != 0:
        print("\n  [!] Installazione fallita. L'errore e' qui sopra.\n")
        return 1

    if not args.niente_pesi:
        from strumenti.setup import scarica, pesi_presenti
        if not pesi_presenti():
            print("\n  Scarico i pesi Pyronear (~33 MB) …")
            scarica()
        else:
            print("\n  Pesi gia' presenti, non li riscarico.")

    print("\n  Fatto. Ora puoi avviare VESTA.\n")
    return 0


COMANDI = {
    "avvia": (_avvia, "avvia la sorveglianza e apre l'interfaccia"),
    "installa": (_installa, "installa o aggiorna le dipendenze e i pesi"),
    "dati": (_dati, "scarica i pesi Pyronear, mostra i rilasci disponibili"),
    "collauda": (_collauda, "misura ritardo di rilevazione e falsi allarmi"),
    "prove": (_prove, "esegue le prove automatiche"),
    "diagnostica": (_diagnostica, "dice cosa c'e' sulla macchina e cosa manca"),
}


def _aiuto() -> int:
    print(__doc__.split("UNA REGOLA")[0].rstrip())
    print("\n  Comandi disponibili:\n")
    for nome, (_, descrizione) in COMANDI.items():
        print(f"    {nome:<14} {descrizione}")
    print("\n  Ogni comando accetta --help per i suoi argomenti.\n")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] in {"-h", "--help", "aiuto"}:
        return _aiuto()

    # nessun comando, oppure direttamente delle opzioni: e' un avvio
    if not argv or argv[0].startswith("-"):
        return _avvia(argv)

    comando, resto = argv[0], argv[1:]
    if comando not in COMANDI:
        print(f"\n  Comando sconosciuto: '{comando}'\n")
        return _aiuto() or 2

    return COMANDI[comando][0](resto)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nchiuso.")
        sys.exit(0)
