#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VESTA - rilevamento precoce di incendi boschivi.

    python vesta.py                              avvia la sorveglianza
    python vesta.py sviluppo                     prepara questo PC per lo sviluppo
    python vesta.py installa                     installa o aggiorna le dipendenze
    python vesta.py scarica --pesi               scarica i pesi Pyronear
    python vesta.py scarica --figlib             scarica sequenze FIgLib di incendi reali
    python vesta.py dimostra                     riproduce un incendio reale nell'interfaccia
    python vesta.py collauda ...                 misura ritardo di rilevamento e falsi allarmi
    python vesta.py benchmark                    riproduce tutte le sequenze e confronta i risultati
    python vesta.py avvio-automatico --installa  avvia VESTA all'accesso a Windows
    python vesta.py accesso-automatico --configura  Windows entra da solo dopo un riavvio
    python vesta.py prove                        esegue le prove automatiche
    python vesta.py diagnostica                  verifica dipendenze e ambiente
    python vesta.py compila                      compila VESTA e il programma di installazione

"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

RADICE = Path(__file__).resolve().parent
sys.path.insert(0, str(RADICE))


# Gli import pesanti stanno dentro le funzioni: 'vesta.py installa'
# deve partire su una macchina dove non c'è ancora niente
def _avvia(resto: list) -> int:
    from vesta.avvia import main as avvia_main
    return avvia_main(resto)


def _diagnostica(resto: list) -> int:
    from vesta.avvia import main as avvia_main
    return avvia_main(["--diagnostica"])


def _scarica(resto: list) -> int:
    from strumenti.scarica import main as scarica_main
    return scarica_main(resto)


def _collauda(resto: list) -> int:
    from strumenti.collauda import main as collauda_main
    return collauda_main(resto)


def _benchmark(resto: list) -> int:
    from strumenti.benchmark import main as benchmark_main
    return benchmark_main(resto)


def _dimostra(resto: list) -> int:
    from vesta.config import CARTELLA_DATI
    p = argparse.ArgumentParser(
        prog="vesta.py dimostra",
        description="Riproduce un incendio reale (FIgLib) nell'interfaccia")
    p.add_argument("--sequenza", help="cartella della sequenza; senza, usa la prima disponibile")
    p.add_argument("--elenco", action="store_true", help="elenca le sequenze scaricate")
    args = p.parse_args(resto)

    radice = CARTELLA_DATI / "figlib"
    disponibili = []
    if radice.is_dir():
        disponibili = sorted(c for c in radice.glob("*")
                             if c.is_dir() and any(c.glob("*.jpg")))

    if args.elenco:
        print()
        if not disponibili:
            print("  Nessuna sequenza scaricata. Usa:  vesta.py scarica --figlib")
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
        print("  Nessuna sequenza disponibile.")
        print("  Per scaricarle:  vesta.py scarica --figlib")
        print()
        return 1

    if not cartella.is_dir():
        print()
        print(f"  Non trovo {cartella}")
        print()
        return 1

    print()
    print(f"  DIMOSTRAZIONE: {cartella.name}")
    print(f"  {len(list(cartella.glob('*.jpg')))} fotogrammi, uno al minuto, incendio reale.")
    print("  Fonte: FIgLib, HPWREN / UC San Diego, https://www.hpwren.ucsd.edu/")
    print()

    return _avvia(["--sorgente", str(cartella)])


def _prove(resto: list) -> int:
    if "--estese" in resto:
        os.environ["VESTA_PROVE_ESTESE"] = "1"
    from prove.test_vesta import main as prove_main
    return prove_main()


def _avvio_automatico(resto: list) -> int:
    from strumenti.avvio_automatico import main as avvio_automatico_main
    return avvio_automatico_main(resto)


def _accesso_automatico(resto: list) -> int:
    from strumenti.accesso_automatico import main as accesso_automatico_main
    return accesso_automatico_main(resto)


def _disinstalla(resto: list) -> int:
    from vesta.nativa.installatore import esegui_disinstallazione
    return esegui_disinstallazione(resto)


def _compila(resto: list) -> int:
    from strumenti.compila import main as compila_main
    return compila_main(resto)


def _sviluppo(resto: list) -> int:
    from strumenti.sviluppo import main as sviluppo_main
    return sviluppo_main(resto)


def _installa(resto: list) -> int:
    p = argparse.ArgumentParser(prog="vesta.py installa")
    p.add_argument("--senza-pesi", action="store_true",
                   help="installa le dipendenze senza scaricare i pesi")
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
            print("  Rimuovo 'opencv-python' (in conflitto con la variante headless) …")
            pip("uninstall", "-y", "opencv-python")
    except Exception:
        pass

    print(f"  Installo da {requisiti.name} …\n")
    if pip("install", "-r", str(requisiti)) != 0:
        print("\n  [!] Installazione non riuscita: il dettaglio dell'errore è qui sopra.\n")
        return 1

    if not args.senza_pesi:
        from strumenti.scarica import scarica_pesi, pesi_scaricati
        if not pesi_scaricati():
            print("\n  Scarico i pesi Pyronear (~33 MB) …")
            scarica_pesi()
        else:
            print("\n  Pesi già presenti.")

    print("\n  Installazione completata. VESTA è pronta per l'avvio.\n")
    return 0


COMANDI = {
    "avvia": (_avvia, "avvia la sorveglianza e apre l'interfaccia"),
    "sviluppo": (_sviluppo, "prepara questo PC per lo sviluppo: .venv, librerie, pesi, prove"),
    "installa": (_installa, "installa o aggiorna le dipendenze e i pesi"),
    "scarica": (_scarica, "scarica i pesi Pyronear e le sequenze FIgLib"),
    "collauda": (_collauda, "misura ritardo di rilevamento e falsi allarmi"),
    "benchmark": (_benchmark, "riproduce tutte le sequenze e confronta con la baseline"),
    "dimostra": (_dimostra, "riproduce un incendio reale nell'interfaccia"),
    "avvio-automatico": (_avvio_automatico, "avvia VESTA all'accesso a Windows"),
    "accesso-automatico": (_accesso_automatico, "fa entrare Windows da solo dopo un riavvio"),
    "prove": (_prove, "esegue le prove automatiche"),
    "diagnostica": (_diagnostica, "verifica dipendenze e ambiente"),
    "compila": (_compila, "compila VESTA e il programma di installazione"),
    "disinstalla": (_disinstalla, "disinstalla VESTA e conserva i dati"),
}


# gli altri servono a chi sviluppa e non funzionano dentro l'exe: "installa"
# chiamerebbe "python -m pip", che nell'eseguibile non esiste, e "prove" cerca
# una cartella prove/ che nel pacchetto non c'è
COMANDI_ESEGUIBILE = ("avvia", "avvio-automatico", "accesso-automatico", "diagnostica",
                      "disinstalla")


def _compilato() -> bool:
    from vesta.percorsi import compilato
    return compilato()


def python_ambiente(radice: Path = RADICE, prefisso: str = sys.prefix) -> Optional[Path]:
    # sul PC le librerie stanno nella .venv di 'vesta.py sviluppo': chi scrive
    # 'python vesta.py', persona o Claude, userebbe il Python di sistema senza librerie
    if os.environ.get("VESTA_AMBIENTE_ATTIVO") == "1":
        return None
    cartella = radice / ".venv"
    python = cartella / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists() or Path(prefisso).resolve() == cartella.resolve():
        return None
    return python


def _disponibili() -> dict:
    if not _compilato():
        return COMANDI
    return {n: v for n, v in COMANDI.items() if n in COMANDI_ESEGUIBILE}


def _aiuto() -> int:
    # nell'eseguibile l'elenco del docstring parla di "python vesta.py" e di otto
    # comandi che qui non ci sono: stamparlo accanto a quelli veri si contraddice
    print(__doc__.splitlines()[1] if _compilato() else __doc__.rstrip())
    print("\n  Comandi disponibili:\n")
    for nome, (_, descrizione) in _disponibili().items():
        print(f"    {nome:<14} {descrizione}")
    esclusi = [n for n in COMANDI if n not in _disponibili()]
    if esclusi:
        print(f"\n  Non disponibili in questa versione: {', '.join(esclusi)}.")
        print("  Richiedono il codice sorgente e Python.")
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
        # un comando che esiste ma qui non c'è merita il suo motivo: dire
        # "sconosciuto" manda a cercare un errore di battitura che non c'è
        if comando in COMANDI:
            print(f"\n  '{comando}' non è disponibile in questa versione di VESTA: "
                  f"richiede il codice sorgente e Python.\n")
            return 2
        print(f"\n  Comando sconosciuto: '{comando}'\n")
        return _aiuto() or 2

    return disponibili[comando][0](resto)


if __name__ == "__main__":
    try:
        ambiente = None if _compilato() else python_ambiente()
        if ambiente:
            os.environ["VESTA_AMBIENTE_ATTIVO"] = "1"
            sys.exit(subprocess.call([str(ambiente), str(Path(__file__).resolve()),
                                      *sys.argv[1:]]))
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nchiuso.")
        sys.exit(0)
