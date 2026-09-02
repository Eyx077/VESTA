#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta.py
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
import os
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent
sys.path.insert(0, str(RADICE))


# =============================================================================
# SOTTOCOMANDI
# =============================================================================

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
    """
    Rigioca un incendio VERO davanti a chi deve decidere.

    Serve perche' la scena sintetica di '--sorgente sintetica' non convince
    piu' nessuno appena i pesi veri sono in macchina: il modello Pyronear e'
    addestrato su fumo vero e su un pennacchio disegnato non vede niente
    (verificato: zero rilevazioni su tutti i fotogrammi). Le sequenze FIgLib
    invece sono incendi reali ripresi da torri fisse a un fotogramma al
    minuto, cioe' esattamente il mestiere di VESTA.

    Il tempo e' simulato: un minuto di incendio dura una frazione di secondo,
    quindi ottanta minuti stanno dentro una riunione.
    """
    from vesta.config import CARTELLA_DATI
    p = argparse.ArgumentParser(
        prog="vesta.py dimostra",
        description="Rigioca un incendio vero (FIgLib) dentro l'interfaccia")
    p.add_argument("--sequenza", help="cartella della sequenza; senza, usa la prima disponibile")
    p.add_argument("--elenco", action="store_true", help="mostra le sequenze gia' scaricate")
    p.add_argument("--porta", type=int)
    p.add_argument("--lan", action="store_true", help="visibile dagli altri PC e dal telefono")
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

    resto_avvio = ["--sorgente", str(cartella)]
    if args.porta:
        resto_avvio += ["--porta", str(args.porta)]
    if args.lan:
        resto_avvio += ["--lan"]
    return _avvia(resto_avvio)



def _prove(resto: list) -> int:
    # --lento aggiunge la prova end-to-end su un incendio vero: costa minuti
    # perche' fa inferenza vera, quindi non sta nella suite di tutti i giorni.
    # Va letto PRIMA dell'import, perche' le prove girano al momento dell'import.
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
    "benchmark": (_benchmark, "rigioca tutte le sequenze e confronta con la baseline"),
    "dimostra": (_dimostra, "rigioca un incendio vero nell'interfaccia"),
    "avvio": (_avvio, "fa ripartire VESTA da sola dopo un riavvio o un blackout"),
    "scatola": (_scatola, "registratore di bordo: tutto quello che e' stato detto e fatto"),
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
    from vesta.config import forza_utf8
    forza_utf8()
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
