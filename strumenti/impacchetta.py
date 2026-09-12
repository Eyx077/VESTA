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
    try:
        # gli import stanno qui dentro perche' rilevatori tira su cv2: su una
        # macchina spoglia deve mancare un peso, non esplodere prima di dire
        # anche che manca PyInstaller
        from vesta.config import Config, percorso_pesi_configurati
        from vesta.rilevatori import estrai_onnx
        scelti = percorso_pesi_configurati(Config.carica())
        return estrai_onnx(Path(scelti)) if scelti else None
    except (SystemExit, Exception):
        # SystemExit non e' una Exception: estrai_onnx la alza in tre punti
        # ("formato non riconosciuto", "nessun .onnx dentro l'archivio"), che
        # sono proprio i casi del download interrotto. Senza, il traceback
        # sostituisce il messaggio che dice come rimediare
        return None


def _presupposti() -> "tuple[list, Optional[Path]]":
    mancano = []
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        mancano.append("PyInstaller non e' installato:  pip install pyinstaller")
    if not SPEC.exists():
        mancano.append(f"manca {SPEC.name}")
    pesi = pesi_da_includere()
    if pesi is None:
        # .gitignore contiene *.onnx: i pesi NON sono nel repository. Senza
        # questo controllo si spedisce un pacchetto in cui il rilevatore e'
        # finto, e la finestra sembra sorvegliare
        mancano.append("i pesi della rete non ci sono:  python vesta.py dati --scarica")
    return mancano, pesi


def incidi(revisione: Optional[str]) -> None:
    FILE_INCISO.write_text(
        "# -*- coding: utf-8 -*-\n"
        "# generato da strumenti/impacchetta.py -- non si modifica a mano\n"
        f"REVISIONE = {revisione!r}\n", encoding="utf-8")


def revisione_git() -> Optional[str]:
    def _git(*argomenti: str) -> str:
        return subprocess.run(["git", *argomenti], cwd=RADICE, timeout=20,
                              capture_output=True, text=True).stdout
    try:
        testa = _git("rev-parse", "--short=7", "HEAD").strip()
        if not testa:
            return None
        # un albero sporco non e' il commit che dichiara: chi indaga un evento
        # partendo dalla revisione andrebbe a leggere su GitHub righe che non
        # sono quelle che hanno deciso. --untracked-files=no perche' un CSV di
        # misura o un file di appunti non cambiano una riga di quelle che
        # decidono, e un suffisso che compare sempre non lo guarda piu' nessuno
        sporco = _git("status", "--porcelain", "--untracked-files=no").strip()
        return f"{testa}-sporco" if sporco else testa
    except Exception:
        return None


def dimensione(cartella: Path) -> float:
    return sum(p.stat().st_size for p in cartella.rglob("*") if p.is_file()) / 1e6


def _coda(testo: str, righe: int = 6) -> str:
    # l'ultima riga e' quella che dice perche' e' morto, non la prima. E passa
    # dalla maschera come ogni altra cosa che stampa una risposta: qui la
    # cartella dati e' vuota, ma basta puntare verifica() a una vera
    from vesta.config import maschera_credenziali_ovunque
    utili = [r.strip() for r in (testo or "").splitlines() if r.strip()]
    return maschera_credenziali_ovunque(" / ".join(utili[-righe:])) or "e non ha detto niente"


def guasti_del_pacchetto(d: dict, revisione: Optional[str], versione: str,
                         uscita: Path) -> list:
    guasti = []
    if d.get("vesta") != versione:
        guasti.append(f"versione: dice {d.get('vesta')!r}, doveva dire {versione!r}")
    if revisione and d.get("revisione") != revisione:
        guasti.append(f"revisione: dice {d.get('revisione')!r} invece di {revisione!r}: "
                      "la scatola nera non sapra' dire quale VESTA ha prodotto un evento")
    pesi = d.get("pesi") or ""
    if not pesi:
        guasti.append("pesi: non ne trova nessuno, il rilevatore sarebbe finto "
                      "e la finestra sembrerebbe sorvegliare")
    elif uscita.resolve() not in Path(pesi).resolve().parents:
        guasti.append(f"pesi: su una macchina senza VESTA-dati pesca {pesi}, "
                      "che fuori da questo PC non esiste")
    for nome, presente in (d.get("moduli") or {}).items():
        if presente is None:
            guasti.append(f"modulo mancante nel pacchetto: {nome}")
    return guasti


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
            # senza la coda di stderr resta solo "non parte": il pacchetto non
            # ha console, quindi non c'e' nessun altro posto dove guardare
            return [f"l'exe non ha scritto {scritto.name}, la build non parte "
                    f"(uscita {esito.returncode}): {_coda(esito.stderr or esito.stdout)}"]
        d = json.loads(scritto.read_text(encoding="utf-8"))
    except Exception as errore:
        return [f"l'exe non risponde: {type(errore).__name__}: {errore}"]
    finally:
        shutil.rmtree(banco, ignore_errors=True)

    guasti = []
    if esito.returncode != 0:
        # il file puo' esserci lo stesso: "diagnostica" lo scrive a meta'
        # funzione, e un exe che muore subito dopo passerebbe per buono
        guasti.append(f"l'exe esce con {esito.returncode}: "
                      f"{_coda(esito.stderr or esito.stdout)}")
    return guasti + guasti_del_pacchetto(d, revisione, __version__, USCITA)


def _compila(pesi: Path, revisione: Optional[str], args) -> int:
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
    mancano, pesi = _presupposti()
    if mancano:
        for riga in mancano:
            print(f"    [!] {riga}")
        print()
        return 1

    revisione = revisione_git()
    print(f"    pesi        {pesi.name}  ({pesi.stat().st_size / 1e6:.1f} MB)")
    print(f"    revisione   {revisione or 'sconosciuta: non e un albero git'}")
    incidi(revisione)
    try:
        return _compila(pesi, revisione, args)
    finally:
        # il file inciso resta nell'albero dei sorgenti e revisione() lo
        # preferisce alla .git: lasciarlo li' vuol dire che da qui in poi VESTA
        # lanciata da sorgente dichiara per sempre la revisione di questa build,
        # e siccome e' in .gitignore non lo vede nemmeno git status
        FILE_INCISO.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
