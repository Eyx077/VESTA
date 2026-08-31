#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/setup.py
Prepara la macchina: verifica cosa c'e', scarica i pesi, esporta in ONNX.

    python -m strumenti.setup                 verifica e basta
    python -m strumenti.setup --scarica       scarica i pesi ONNX
    python -m strumenti.setup --elenco        mostra i rilasci disponibili

Scarica solo l'ONNX: VESTA gira su onnxruntime e non ha piu' un backend
PyTorch, quindi i .pt non servono a niente su questa macchina. Il fine-tuning
si fa su Colab, che esporta gia' in ONNX.

I PESI
------
Vengono da Pyronear, associazione francese che gestisce una rete di telecamere
antincendio insieme ai vigili del fuoco (SDIS). Licenza Apache-2.0: si possono
usare, modificare e ridistribuire anche in un progetto come questo.

Sono addestrati su fumo ripreso da TORRI DI AVVISTAMENTO -- telecamera fissa,
pennacchio lontano, incendio nascente. E' esattamente il dominio di VESTA, ed
e' il motivo per cui non ha senso partire da dataset ripresi da drone.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod
from vesta.config import CARTELLA_PESI, PESI_DISPONIBILI, PESI_PREDEFINITI, Config


# =============================================================================
# VERIFICA
# =============================================================================

def verifica() -> dict:
    d = cfgmod.diagnostica()
    print("\n  AMBIENTE")
    print(f"    macchina         {d['macchina']}  ({d['sistema']})")
    print(f"    python           {d['python']}")
    print(f"    CPU / RAM        {d['cpu_nuclei']} nuclei · {d['ram_gb']} GB")
    print(f"    buffer analisi   {d['lato_analisi_consigliato']} px")

    print("\n  MODULI")
    for nome, versione in d["moduli"].items():
        print(f"    {nome:<16} {versione or '— assente'}")

    mancanti = []
    if not d["moduli"]["onnxruntime"]:
        mancanti.append("onnxruntime (pip install onnxruntime)")
    if not d["moduli"]["opencv"]:
        mancanti.append("opencv-python (pip install opencv-python)")
    if not d["moduli"]["fastapi"]:
        mancanti.append("fastapi e uvicorn (pip install fastapi uvicorn)")

    pesi = pesi_presenti()
    print(f"\n  PESI IN {CARTELLA_PESI}")
    if pesi:
        for p in pesi:
            print(f"    {p.relative_to(CARTELLA_PESI)}   ({p.stat().st_size/1e6:.1f} MB)")
    else:
        print("    nessuno — esegui:  python -m strumenti.setup --scarica")

    if mancanti:
        print("\n  MANCA:")
        for m in mancanti:
            print(f"    - {m}")
    else:
        print("\n  Tutto a posto." if pesi else "\n  Moduli a posto, mancano solo i pesi.")
    print()
    return d


def pesi_presenti() -> list:
    if not CARTELLA_PESI.exists():
        return []
    return [p for p in sorted(CARTELLA_PESI.glob("**/*"))
            if p.is_file() and (p.suffix in {".pt", ".onnx"} or p.name.endswith(".tar.gz"))]


# =============================================================================
# SCARICAMENTO
# =============================================================================

def scarica(nome_pesi: str = PESI_PREDEFINITI) -> list:
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        print("\n  Manca huggingface_hub.  pip install huggingface_hub\n")
        return []

    voce = PESI_DISPONIBILI.get(nome_pesi)
    if not voce:
        print(f"\n  Pesi '{nome_pesi}' sconosciuti. Disponibili: {', '.join(PESI_DISPONIBILI)}\n")
        return []

    destinazione = CARTELLA_PESI / nome_pesi
    destinazione.mkdir(parents=True, exist_ok=True)
    print(f"\n  Scarico '{nome_pesi}' da {voce['repo']}")
    print(f"  ({voce['nota']})\n")

    scaricati = []
    nome_file = voce["onnx"]
    try:
        print(f"    {nome_file} …", end="", flush=True)
        percorso = hf_hub_download(
            repo_id=voce["repo"], filename=nome_file, local_dir=str(destinazione)
        )
        dimensione = Path(percorso).stat().st_size / 1e6
        print(f" fatto ({dimensione:.1f} MB)")
        scaricati.append(Path(percorso))
    except Exception as exc:
        print(f" FALLITO: {exc}")

    if scaricati:
        config = Config.carica()
        config.pesi = nome_pesi
        config.salva()
        print(f"\n  Pesi pronti in {destinazione}")
        print(f"  Configurazione aggiornata: pesi = {nome_pesi}\n")
    return scaricati


# =============================================================================
# CLI
# =============================================================================

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Preparazione dell'ambiente per Project VESTA")
    p.add_argument("--scarica", action="store_true", help="scarica i pesi Pyronear")
    p.add_argument("--pesi", default=PESI_PREDEFINITI,
                   help=f"quale rilascio: {', '.join(PESI_DISPONIBILI)}")
    p.add_argument("--elenco", action="store_true", help="mostra i rilasci disponibili")
    args = p.parse_args(argv)

    cfgmod.prepara_cartelle()

    if args.elenco:
        print()
        for nome, v in PESI_DISPONIBILI.items():
            marca = " (predefinito)" if nome == PESI_PREDEFINITI else ""
            print(f"  {nome}{marca}\n    {v['repo']}\n    {v['nota']}\n")
        return 0

    verifica()
    if args.scarica:
        scarica(args.pesi)
        verifica()
    return 0


if __name__ == "__main__":
    sys.exit(main())
