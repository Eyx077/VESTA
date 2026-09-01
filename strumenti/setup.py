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
# FIgLib -- SEQUENZE DI INCENDI VERI
# =============================================================================
#
# FIgLib (Fire Ignition images Library) e' l'archivio di HPWREN / UC San Diego:
# 521 sequenze di incendi VERI ripresi da torri di avvistamento a telecamera
# FISSA, un fotogramma al minuto, 40 minuti prima e 40 dopo la comparsa del
# pennacchio. E' la stessa cadenza di VESTA e lo stesso identico problema.
#
# Serve a due cose che senza dati veri non si possono fare:
#   1. MISURARE dopo quanti minuti VESTA se ne accorge (il riferimento
#      pubblico e' SmokeyNet: 3,12 minuti medi su questo stesso archivio);
#   2. DIMOSTRARE il sistema a chi deve deciderne l'acquisto, senza avere
#      ancora una telecamera.
#
# Il nome del file porta l'istante di riferimento:
#     <timestamp>_<scarto_in_SECONDI_dalla_comparsa_del_pennacchio>.jpg
#     1591898161_-02400.jpg   ->  40 minuti PRIMA
#     1591900561_+00000.jpg   ->  comparsa del pennacchio
# Attenzione: lo scarto e' in SECONDI, non in fotogrammi.
#
# Il CDN ha la protezione anti-hotlink: senza l'intestazione Referer risponde
# 403 a qualunque richiesta, indice compreso.
#
# CONDIZIONE D'USO: il lavoro derivato deve citare https://www.hpwren.ucsd.edu/

FIGLIB_BASE = "https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/"
FIGLIB_CREDITO = "https://www.hpwren.ucsd.edu/"
FIGLIB_INTESTAZIONI = {
    "User-Agent": "Project-VESTA/3.0 (VAB C.M.; antincendio boschivo, volontariato)",
    "Referer": "https://www.hpwren.ucsd.edu/FIgLib/",
}

# Sequenze diurne con pennacchio ben visibile.
FIGLIB_CONSIGLIATE = [
    "20190610_FIRE_bh-w-mobo-c",
    "20170520_FIRE_lp-s-iqeye",
    "20160604_FIRE_rm-n-mobo-c",
]


def cartella_figlib() -> Path:
    return cfgmod.CARTELLA_DATI / "figlib"


def figlib_elenco(limite: int = 0) -> list:
    """Nomi delle sequenze disponibili, letti dall'indice del CDN."""
    import re
    import requests
    r = requests.get(FIGLIB_BASE + "index.html", headers=FIGLIB_INTESTAZIONI, timeout=30)
    r.raise_for_status()
    nomi = [n for n in re.findall(r"href=([^ >]+)/index\.html", r.text)
            if n not in ("Tar", ".", "..")]
    return nomi[:limite] if limite else nomi


def _scarica_file(url: str, destinazione: Path, etichetta: str) -> Path:
    """Con barra di avanzamento. Se il file c'e' gia', non lo riscarica."""
    import requests
    if destinazione.exists() and destinazione.stat().st_size > 0:
        print(f"    {etichetta}: archivio gia' presente")
        return destinazione
    parziale = destinazione.with_name(destinazione.name + ".parziale")
    with requests.get(url, headers=FIGLIB_INTESTAZIONI, timeout=60, stream=True) as r:
        r.raise_for_status()
        totale = int(r.headers.get("Content-Length", 0))
        fatto, ultimo_passo = 0, -1
        interattivo = bool(getattr(sys.stdout, "isatty", lambda: False)())
        with open(parziale, "wb") as f:
            for pezzo in r.iter_content(chunk_size=1 << 18):
                f.write(pezzo)
                fatto += len(pezzo)
                if not totale:
                    continue
                q = int(30 * fatto / totale)
                if q == ultimo_passo:
                    continue      # senza questo un log su file cresce di 60.000 righe
                ultimo_passo = q
                barra = "#" * q + "." * (30 - q)
                testa = "\r    " if interattivo else "    "
                coda = "" if interattivo else "\n"
                print(f"{testa}{etichetta}  [{barra}] "
                      f"{fatto/1e6:6.1f}/{totale/1e6:.1f} MB", end=coda, flush=True)
    if interattivo:
        print()
    parziale.replace(destinazione)
    return destinazione


def figlib_campione(quante: int) -> list:
    """
    Sceglie N sequenze distribuite su tutto l'elenco invece delle prime N.

    Le prime N sarebbero quasi tutte del 2016 e di poche telecamere: un
    benchmark fatto su quelle misura una manciata di postazioni, non il
    problema. Prendendole a passo costante lungo l'elenco -- che e' ordinato
    per data -- si attraversano nove anni, stagioni e telecamere diverse.

    Le tre consigliate ci sono sempre: sono quelle su cui e' stata presa la
    prima misura, e toglierle renderebbe incomparabili i numeri di prima.
    """
    nomi = figlib_elenco()
    scelte = [n for n in FIGLIB_CONSIGLIATE if n in nomi]
    restanti = [n for n in nomi if n not in scelte]
    mancanti = max(0, quante - len(scelte))
    if mancanti and restanti:
        passo = max(1, len(restanti) // mancanti)
        scelte += restanti[::passo][:mancanti]
    return scelte[:quante] if quante else scelte


def _appiattisci(radice: Path, nome: str) -> None:
    """
    Porta la cartella della sequenza al primo livello, da dovunque sia finita.

    Gli archivi FIgLib non hanno tutti la stessa forma. Quelli fino al 2023
    contengono direttamente <sequenza>/*.jpg; quelli piu' recenti la
    seppelliscono sotto Data/HPWREN-FIgLib/HPWREN-FIgLib-Data/<sequenza>/.
    Prima questo caso veniva riportato come "l'archivio non conteneva la
    cartella attesa": i fotogrammi erano stati scaricati e scompattati, e li
    dichiaravamo mancanti. Sei sequenze su trenta, tutte dal 2024 in poi --
    cioe' proprio le piu' utili, riprese con le telecamere di adesso.
    """
    destinazione = radice / nome
    if destinazione.exists() and any(destinazione.glob("*.jpg")):
        return
    trovata = next((p for p in radice.rglob(nome)
                    if p.is_dir() and p != destinazione and any(p.glob("*.jpg"))), None)
    if trovata is None:
        return
    trovata.rename(destinazione)
    # Le cartelle intermedie restano vuote: vanno via, o la prossima
    # rglob() le ritrova e la cartella dati si riempie di gusci.
    genitore = trovata.parent
    while genitore != radice and genitore.is_relative_to(radice):
        try:
            genitore.rmdir()
        except OSError:
            break
        genitore = genitore.parent


def figlib_scarica(sequenze=None, tieni_archivio: bool = False) -> list:
    """
    Scarica e scompatta in VESTA-dati/figlib/<sequenza>/: cartelle piatte di
    .jpg, che e' esattamente il formato che strumenti/collauda.py si aspetta.
    """
    import tarfile
    sequenze = list(sequenze or FIGLIB_CONSIGLIATE)
    radice = cartella_figlib()
    radice.mkdir(parents=True, exist_ok=True)
    pronte = []

    print(f"\n  FIgLib -- HPWREN / UC San Diego ({FIGLIB_CREDITO})")
    print(f"  {len(sequenze)} sequenze in {radice}\n")

    for nome in sequenze:
        cartella = radice / nome
        gia = list(cartella.glob("*.jpg")) if cartella.exists() else []
        if gia:
            print(f"    {nome}: gia' pronta ({len(gia)} fotogrammi)")
            pronte.append(cartella)
            continue
        archivio = radice / f"{nome}.tgz"
        try:
            _scarica_file(f"{FIGLIB_BASE}Tar/{nome}.tgz", archivio, nome)
            with tarfile.open(archivio, "r:gz") as t:
                # filter="data" impedisce a un archivio di scrivere fuori
                # dalla propria cartella. Su Python < 3.12 non esiste.
                try:
                    t.extractall(radice, filter="data")
                except TypeError:
                    t.extractall(radice)
        except Exception as exc:
            print(f"    [!] {nome}: {type(exc).__name__}: {exc}")
            continue
        if not tieni_archivio:
            archivio.unlink(missing_ok=True)
        _appiattisci(radice, nome)
        n = len(list(cartella.glob("*.jpg"))) if cartella.exists() else 0
        if n:
            print(f"    {nome}: {n} fotogrammi pronti")
            pronte.append(cartella)
        else:
            print(f"    [!] {nome}: l'archivio non conteneva la cartella attesa")

    if pronte:
        (radice / "FONTE.txt").write_text(
            "Sequenze da FIgLib (Fire Ignition images Library),\n"
            "HPWREN -- High Performance Wireless Research and Education Network,\n"
            "University of California San Diego.\n\n"
            f"Fonte e credito obbligatorio: {FIGLIB_CREDITO}\n"
            "Ideato e mantenuto da Hans-Werner Braun.\n\n"
            "Nome dei file: <timestamp>_<scarto in secondi dalla comparsa del\n"
            "pennacchio>.jpg  ->  _+00000.jpg e' il fotogramma dell'ignizione.\n",
            encoding="utf-8")
        print(f"\n  Fatto. Credito dovuto a {FIGLIB_CREDITO} (vedi figlib/FONTE.txt)\n")
    return pronte


# =============================================================================
# CLI
# =============================================================================

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Preparazione dell'ambiente per Project VESTA")
    p.add_argument("--scarica", action="store_true", help="scarica i pesi Pyronear")
    p.add_argument("--pesi", default=PESI_PREDEFINITI,
                   help=f"quale rilascio: {', '.join(PESI_DISPONIBILI)}")
    p.add_argument("--elenco", action="store_true", help="mostra i rilasci disponibili")
    p.add_argument("--figlib", nargs="*", metavar="SEQUENZA",
                   help="scarica sequenze di incendi VERI da FIgLib (HPWREN/UCSD). "
                        "Senza argomenti scarica quelle consigliate.")
    p.add_argument("--figlib-elenco", action="store_true",
                   help="elenca le 521 sequenze FIgLib disponibili")
    p.add_argument("--figlib-quante", type=int, metavar="N",
                   help="scarica N sequenze distribuite su tutto l'archivio "
                        "(per il benchmark: circa 65 MB l'una)")
    p.add_argument("--tieni-archivio", action="store_true",
                   help="non cancellare i .tgz dopo averli scompattati")
    args = p.parse_args(argv)

    cfgmod.prepara_cartelle()

    if args.figlib_elenco:
        nomi = figlib_elenco()
        print()
        print(f"  {len(nomi)} sequenze disponibili su FIgLib ({FIGLIB_CREDITO}):")
        print()
        for nome in nomi:
            print(f"    {nome}")
        print()
        return 0

    if args.figlib_quante:
        nomi = figlib_campione(args.figlib_quante)
        print(f"\n  {len(nomi)} sequenze scelte a passo costante sull'archivio "
              f"(circa {len(nomi) * 65} MB in tutto).")
        figlib_scarica(nomi, tieni_archivio=args.tieni_archivio)
        return 0

    if args.figlib is not None:
        figlib_scarica(args.figlib or None, tieni_archivio=args.tieni_archivio)
        return 0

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
