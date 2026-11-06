#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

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


def nome_mutex() -> str:
    # da sorgente un altro nome, così si apre anche con la VESTA installata aperta
    return "Global\\VESTA-Sorveglianza" if compilato() else "Global\\VESTA-Sviluppo"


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
