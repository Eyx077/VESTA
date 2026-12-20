# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod
from vesta.config import CARTELLA_PESI, PESI_DISPONIBILI, PESI_PREDEFINITI, Config
from vesta.percorsi import file_di_pesi


def stampa_ambiente() -> dict:
    d = cfgmod.diagnostica()
    print("\n  AMBIENTE")
    print(f"    computer           {d['computer']}  ({d['sistema']})")
    print(f"    python             {d['python']}")
    print(f"    CPU / RAM          {d['cpu_core']} core · {d['ram_gb']} GB")
    print(f"    larghezza analisi  {d['larghezza_analisi_consigliata']} px")

    print("\n  MODULI")
    for nome, versione in d["moduli"].items():
        print(f"    {nome:<18} {versione or 'assente'}")

    mancanti = []
    if not d["moduli"]["onnxruntime"]:
        mancanti.append("onnxruntime (pip install onnxruntime)")
    if not d["moduli"]["opencv"]:
        mancanti.append("opencv-python (pip install opencv-python)")
    if not d["moduli"]["PySide6"]:
        mancanti.append("PySide6 (pip install PySide6)")
    # senza requests VESTA rileva e non avvisa: è un modulo mancante come gli
    # altri, non un dettaglio da stampare e basta
    if not d["moduli"]["requests"]:
        mancanti.append("requests (pip install requests)")

    # quali pesi verrebbero caricati davvero: l'elenco dei file qui sotto non lo
    # dice, e con pesi_personalizzati fuori da VESTA-dati direbbe "nessuno" mentre
    # il rilevatore è reale
    print(f"\n  MODELLO IN USO\n    "
          f"{d.get('pesi') or 'nessuno: verrebbe usato il rilevatore simulato'}")
    if d.get("accesso_automatico"):
        print(f"\n  ACCESSO AUTOMATICO A WINDOWS\n    {d['accesso_automatico']}")

    pesi = pesi_scaricati()
    print(f"\n  PESI SCARICATI IN {CARTELLA_PESI}")
    if pesi:
        for p in pesi:
            print(f"    {p.relative_to(CARTELLA_PESI)}   ({p.stat().st_size/1e6:.1f} MB)")
    else:
        print("    nessuno; eseguire:  python vesta.py scarica --pesi")

    if mancanti:
        print("\n  MODULI MANCANTI:")
        for m in mancanti:
            print(f"    - {m}")
    else:
        print("\n  Ambiente completo." if pesi else "\n  Moduli presenti, pesi mancanti.")
    print()
    return d


def pesi_scaricati() -> list:
    if not CARTELLA_PESI.exists():
        return []
    return [p for p in sorted(CARTELLA_PESI.glob("**/*"))
            if file_di_pesi(p) or (p.is_file() and p.suffix == ".pt")]


def verifica_sha256(percorso: Path, atteso: Optional[str]) -> Optional[str]:
    if not atteso:
        return None
    import hashlib
    digest = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            digest.update(blocco)
    if digest.hexdigest() != atteso:
        return (f"il file scaricato non è quello atteso (sha256 {digest.hexdigest()[:12]}…, "
                f"atteso {atteso[:12]}…): eliminato")
    return None


def scarica_pesi(nome_pesi: str = PESI_PREDEFINITI) -> list:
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
            repo_id=voce["repo"], filename=nome_file, local_dir=str(destinazione),
            revision=voce.get("revisione"),
        )
        errore = verifica_sha256(Path(percorso), voce.get("sha256"))
        if errore:
            Path(percorso).unlink(missing_ok=True)
            raise ValueError(errore)
        dimensione = Path(percorso).stat().st_size / 1e6
        print(f" completato ({dimensione:.1f} MB)")
        scaricati.append(Path(percorso))
    except Exception as exc:
        print(f" NON RIUSCITO: {exc}")

    if scaricati:
        config = Config.carica()
        config.pesi = nome_pesi
        config.salva()
        print(f"\n  Pesi salvati in {destinazione}")
        print(f"  Configurazione aggiornata: pesi = {nome_pesi}\n")
    return scaricati


FIGLIB_BASE = "https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/"
FIGLIB_CREDITO = "https://www.hpwren.ucsd.edu/"
FIGLIB_INTESTAZIONI = {
    "User-Agent": "Project-VESTA/3.0 (antincendio boschivo, volontariato)",
    "Referer": "https://www.hpwren.ucsd.edu/FIgLib/",
}

FIGLIB_CONSIGLIATE = [
    "20190610_FIRE_bh-w-mobo-c",
    "20170520_FIRE_lp-s-iqeye",
    "20160604_FIRE_rm-n-mobo-c",
]


def cartella_figlib() -> Path:
    return cfgmod.CARTELLA_DATI / "figlib"


def figlib_elenco(limite: int = 0) -> list:
    import re
    import requests
    r = requests.get(FIGLIB_BASE + "index.html", headers=FIGLIB_INTESTAZIONI, timeout=30)
    r.raise_for_status()
    nomi = [n for n in re.findall(r"href=([^ >]+)/index\.html", r.text)
            if n not in ("Tar", ".", "..")]
    return nomi[:limite] if limite else nomi


def _scarica_file(url: str, destinazione: Path, etichetta: str) -> Path:
    import requests
    if destinazione.exists() and destinazione.stat().st_size > 0:
        print(f"    {etichetta}: archivio già presente")
        return destinazione
    parziale = destinazione.with_name(destinazione.name + ".parziale")
    with requests.get(url, headers=FIGLIB_INTESTAZIONI, timeout=60, stream=True) as r:
        r.raise_for_status()
        totale = int(r.headers.get("Content-Length", 0))
        scaricato, ultimo_passo = 0, -1
        interattivo = bool(getattr(sys.stdout, "isatty", lambda: False)())
        with open(parziale, "wb") as f:
            for pezzo in r.iter_content(chunk_size=1 << 18):
                f.write(pezzo)
                scaricato += len(pezzo)
                if not totale:
                    continue
                q = int(30 * scaricato / totale)
                if q == ultimo_passo:
                    continue
                ultimo_passo = q
                barra = "#" * q + "." * (30 - q)
                inizio = "\r    " if interattivo else "    "
                fine = "" if interattivo else "\n"
                print(f"{inizio}{etichetta}  [{barra}] "
                      f"{scaricato/1e6:6.1f}/{totale/1e6:.1f} MB", end=fine, flush=True)
    if interattivo:
        print()
    parziale.replace(destinazione)
    return destinazione


def figlib_campione(numero: int) -> list:
    nomi = figlib_elenco()
    scelte = [n for n in FIGLIB_CONSIGLIATE if n in nomi]
    restanti = [n for n in nomi if n not in scelte]
    mancanti = max(0, numero - len(scelte))
    if mancanti and restanti:
        passo = max(1, len(restanti) // mancanti)
        scelte += restanti[::passo][:mancanti]
    return scelte[:numero] if numero else scelte


def _appiattisci(radice: Path, nome: str) -> None:
    destinazione = radice / nome
    if destinazione.exists() and any(destinazione.glob("*.jpg")):
        return
    trovata = next((p for p in radice.rglob(nome)
                    if p.is_dir() and p != destinazione and any(p.glob("*.jpg"))), None)
    if trovata is None:
        return
    trovata.rename(destinazione)
    genitore = trovata.parent
    while genitore != radice and genitore.is_relative_to(radice):
        try:
            genitore.rmdir()
        except OSError:
            break
        genitore = genitore.parent


def figlib_scarica(sequenze=None, conserva_archivi: bool = False) -> list:
    import tarfile
    sequenze = list(sequenze or FIGLIB_CONSIGLIATE)
    radice = cartella_figlib()
    radice.mkdir(parents=True, exist_ok=True)
    pronte = []

    print(f"\n  FIgLib, HPWREN / UC San Diego ({FIGLIB_CREDITO})")
    print(f"  {len(sequenze)} sequenze in {radice}\n")

    for nome in sequenze:
        cartella = radice / nome
        presenti = list(cartella.glob("*.jpg")) if cartella.exists() else []
        if presenti:
            print(f"    {nome}: già presente ({len(presenti)} fotogrammi)")
            pronte.append(cartella)
            continue
        archivio = radice / f"{nome}.tgz"
        try:
            _scarica_file(f"{FIGLIB_BASE}Tar/{nome}.tgz", archivio, nome)
            with tarfile.open(archivio, "r:gz") as t:
                try:
                    t.extractall(radice, filter="data")
                except TypeError:
                    t.extractall(radice)
        except Exception as exc:
            print(f"    [!] {nome}: {type(exc).__name__}: {exc}")
            continue
        if not conserva_archivi:
            archivio.unlink(missing_ok=True)
        _appiattisci(radice, nome)
        n = len(list(cartella.glob("*.jpg"))) if cartella.exists() else 0
        if n:
            print(f"    {nome}: {n} fotogrammi estratti")
            pronte.append(cartella)
        else:
            print(f"    [!] {nome}: l'archivio non conteneva la cartella attesa")

    if pronte:
        (radice / "FONTE.txt").write_text(
            "Sequenze da FIgLib (Fire Ignition images Library),\n"
            "HPWREN (High Performance Wireless Research and Education Network),\n"
            "University of California San Diego.\n\n"
            f"Fonte e credito obbligatorio: {FIGLIB_CREDITO}\n"
            "Ideato e mantenuto da Hans-Werner Braun.\n\n"
            "Nome dei file: <timestamp>_<scarto in secondi dalla comparsa del\n"
            "pennacchio>.jpg  ->  _+00000.jpg è il fotogramma dell'ignizione.\n",
            encoding="utf-8")
        print(f"\n  Download completato. Fonte da citare: {FIGLIB_CREDITO} (vedi figlib/FONTE.txt)\n")
    return pronte


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py scarica",
        description="Scarica i pesi del rilevatore e le sequenze FIgLib. "
                    "Senza opzioni mostra l'ambiente e i pesi presenti.")
    p.add_argument("--pesi", nargs="?", const=PESI_PREDEFINITI, metavar="RILASCIO",
                   help=f"scarica i pesi Pyronear (predefinito: {PESI_PREDEFINITI}; "
                        f"disponibili: {', '.join(PESI_DISPONIBILI)})")
    p.add_argument("--elenco-pesi", action="store_true", help="elenca i rilasci dei pesi")
    p.add_argument("--figlib", nargs="*", metavar="SEQUENZA",
                   help="scarica sequenze di incendi reali da FIgLib (HPWREN/UCSD). "
                        "Senza argomenti scarica quelle consigliate.")
    p.add_argument("--figlib-elenco", action="store_true",
                   help="elenca le 521 sequenze FIgLib disponibili")
    p.add_argument("--figlib-campione", type=int, metavar="N",
                   help="scarica N sequenze distribuite su tutto l'archivio "
                        "(per il benchmark: circa 65 MB l'una)")
    p.add_argument("--conserva-archivi", action="store_true",
                   help="conserva i .tgz dopo l'estrazione")
    args = p.parse_args(argv)

    cfgmod.crea_cartelle()

    if args.figlib_elenco:
        nomi = figlib_elenco()
        print()
        print(f"  {len(nomi)} sequenze disponibili su FIgLib ({FIGLIB_CREDITO}):")
        print()
        for nome in nomi:
            print(f"    {nome}")
        print()
        return 0

    if args.figlib_campione:
        nomi = figlib_campione(args.figlib_campione)
        print(f"\n  {len(nomi)} sequenze scelte a intervallo costante sull'archivio "
              f"(circa {len(nomi) * 65} MB in tutto).")
        figlib_scarica(nomi, conserva_archivi=args.conserva_archivi)
        return 0

    if args.figlib is not None:
        figlib_scarica(args.figlib or None, conserva_archivi=args.conserva_archivi)
        return 0

    if args.elenco_pesi:
        print()
        for nome, v in PESI_DISPONIBILI.items():
            predefinito = " (predefinito)" if nome == PESI_PREDEFINITI else ""
            print(f"  {nome}{predefinito}\n    {v['repo']}\n    {v['nota']}\n")
        return 0

    stampa_ambiente()
    if args.pesi:
        scaricati = scarica_pesi(args.pesi)
        stampa_ambiente()
        if not scaricati:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
