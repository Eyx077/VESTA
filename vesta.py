#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
L'unico comando. Tutto il resto passa da qui.

    python vesta.py                    avvia la sorveglianza
    python vesta.py installa           installa o aggiorna le dipendenze
    python vesta.py dati --scarica     scarica i pesi Pyronear
    python vesta.py dati --figlib      scarica incendi VERI per prove e dimostrazioni
    python vesta.py dimostra           rigioca un incendio vero nell'interfaccia
    python vesta.py collauda ...       misura ritardo e falsi allarmi
    python vesta.py benchmark          rigioca TUTTE le sequenze e fa la tabella
    python vesta.py avvio --installa   VESTA riparte da sola dopo un blackout
    python vesta.py scatola            registratore di bordo: cosa e' stato detto e fatto
    python vesta.py prove              esegue le prove automatiche
    python vesta.py diagnostica        dice cosa c'e' e cosa manca
    python vesta.py impacchetta        compila VESTA in un programma Windows

"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent
sys.path.insert(0, str(RADICE))


# Gli import pesanti stanno dentro le funzioni: 'vesta.py installa'
# deve partire su una macchina dove non c'e' ancora niente
def _avvia(resto: list) -> int:
    from vesta.avvia import main as avvia_main
    return avvia_main(resto)


def _diagnostica(resto: list) -> int:
    from vesta.avvia import main as avvia_main
    return avvia_main(["--diagnostica"])


def _dati(resto: list) -> int:
    from strumenti.setup import main as setup_main
    return setup_main(resto)


def _collauda(resto: list) -> int:
    from strumenti.collauda import main as collauda_main
    return collauda_main(resto)


def _benchmark(resto: list) -> int:
    from strumenti.benchmark_completo import main as benchmark_main
    return benchmark_main(resto)


def _dimostra(resto: list) -> int:
    from vesta.config import CARTELLA_DATI
    p = argparse.ArgumentParser(
        prog="vesta.py dimostra",
        description="Rigioca un incendio vero (FIgLib) dentro l'interfaccia")
    p.add_argument("--sequenza", help="cartella della sequenza; senza, usa la prima disponibile")
    p.add_argument("--elenco", action="store_true", help="mostra le sequenze gia' scaricate")
    args = p.parse_args(resto)

    radice = CARTELLA_DATI / "figlib"
    disponibili = []
    if radice.is_dir():
        disponibili = sorted(c for c in radice.glob("*")
                             if c.is_dir() and any(c.glob("*.jpg")))

    if args.elenco:
        print()
        if not disponibili:
            print("  Nessuna sequenza scaricata. Usa:  vesta.py dati --figlib")
            print()
            return 1
        for c in disponibili:
            print(f"    {c.name}   ({len(list(c.glob('*.jpg')))} fotogrammi)")
        print()
        return 0

    if args.sequenza:
        cartella = Path(args.sequenza)
        if not cartella.is_dir():
            cartella = radice / args.sequenza
    elif disponibili:
        cartella = disponibili[0]
    else:
        print()
        print("  Non ci sono incendi da rigiocare.")
        print("  Scaricali una volta sola con:  vesta.py dati --figlib")
        print()
        return 1

    if not cartella.is_dir():
        print()
        print(f"  Non trovo {cartella}")
        print()
        return 1

    print()
    print(f"  DIMOSTRAZIONE -- {cartella.name}")
    print(f"  {len(list(cartella.glob('*.jpg')))} fotogrammi, uno per minuto, incendio vero.")
    print("  Fonte: FIgLib, HPWREN / UC San Diego -- https://www.hpwren.ucsd.edu/")
    print()

    return _avvia(["--sorgente", str(cartella)])


def _prove(resto: list) -> int:
    if "--lento" in resto:
        os.environ["VESTA_PROVE_LENTE"] = "1"
    from prove.test_vesta import main as prove_main
    return prove_main()


def _avvio(resto: list) -> int:
    from strumenti.avvio_automatico import main as avvio_main
    return avvio_main(resto)


def _scatola(resto: list) -> int:
    from strumenti.scatola_nera import main as scatola_main
    return scatola_main(resto)


def _impacchetta(resto: list) -> int:
    from strumenti.impacchetta import main as impacchetta_main
    return impacchetta_main(resto)


def _installa(resto: list) -> int:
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

    try:
        import cv2  # noqa: F401
        from importlib.metadata import distributions
        installati = {d.metadata["Name"].lower() for d in distributions()
                      if d.metadata and d.metadata.get("Name")}
        # opencv-python e opencv-python-headless danno lo stesso cv2: non convivono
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
    "benchmark": (_benchmark, "rigioca tutte le sequenze e confronta con la baseline"),
    "dimostra": (_dimostra, "rigioca un incendio vero nell'interfaccia"),
    "avvio": (_avvio, "fa ripartire VESTA da sola dopo un riavvio o un blackout"),
    "scatola": (_scatola, "registratore di bordo: tutto quello che e' stato detto e fatto"),
    "prove": (_prove, "esegue le prove automatiche"),
    "diagnostica": (_diagnostica, "dice cosa c'e' sulla macchina e cosa manca"),
    "impacchetta": (_impacchetta, "compila VESTA in un programma Windows"),
}


# gli altri otto servono a chi sviluppa e non funzionano dentro l'exe: "installa"
# chiamerebbe "python -m pip", che congelato non esiste, e "prove" cerca una
# cartella prove/ che nel pacchetto non c'e'
COMANDI_CONGELATI = ("avvia", "avvio", "diagnostica")


def _congelato() -> bool:
    from vesta.percorsi import congelato
    return congelato()


def _disponibili() -> dict:
    if not _congelato():
        return COMANDI
    return {n: v for n, v in COMANDI.items() if n in COMANDI_CONGELATI}


def _aiuto() -> int:
    # congelata, l'elenco del docstring parla di "python vesta.py" e di sette
    # comandi che qui non ci sono: stamparlo accanto a quelli veri si contraddice
    print(__doc__.splitlines()[1] if _congelato() else __doc__.rstrip())
    print("\n  Comandi disponibili:\n")
    for nome, (_, descrizione) in _disponibili().items():
        print(f"    {nome:<14} {descrizione}")
    esclusi = [n for n in COMANDI if n not in _disponibili()]
    if esclusi:
        print(f"\n  Non disponibili in questa versione: {', '.join(esclusi)}.")
        print("  Servono il codice sorgente e Python: qui c'e' solo il programma.")
    print("\n  Ogni comando accetta --help per i suoi argomenti.\n")
    return 0


def main(argv=None) -> int:
    from vesta.config import forza_utf8
    forza_utf8()
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] in {"-h", "--help", "aiuto"}:
        return _aiuto()

    if not argv or argv[0].startswith("-"):
        return _avvia(argv)

    comando, resto = argv[0], argv[1:]
    disponibili = _disponibili()
    if comando not in disponibili:
        # un comando che esiste ma qui non c'e' merita il suo motivo: dire
        # "sconosciuto" manda a cercare un errore di battitura che non c'e'
        if comando in COMANDI:
            print(f"\n  '{comando}' non c'e' in questa versione di VESTA: serve il "
                  f"codice sorgente e Python installato.\n")
            return 2
        print(f"\n  Comando sconosciuto: '{comando}'\n")
        return _aiuto() or 2

    return disponibili[comando][0](resto)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nchiuso.")
        sys.exit(0)
