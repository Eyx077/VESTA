# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Optional

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

FILE_REVISIONE = RADICE / "vesta" / "_revisione_build.py"
SPEC = RADICE / "VESTA.spec"
SPEC_INSTALLATORE = RADICE / "Installatore.spec"
USCITA = RADICE / "dist" / "VESTA"
ARCHIVIO_PROGRAMMA = RADICE / "build" / "programma" / "VESTA.zip"
FILE_LICENZA = ("LICENSE", "ECCEZIONE_AGPL.md", "THIRD_PARTY_NOTICES.md", "TRADEMARKS.md")


def pesi_da_includere() -> Optional[Path]:
    # gli stessi pesi che userebbe questa macchina, non il primo .onnx trovato:
    # chi compila distribuisce il modello che ha provato. estrai_onnx serve
    # perché da HuggingFace si scarica un .tar.gz, e dentro l'exe non c'è
    # nessuna cartella scrivibile in cui estrarlo
    try:
        # gli import stanno qui dentro perché rilevatori importa cv2: su una
        # macchina senza dipendenze deve risultare il peso mancante, non
        # un'eccezione che nasconda anche l'assenza di PyInstaller
        from vesta.config import Config, percorso_pesi_configurati
        from vesta.rilevatori import estrai_onnx
        scelti = percorso_pesi_configurati(Config.carica())
        return estrai_onnx(Path(scelti)) if scelti else None
    except (SystemExit, Exception):
        # SystemExit non è una Exception: estrai_onnx la solleva in tre punti
        # ("formato non riconosciuto", "nessun .onnx dentro l'archivio"), che
        # sono proprio i casi del download interrotto. Senza, il traceback
        # sostituisce il messaggio che indica come rimediare
        return None


def _prerequisiti() -> "tuple[list, Optional[Path]]":
    mancano = []
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        mancano.append("PyInstaller non è installato:  pip install pyinstaller")
    for spec in (SPEC, SPEC_INSTALLATORE):
        if not spec.exists():
            mancano.append(f"manca {spec.name}")
    pesi = pesi_da_includere()
    if pesi is None:
        # .gitignore contiene *.onnx: i pesi non sono nel repository. Senza
        # questo controllo si distribuisce un pacchetto con il rilevatore
        # simulato, e la finestra sembra sorvegliare
        mancano.append("pesi del modello non trovati:  python vesta.py scarica --pesi")
    return mancano, pesi


def scrivi_revisione(revisione: Optional[str]) -> None:
    FILE_REVISIONE.write_text(
        "# -*- coding: utf-8 -*-\n"
        "# generato da strumenti/compila.py, non modificare\n"
        f"REVISIONE = {revisione!r}\n", encoding="utf-8")


def revisione_git() -> Optional[str]:
    def _git(*argomenti: str) -> str:
        return subprocess.run(["git", *argomenti], cwd=RADICE, timeout=20,
                              capture_output=True, text=True).stdout
    try:
        commit = _git("rev-parse", "--short=7", "HEAD").strip()
        if not commit:
            return None
        # un albero con modifiche non corrisponde al commit dichiarato.
        # --untracked-files=no: un CSV di misura non cambia il codice
        modifiche = _git("status", "--porcelain", "--untracked-files=no").strip()
        return f"{commit}-dirty" if modifiche else commit
    except Exception:
        return None


def dimensione(cartella: Path) -> float:
    return sum(p.stat().st_size for p in cartella.rglob("*") if p.is_file()) / 1e6


def _ultime_righe(testo: str, righe: int = 6) -> str:
    # l'ultima riga riporta la causa dell'errore, non la prima. E passa dalla
    # maschera come ogni altro output: qui la cartella dati è vuota, ma basta
    # puntare verifica() a una cartella reale
    from vesta.config import maschera_credenziali_nel_testo
    utili = [r.strip() for r in (testo or "").splitlines() if r.strip()]
    return maschera_credenziali_nel_testo(" / ".join(utili[-righe:])) or "nessun output"


def problemi_del_pacchetto(d: dict, revisione: Optional[str], versione: str,
                           uscita: Path) -> list:
    problemi = []
    if d.get("vesta") != versione:
        problemi.append(f"versione: riporta {d.get('vesta')!r} invece di {versione!r}")
    if revisione and d.get("revisione") != revisione:
        problemi.append(f"revisione: riporta {d.get('revisione')!r} invece di {revisione!r}: "
                        "non sarà possibile risalire alla build che ha prodotto un evento")
    pesi = d.get("pesi") or ""
    if not pesi:
        problemi.append("pesi: nessuno trovato, il rilevatore sarebbe simulato "
                        "e la finestra sembrerebbe sorvegliare")
    elif uscita.resolve() not in Path(pesi).resolve().parents:
        problemi.append(f"pesi: senza VESTA-dati usa {pesi}, "
                        "che non esiste fuori da questo PC")
    for nome, presente in (d.get("moduli") or {}).items():
        if presente is None:
            problemi.append(f"modulo mancante nel pacchetto: {nome}")
    return problemi


def verifica(exe: Path, revisione: Optional[str], uscita: Path = USCITA) -> list:
    # l'exe è compilato senza console: se la build non funziona, avviarla non
    # stampa nulla e non apre nulla. L'unico modo di accorgersene senza aprirla
    # manualmente è leggere il file scritto da "diagnostica"
    from vesta import __version__
    cartella_prova = Path(tempfile.mkdtemp(prefix="vesta-pacchetto-"))
    try:
        # una cartella dati vuota riproduce la macchina di chi riceve il pacchetto:
        # senza pesi propri, deve trovare quelli inclusi
        esito = subprocess.run([str(exe), "diagnostica"], capture_output=True,
                               text=True, timeout=180,
                               env=dict(os.environ, VESTA_DATI=str(cartella_prova)))
        file_diagnostica = cartella_prova / "diagnostica.json"
        if not file_diagnostica.exists():
            # senza le ultime righe di stderr resterebbe solo "non si avvia": il
            # pacchetto non ha console, quindi non c'è nessun altro output
            return [f"l'exe non ha scritto {file_diagnostica.name}: la build non si avvia "
                    f"(codice di uscita {esito.returncode}): "
                    f"{_ultime_righe(esito.stderr or esito.stdout)}"]
        d = json.loads(file_diagnostica.read_text(encoding="utf-8"))
    except Exception as errore:
        return [f"l'exe non risponde: {type(errore).__name__}: {errore}"]
    finally:
        shutil.rmtree(cartella_prova, ignore_errors=True)

    problemi = []
    if esito.returncode != 0:
        # il file può esistere comunque: "diagnostica" lo scrive a metà
        # funzione, e un exe che termina con errore subito dopo sembrerebbe sano
        problemi.append(f"l'exe termina con codice {esito.returncode}: "
                        f"{_ultime_righe(esito.stderr or esito.stdout)}")
    return problemi + problemi_del_pacchetto(d, revisione, __version__, uscita)


def nome_installatore() -> str:
    from vesta import __version__
    return f"VESTA-{__version__}-setup"


def comprimi(cartella: Path, archivio: Path) -> None:
    archivio.parent.mkdir(parents=True, exist_ok=True)
    parziale = archivio.with_suffix(".parziale")
    with zipfile.ZipFile(parziale, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(cartella.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(cartella).as_posix())
    os.replace(parziale, archivio)


def verifica_installatore(installatore: Path, revisione: Optional[str]) -> list:
    # la prova definitiva è su una macchina pulita, ma i problemi fra
    # l'installatore e VESTA emergono anche qui: l'exe a file unico avvia
    # VESTA.exe, ed entrambi sono PyInstaller
    from vesta import __version__
    cartella_prova = Path(tempfile.mkdtemp(prefix="vesta-installatore-"))
    cartella = cartella_prova / "Programmi" / "VESTA"
    file_rapporto = cartella_prova / "rapporto.json"
    try:
        esito = subprocess.run([str(installatore), "--silenzioso", "--senza-integrazione",
                                "--verifica", "--destinazione", str(cartella),
                                "--rapporto", str(file_rapporto)],
                               capture_output=True, text=True, timeout=900)
        if not file_rapporto.exists():
            return [f"l'installatore non ha scritto il rapporto (codice di uscita "
                    f"{esito.returncode}): {_ultime_righe(esito.stderr or esito.stdout)}"]
        rapporto = json.loads(file_rapporto.read_text(encoding="utf-8"))
        if rapporto.get("esito") != "installata":
            return [f"installazione non riuscita: {rapporto.get('errore')}"]

        problemi = []
        diagnostica = rapporto.get("diagnostica") or {}
        if "errore" in diagnostica:
            problemi.append("la VESTA installata, avviata dall'installatore, non si avvia: "
                            f"{diagnostica['errore']}")
        else:
            problemi += [f"installata: {g}" for g in
                         problemi_del_pacchetto(diagnostica, revisione, __version__, cartella)]

        disinstallazione = subprocess.run([str(cartella / "VESTA.exe"), "disinstalla", "--silenzioso"],
                                          capture_output=True, text=True, timeout=180)
        if disinstallazione.returncode != 0:
            problemi.append(f"la disinstallazione termina con codice {disinstallazione.returncode}")
        else:
            scadenza = time.monotonic() + 60
            while cartella.exists() and time.monotonic() < scadenza:
                time.sleep(1)
            if cartella.exists():
                problemi.append("la disinstallazione è terminata ma la cartella "
                                "del programma esiste ancora")
        return problemi
    except Exception as errore:
        return [f"l'installatore non risponde: {type(errore).__name__}: {errore}"]
    finally:
        shutil.rmtree(cartella_prova, ignore_errors=True)


def _compila_installatore(revisione: Optional[str], args) -> int:
    print("  Compressione del programma per l'installatore...")
    comprimi(USCITA, ARCHIVIO_PROGRAMMA)
    print(f"    archivio    {ARCHIVIO_PROGRAMMA.stat().st_size / 1e6:.0f} MB compressi")

    nome = nome_installatore()
    ambiente = dict(os.environ, VESTA_RADICE=str(RADICE), VESTA_ARCHIVIO=str(ARCHIVIO_PROGRAMMA),
                    VESTA_NOME_INSTALLATORE=nome)
    print("\n  Compilazione dell'installatore con PyInstaller...\n")
    esito = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                            "--distpath", str(RADICE / "dist"),
                            "--workpath", str(RADICE / "build"), str(SPEC_INSTALLATORE)],
                           cwd=RADICE, env=ambiente)
    if esito.returncode != 0:
        print("\n  PyInstaller non è riuscito a compilare l'installatore: l'errore è riportato sopra.\n")
        return esito.returncode
    installatore = RADICE / "dist" / f"{nome}.exe"
    if not installatore.exists():
        print(f"\n  [!] build terminata ma {installatore.name} non trovato.\n")
        return 1
    print(f"\n  {installatore}  ({installatore.stat().st_size / 1e6:.0f} MB)")

    if args.senza_verifica:
        return 0
    print("  Verifica dell'installatore: installazione, avvio, disinstallazione...")
    problemi = verifica_installatore(installatore, revisione)
    if problemi:
        print("\n  VERIFICA DELL'INSTALLATORE NON SUPERATA:\n")
        for g in problemi:
            print(f"    [!] {g}")
        print()
        return 1
    print("  installazione, avvio con i pesi inclusi e disinstallazione riusciti.\n")
    return 0


def _compila(pesi: Path, revisione: Optional[str], args) -> int:
    if args.pulisci:
        for c in ("build", "dist"):
            shutil.rmtree(RADICE / c, ignore_errors=True)
        print("    rimosse     build/ dist/")

    ambiente = dict(os.environ, VESTA_RADICE=str(RADICE), VESTA_PESI=str(pesi))
    print("\n  Compilazione con PyInstaller (uno o due minuti)...\n")
    esito = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                            "--distpath", str(RADICE / "dist"),
                            "--workpath", str(RADICE / "build"), str(SPEC)],
                           cwd=RADICE, env=ambiente)
    if esito.returncode != 0:
        print("\n  PyInstaller non è riuscito a compilare: l'errore è riportato sopra.\n")
        return esito.returncode

    exe = USCITA / "VESTA.exe"
    if not exe.exists():
        print(f"\n  [!] build terminata ma {exe.name} non trovato.\n")
        return 1
    print(f"\n  {USCITA}  ({dimensione(USCITA):.0f} MB)")

    if args.senza_verifica:
        print(f"  pacchetto non verificato. Per verificarlo:  \"{exe}\" diagnostica\n")
    else:
        print("  Verifica del pacchetto...")
        problemi = verifica(exe, revisione)
        problemi += [f"manca {n}: il programma non si può distribuire" for n in FILE_LICENZA
                     if not (USCITA / "_internal" / n).is_file()]
        if problemi:
            print("\n  VERIFICA DEL PACCHETTO NON SUPERATA:\n")
            for g in problemi:
                print(f"    [!] {g}")
            print()
            return 1
        print("  il pacchetto si avvia, riporta la revisione corretta e include i pesi.")
        print(f"  licenze nel pacchetto: {', '.join(FILE_LICENZA)}, licenze/\n")

    if args.senza_installatore:
        return 0
    # l'archivio contiene la cartella appena verificata: un installatore compilato
    # da una build non superata distribuirebbe proprio la VESTA che non si avvia
    return _compila_installatore(revisione, args)


def main(argv=None) -> int:
    from vesta.config import forza_utf8
    forza_utf8()
    p = argparse.ArgumentParser(prog="vesta.py compila",
                                description="Compila VESTA e il suo installatore")
    p.add_argument("--pulisci", action="store_true",
                   help="elimina build/ e dist/ prima di compilare")
    p.add_argument("--senza-verifica", action="store_true",
                   help="non avvia il pacchetto compilato per verificarlo")
    p.add_argument("--senza-installatore", action="store_true",
                   help="compila solo dist/VESTA, senza installatore")
    args = p.parse_args(argv)

    print("\n  COMPILAZIONE DI VESTA\n")
    mancano, pesi = _prerequisiti()
    if mancano:
        for riga in mancano:
            print(f"    [!] {riga}")
        print()
        return 1

    revisione = revisione_git()
    print(f"    pesi        {pesi.name}  ({pesi.stat().st_size / 1e6:.1f} MB)")
    print(f"    revisione   {revisione or 'sconosciuta: la cartella non è un repository git'}")
    scrivi_revisione(revisione)
    try:
        return _compila(pesi, revisione, args)
    finally:
        # revisione() lo preferisce alla .git, e git status non lo mostra: se
        # restasse, VESTA da sorgente dichiarerebbe per sempre questa revisione
        FILE_REVISIONE.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
