# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import os
import sys
from pathlib import Path, PureWindowsPath
from typing import List, Optional

# nessun import di VESTA qui dentro: vesta.py lo carica prima degli import
# pesanti, e deve poter partire su una macchina dove non c'è ancora niente

CARTELLA_PESI_INCLUSI = "pesi"


def compilato() -> bool:
    return bool(getattr(sys, "frozen", False))


def cartella_dati() -> Path:
    # da sorgente una cartella propria: sullo stesso PC c'è spesso la VESTA
    # installata che sorveglia, e pesi, storico o config.json di sviluppo
    # finirebbero nei suoi. Prima bastava dimenticare VESTA_DATI una volta
    impostata = os.environ.get("VESTA_DATI")
    if impostata:
        return Path(impostata)
    return Path.home() / ("VESTA-dati" if compilato() else "VESTA-sviluppo")


def dati_precedenti(casa: Optional[Path] = None) -> Optional[Path]:
    # fino alla 2.1.0 anche da sorgente VESTA usava VESTA-dati: chi la avviava così
    # si ritroverebbe senza telecamere e token, senza sapere dove sono
    if compilato() or os.environ.get("VESTA_DATI"):
        return None
    casa = casa or Path.home()
    precedente = casa / "VESTA-dati"
    if (casa / "VESTA-sviluppo" / "config.json").exists() or not (precedente / "config.json").exists():
        return None
    return precedente


def nome_mutex() -> str:
    # da sorgente un altro nome, così si apre anche con la VESTA installata aperta
    return "Global\\VESTA-Sorveglianza" if compilato() else "Global\\VESTA-Sviluppo"


def file_di_pesi(percorso: Path) -> bool:
    # Pyronear pubblica il modello ONNX dentro un .tar.gz
    return percorso.is_file() and (percorso.suffix == ".onnx" or percorso.name.endswith(".tar.gz"))


def python_ambiente(radice: Path, windows: bool = os.name == "nt",
                    senza_console: bool = False) -> Path:
    cartella = radice / ".venv"
    if windows:
        return cartella / "Scripts" / ("pythonw.exe" if senza_console else "python.exe")
    return cartella / "bin" / "python"


def ambiente_da_usare(radice: Path, prefisso: str = sys.prefix, eseguibile: str = sys.executable,
                      windows: bool = os.name == "nt") -> Optional[Path]:
    # sul PC le librerie stanno nella .venv di 'vesta.py sviluppo': chi scrive
    # 'python vesta.py', persona o Claude, userebbe il Python di sistema senza librerie
    if compilato() or os.environ.get("VESTA_AMBIENTE_ATTIVO") == "1":
        return None
    python = python_ambiente(radice, windows, PureWindowsPath(eseguibile).name.lower() == "pythonw.exe")
    if not python.exists() or Path(prefisso).resolve() == (radice / ".venv").resolve():
        return None
    return python


def rilancia_in_ambiente(radice: Path, script: Path, argomenti: List[str]) -> Optional[int]:
    python = ambiente_da_usare(radice)
    if python is None:
        return None
    import signal
    import subprocess
    os.environ["VESTA_AMBIENTE_ATTIVO"] = "1"
    processo = subprocess.Popen([str(python), str(script), *argomenti])
    # Ctrl+C arriva anche al processo vero, che chiude da sé (finally, Supervisore):
    # subprocess.call lo ucciderebbe dopo un quarto di secondo. Va ignorato DOPO
    # Popen, perché un SIGINT ignorato si eredita e il figlio non si fermerebbe più
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, lambda *_: processo.terminate())
    return processo.wait()


def radice() -> Path:
    # nell'eseguibile _MEIPASS è la cartella dove PyInstaller ha messo i dati;
    # da sorgente è l'albero del repository, un piano sopra questo file
    base = getattr(sys, "_MEIPASS", None)
    return Path(base) if base else Path(__file__).resolve().parent.parent


def risorsa(relativo: str) -> Path:
    return radice() / relativo


def cartella_eseguibile() -> Path:
    # nell'eseguibile sys.executable È VESTA.exe, non l'interprete
    return (Path(sys.executable).resolve().parent if compilato()
            else Path(__file__).resolve().parent.parent)


def pesi_inclusi() -> Optional[Path]:
    if not compilato():
        return None
    cartella = risorsa(CARTELLA_PESI_INCLUSI)
    if not cartella.is_dir():
        return None
    for p in sorted(cartella.rglob("*.onnx")):
        if p.is_file():
            return p
    return None
