#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

FILE_INCISO = RADICE / "vesta" / "_inciso.py"
SPEC = RADICE / "VESTA.spec"
USCITA = RADICE / "dist" / "VESTA"


def pesi_da_includere() -> Optional[Path]:
    # gli stessi pesi che userebbe questa macchina, non il primo .onnx che
    # capita: chi compila spedisce la rete che ha provato. estrai_onnx serve
    # perche' quello che si scarica da HuggingFace e' un .tar.gz, e dentro
    # l'exe non c'e' nessun posto scrivibile dove scompattarlo
    from vesta.config import Config
    from vesta.motore import percorso_pesi_configurati
    from vesta.rilevatori import estrai_onnx
    try:
        scelti = percorso_pesi_configurati(Config.carica())
        return estrai_onnx(Path(scelti)) if scelti else None
    except (SystemExit, OSError):
        return None


def _presupposti() -> list:
    mancano = []
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        mancano.append("PyInstaller non e' installato:  pip install pyinstaller")
    if not SPEC.exists():
        mancano.append(f"manca {SPEC.name}")
    return mancano


def incidi(revisione: Optional[str]) -> None:
    FILE_INCISO.write_text(
        "# -*- coding: utf-8 -*-\n"
        "# generato da strumenti/impacchetta.py -- non si modifica a mano\n"
        f"REVISIONE = {revisione!r}\n", encoding="utf-8")


def revisione_git() -> Optional[str]:
    try:
        fuori = subprocess.run(["git", "rev-parse", "--short=7", "HEAD"],
                               cwd=RADICE, capture_output=True, text=True, timeout=20)
        return fuori.stdout.strip() or None
    except Exception:
        return None


def dimensione(cartella: Path) -> float:
    return sum(p.stat().st_size for p in cartella.rglob("*") if p.is_file()) / 1e6


def verifica(exe: Path, revisione: Optional[str]) -> list:
    # l'exe e' compilato senza console: se la build e' morta, lanciarla non
    # stampa niente e non si apre niente. L'unico modo di accorgersene senza
    # aprirla a mano e' leggere il file che "diagnostica" scrive
    from vesta import __version__
    banco = Path(tempfile.mkdtemp(prefix="vesta-pacchetto-"))
    try:
        # una cartella dati vuota e' la macchina di chi riceve il pacchetto:
        # senza pesi suoi, deve trovare quelli che ha dentro
        esito = subprocess.run([str(exe), "diagnostica"], capture_output=True,
                               text=True, timeout=180,
                               env=dict(os.environ, VESTA_DATI=str(banco)))
        scritto = banco / "diagnostica.json"
        if not scritto.exists():
            return [f"l'exe non ha scritto {scritto.name} (uscita {esito.returncode}); "
                    f"la build non parte"]
        d = json.loads(scritto.read_text(encoding="utf-8"))
    except Exception as errore:
        return [f"l'exe non risponde: {type(errore).__name__}: {errore}"]
    finally:
        shutil.rmtree(banco, ignore_errors=True)

    guasti = []
    if d.get("vesta") != __version__:
        guasti.append(f"versione: dice {d.get('vesta')!r}, doveva dire {__version__!r}")
    if revisione and d.get("revisione") != revisione:
        guasti.append(f"revisione: dice {d.get('revisione')!r} invece di {revisione!r}: "
                      "la scatola nera non sapra' dire quale VESTA ha prodotto un evento")
    pesi = Path(d.get("pesi") or "")
    if not d.get("pesi"):
        guasti.append("pesi: non ne trova nessuno, il rilevatore sarebbe finto "
                      "e la finestra sembrerebbe sorvegliare")
    elif USCITA.resolve() not in pesi.resolve().parents:
        guasti.append(f"pesi: su una macchina senza VESTA-dati pesca {pesi}, "
                      "che fuori da questo PC non esiste")
    for nome, versione in (d.get("moduli") or {}).items():
        if versione is None:
            guasti.append(f"modulo mancante nel pacchetto: {nome}")
    return guasti


def main(argv=None) -> int:
    from vesta.config import forza_utf8
    forza_utf8()
    p = argparse.ArgumentParser(prog="vesta.py impacchetta",
                                description="Compila VESTA in un programma Windows")
    p.add_argument("--pulisci", action="store_true", help="butta build/ e dist/ prima")
    p.add_argument("--niente-verifica", action="store_true",
                   help="non lanciare il pacchetto finito per controllarlo")
    args = p.parse_args(argv)

    print("\n  IMPACCHETTA VESTA\n")
    mancano = _presupposti()
    pesi = pesi_da_includere() if not mancano else None
    if pesi is None and not mancano:
        # .gitignore contiene *.onnx: i pesi NON sono nel repository. Senza
        # questo controllo si spedisce un pacchetto in cui il rilevatore e'
        # finto, e la finestra sembra sorvegliare
        mancano.append("i pesi della rete non ci sono:  python vesta.py dati --scarica")
    if mancano:
        for riga in mancano:
            print(f"    [!] {riga}")
        print()
        return 1

    revisione = revisione_git()
    print(f"    pesi        {pesi.name}  ({pesi.stat().st_size / 1e6:.1f} MB)")
    print(f"    revisione   {revisione or 'sconosciuta: non e un albero git'}")
    incidi(revisione)

    if args.pulisci:
        for c in ("build", "dist"):
            shutil.rmtree(RADICE / c, ignore_errors=True)
        print("    pulito      build/ dist/")

    ambiente = dict(os.environ, VESTA_RADICE=str(RADICE), VESTA_PESI=str(pesi))
    print("\n  PyInstaller sta lavorando (uno o due minuti)...\n")
    esito = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                            "--distpath", str(RADICE / "dist"),
                            "--workpath", str(RADICE / "build"), str(SPEC)],
                           cwd=RADICE, env=ambiente)
    if esito.returncode != 0:
        print("\n  PyInstaller ha fallito: l'errore e' qui sopra.\n")
        return esito.returncode

    exe = USCITA / "VESTA.exe"
    if not exe.exists():
        print(f"\n  [!] la build e' finita ma {exe.name} non c'e'.\n")
        return 1
    print(f"\n  {USCITA}  ({dimensione(USCITA):.0f} MB)")

    if args.niente_verifica:
        print(f"  non verificato. Provalo con:  \"{exe}\" diagnostica\n")
        return 0

    print("  Controllo il pacchetto...")
    guasti = verifica(exe, revisione)
    if guasti:
        print("\n  IL PACCHETTO NON VA BENE:\n")
        for g in guasti:
            print(f"    [!] {g}")
        print()
        return 1
    print("  risponde, sa quale revisione e', e i pesi ce li ha dentro.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
