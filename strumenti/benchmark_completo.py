#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod

COLONNE = [
    "sequenza", "fotogrammi", "ignizione", "rilevato", "ritardo_minuti",
    "allerte_premature", "scartati_fermo", "scartati_da_B", "confermati",
    "minuti_negativi", "minuti_allerta", "secondi_calcolo",
]

# una misura senza i parametri che l'hanno prodotta non e' confrontabile con
# nessun'altra: due CSV con ritardi diversi possono essere lo stesso codice con
# una K diversa. Sono le chiavi che cambiano l'esito, non tutta la Config
PARAMETRI_DECISIVI = (
    "soglia_modello_a", "persistenza_k", "persistenza_n", "soglia_verifica_b",
    "scadenza_verifica_b", "tiling", "tile_lato", "imgsz", "conf_rilevatore",
    "iou", "intervallo_sec", "pesi", "pesi_personali",
)

_RILEVATORE = None
_CONFIG = None


def parametri(config) -> dict:
    fuori = {c: getattr(config, c) for c in PARAMETRI_DECISIVI if hasattr(config, c)}
    # lato_analisi a 0 lo sceglie la RAM della macchina, e il lato cambia quanti
    # incendi B conferma: va scritto quello usato davvero, non lo 0 della config
    fuori["lato_analisi"] = config.lato_analisi_effettivo()
    return fuori


def _converti(esempio, testo: str):
    # bool prima di int: bool e' sottoclasse di int e bool("0") e' True,
    # quindi --imposta tiling=0 accenderebbe il tiling invece di spegnerlo
    if isinstance(esempio, bool):
        return testo.strip().lower() in ("1", "si", "true", "vero", "acceso")
    return type(esempio)(testo)


def costruisci_config(predefinita: bool, imposta=()):
    from vesta.config import Config
    config = Config() if predefinita else Config.carica()
    for chiave, testo in imposta:
        if not hasattr(config, chiave):
            raise SystemExit(f"  --imposta: '{chiave}' non e' un campo di Config")
        setattr(config, chiave, _converti(getattr(config, chiave), testo))
    return config


def _avvia_processo(thread: int, predefinita: bool = False, imposta=()) -> None:
    global _RILEVATORE, _CONFIG
    from vesta.motore import percorso_pesi_configurati
    from vesta.rilevatori import RilevatoreONNX, costruisci_rilevatore
    from vesta.temporale import RilevatoreATile

    cfgmod.prepara_cartelle()
    _CONFIG = costruisci_config(predefinita, imposta)
    percorso = percorso_pesi_configurati(_CONFIG)
    base = costruisci_rilevatore(_CONFIG, percorso)
    if isinstance(base, RilevatoreONNX):
        # thread ONNX fissi per processo, altrimenti i pool si contendono i core
        base.thread = thread
    base.carica()
    _RILEVATORE = RilevatoreATile(base, lato=_CONFIG.tile_lato) if _CONFIG.tiling else base


def _una_sequenza(cartella: str) -> dict:
    from strumenti.collauda import ignizione_dal_nome, misura, rigioca

    percorso = Path(cartella)
    inizio = time.monotonic()
    try:
        ignizione = ignizione_dal_nome(percorso)
        esiti = rigioca(percorso, _RILEVATORE, _CONFIG)
        m = misura(esiti, ignizione)
    except Exception as exc:
        return {"sequenza": percorso.name, "errore": f"{type(exc).__name__}: {exc}"}

    riga = {
        "sequenza": percorso.name,
        "fotogrammi": m["fotogrammi"],
        "scartati_fermo": m["scartati_fermo"],
        "scartati_da_B": m["scartati_da_B"],
        "confermati": m["confermati"],
        "ignizione": ignizione if ignizione is not None else "",
        "secondi_calcolo": round(time.monotonic() - inizio, 1),
        "minuti_allerta": " ".join(str(x) for x in m["minuti_allerta"][:12]),
    }
    if ignizione is None:
        riga.update(rilevato="", ritardo_minuti="", allerte_premature=m["allerte"],
                    minuti_negativi=m["fotogrammi"])
    else:
        riga.update(rilevato=int(bool(m["rilevato"])),
                    ritardo_minuti="" if m["ritardo_minuti"] is None else m["ritardo_minuti"],
                    allerte_premature=m["allerte_premature"],
                    minuti_negativi=ignizione)
    return riga


def sequenze_disponibili(cartella: Path) -> List[Path]:
    if not cartella.exists():
        return []
    return sorted(p for p in cartella.iterdir()
                  if p.is_dir() and any(q.suffix.lower() in {".jpg", ".jpeg", ".png"}
                                        for q in p.iterdir()))


def esegui(cartelle: List[Path], processi: int, thread: int,
           predefinita: bool = False, imposta=(),
           annota=None) -> List[dict]:
    from concurrent.futures import ProcessPoolExecutor

    righe: List[dict] = []
    totale = len(cartelle)

    def _incassa(i, r):
        righe.append(r)
        _riga_a_video(i, totale, r)
        if annota is not None:
            annota(r)

    if processi <= 1:
        _avvia_processo(thread, predefinita, imposta)
        for i, c in enumerate(cartelle, 1):
            _incassa(i, _una_sequenza(str(c)))
        return righe

    with ProcessPoolExecutor(max_workers=processi, initializer=_avvia_processo,
                             initargs=(thread, predefinita, imposta)) as pool:
        for i, r in enumerate(pool.map(_una_sequenza, [str(c) for c in cartelle]), 1):
            _incassa(i, r)
    return righe


class ScrittoreProgressivo:
    # due ore di calcolo sono morte con la sessione perche' il CSV si scriveva
    # solo alla fine: adesso ogni sequenza finita e' gia' su disco
    def __init__(self, percorso: Path, param: Optional[dict]) -> None:
        self.percorso = percorso
        percorso.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(percorso, "w", newline="", encoding="utf-8")
        self._csv = csv.DictWriter(self._file, fieldnames=COLONNE + ["errore"],
                                   extrasaction="ignore")
        self._csv.writeheader()
        self._file.flush()
        if param is not None:
            percorso_parametri(percorso).write_text(
                json.dumps(param, indent=2, ensure_ascii=False), encoding="utf-8")

    def __call__(self, riga: dict) -> None:
        self._csv.writerow(riga)
        self._file.flush()

    def chiudi(self) -> None:
        self._file.close()


def _riga_a_video(i: int, totale: int, r: dict) -> None:
    if r.get("errore"):
        print(f"  [{i:>3}/{totale}] {r['sequenza']:<34} ERRORE {r['errore']}")
        return
    ritardo = r["ritardo_minuti"]
    if r["ignizione"] == "":
        esito = "solo negativo"
    elif ritardo == "":
        esito = "NON RILEVATO"
    else:
        esito = f"{ritardo:>2} min"
    premature = r["allerte_premature"]
    coda = f"  premature {premature}" if premature not in ("", 0) else ""
    if r.get("scartati_fermo"):
        coda += f"  fermo {r['scartati_fermo']}"
    if r.get("scartati_da_B"):
        coda += f"  B {r['scartati_da_B']}"
    print(f"  [{i:>3}/{totale}] {r['sequenza']:<34} {esito:>13}{coda}"
          f"   ({r['secondi_calcolo']}s)")


def riassumi(righe: List[dict]) -> dict:
    buone = [r for r in righe if not r.get("errore")]
    con_ignizione = [r for r in buone if r["ignizione"] != ""]
    ritardi = [int(r["ritardo_minuti"]) for r in con_ignizione if r["ritardo_minuti"] != ""]
    minuti_negativi = sum(int(r["minuti_negativi"]) for r in buone if r["minuti_negativi"] != "")
    premature = sum(int(r["allerte_premature"]) for r in buone if r["allerte_premature"] != "")
    giorni = minuti_negativi / 1440.0
    return {
        "sequenze": len(buone),
        "errori": len(righe) - len(buone),
        "con_ignizione": len(con_ignizione),
        "rilevati": len(ritardi),
        "non_rilevati": len(con_ignizione) - len(ritardi),
        "ritardo_medio": round(statistics.mean(ritardi), 2) if ritardi else None,
        "ritardo_mediano": round(statistics.median(ritardi), 1) if ritardi else None,
        "ritardo_min": min(ritardi) if ritardi else None,
        "ritardo_max": max(ritardi) if ritardi else None,
        "ore_negativo": round(minuti_negativi / 60.0, 1),
        "allerte_premature": premature,
        "falsi_al_giorno": round(premature / giorni, 2) if giorni else None,
        "secondi_calcolo": round(sum(float(r["secondi_calcolo"]) for r in buone), 1),
    }


def stampa_riassunto(s: dict) -> None:
    print("\n  RIASSUNTO")
    print(f"    sequenze                {s['sequenze']}"
          + (f"  ({s['errori']} con errore)" if s["errori"] else ""))
    print(f"    con ignizione nota      {s['con_ignizione']}")
    print(f"    rilevati                {s['rilevati']} su {s['con_ignizione']}"
          + (f"   -- {s['non_rilevati']} MANCATI" if s["non_rilevati"] else ""))
    if s["ritardo_medio"] is not None:
        print(f"    ritardo medio           {s['ritardo_medio']} min"
              f"   (mediano {s['ritardo_mediano']}, da {s['ritardo_min']} a {s['ritardo_max']})")
        print(f"                            riferimento SmokeyNet su FIgLib: 3,12 min")
    print(f"    ore di negativo         {s['ore_negativo']} h"
          f"   (i 40 minuti prima dell'ignizione di ogni sequenza)")
    print(f"    allerte premature       {s['allerte_premature']}")
    if s["falsi_al_giorno"] is not None:
        print(f"    falsi per telecamera-giorno   {s['falsi_al_giorno']}"
              f"   (obiettivo: sotto 1)")
    print(f"\n    tempo di calcolo        {s['secondi_calcolo']} s sommati sui processi")


def percorso_parametri(csv_: Path) -> Path:
    return csv_.with_suffix(".parametri.json")


def leggi_csv(percorso: Path) -> Dict[str, dict]:
    with open(percorso, newline="", encoding="utf-8") as f:
        return {r["sequenza"]: r for r in csv.DictReader(f)}


def leggi_parametri(csv_: Path) -> Optional[dict]:
    f = percorso_parametri(csv_)
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def avvisa_parametri_diversi(baseline_csv: Path, adesso: dict) -> None:
    prima = leggi_parametri(baseline_csv)
    if prima is None:
        print(f"\n  ATTENZIONE: {percorso_parametri(baseline_csv).name} non c'e'.")
        print("    Non si sa con quali parametri sia stata misurata questa baseline,")
        print("    quindi il confronto qui sotto puo' non voler dire niente.")
        return
    diverse = [(c, prima.get(c), adesso.get(c)) for c in sorted(set(prima) | set(adesso))
               if prima.get(c) != adesso.get(c)]
    if not diverse:
        return
    print("\n  ATTENZIONE: la baseline e' stata misurata con altri parametri.")
    for c, vecchio, nuovo in diverse:
        print(f"    {c:<22} baseline {vecchio}   adesso {nuovo}")
    print("    Il confronto qui sotto misura anche questa differenza, non solo il codice.")


def confronta(righe: List[dict], baseline: Dict[str, dict]) -> int:
    comuni = [r for r in righe if not r.get("errore") and r["sequenza"] in baseline]
    if not comuni:
        print("\n  Nessuna sequenza in comune con la baseline: confronto impossibile.")
        return 0

    def _num(v):
        return None if v in ("", None) else int(v)

    peggiorate, migliorate = [], []
    for r in comuni:
        b = baseline[r["sequenza"]]
        prima, dopo = _num(b.get("ritardo_minuti")), _num(r.get("ritardo_minuti"))
        if prima is not None and dopo is None:
            peggiorate.append((r["sequenza"], f"{prima} min -> MAI RILEVATO"))
        elif prima is None and dopo is not None:
            migliorate.append((r["sequenza"], f"MAI RILEVATO -> {dopo} min"))
        elif prima is not None and dopo is not None and dopo != prima:
            (peggiorate if dopo > prima else migliorate).append(
                (r["sequenza"], f"{prima} -> {dopo} min"))
        pb, pd = _num(b.get("allerte_premature")), _num(r.get("allerte_premature"))
        if pb is not None and pd is not None and pd > pb:
            peggiorate.append((r["sequenza"], f"falsi allarmi {pb} -> {pd}"))

    print(f"\n  CONFRONTO CON LA BASELINE ({len(comuni)} sequenze in comune)")
    for nome, che in migliorate:
        print(f"    meglio   {nome:<34} {che}")
    for nome, che in peggiorate:
        print(f"    PEGGIO   {nome:<34} {che}")
    if not migliorate and not peggiorate:
        print("    nessuna differenza su nessuna sequenza")
    print()
    if peggiorate:
        print(f"  {len(peggiorate)} peggioramenti: la regola del progetto dice di "
              f"annullare la modifica.\n")
    else:
        print("  Nessun peggioramento: la modifica si puo' tenere.\n")
    return len(peggiorate)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="Rigioca tutte le sequenze FIgLib e produce la tabella di riferimento")
    p.add_argument("--cartella", help="dove stanno le sequenze (default: VESTA-dati/figlib)")
    p.add_argument("--csv", metavar="FILE", help="dove scrivere la tabella")
    p.add_argument("--confronta", metavar="FILE", help="baseline con cui confrontare")
    p.add_argument("--processi", type=int, default=0,
                   help="quante sequenze in parallelo (default: meta' dei core)")
    p.add_argument("--thread", type=int, default=2,
                   help="thread ONNX per processo (default 2)")
    p.add_argument("--quante", type=int, default=0, help="fermati dopo N sequenze")
    p.add_argument("--predefinita", action="store_true",
                   help="ignora config.json e misura con i valori di fabbrica")
    p.add_argument("--imposta", metavar="CHIAVE=VALORE", action="append", default=[],
                   help="forza un parametro solo per questa misura (ripetibile)")
    args = p.parse_args(argv)
    imposta = tuple(tuple(v.split("=", 1)) for v in args.imposta)
    for coppia in imposta:
        if len(coppia) != 2:
            print(f"\n  --imposta vuole CHIAVE=VALORE, non '{coppia[0]}'\n")
            return 1

    cfgmod.prepara_cartelle()
    cartella = Path(args.cartella) if args.cartella else cfgmod.CARTELLA_DATI / "figlib"
    cartelle = sequenze_disponibili(cartella)
    if not cartelle:
        print(f"\n  Nessuna sequenza in {cartella}.")
        print("  Scaricale con:  python vesta.py dati --figlib\n")
        return 1
    if args.quante:
        cartelle = cartelle[:args.quante]

    processi = args.processi or max(1, min(len(cartelle), (os.cpu_count() or 2) // 2))
    print(f"\n  BENCHMARK -- {len(cartelle)} sequenze, {processi} in parallelo, "
          f"{args.thread} thread ciascuna")
    print(f"  sequenze da {cartella}")
    print(f"  fonte e credito obbligatorio: https://www.hpwren.ucsd.edu/")

    param = parametri(costruisci_config(args.predefinita, imposta))
    print(f"\n  parametri {'di fabbrica' if args.predefinita else 'di config.json'}"
          f"{', con forzature' if imposta else ''}:")
    for chiave, valore in param.items():
        print(f"    {chiave:<22} {valore}")
    print()

    scrittore = ScrittoreProgressivo(Path(args.csv), param) if args.csv else None
    inizio = time.monotonic()
    try:
        righe = esegui(cartelle, processi, args.thread, args.predefinita, imposta,
                       annota=scrittore)
    finally:
        if scrittore is not None:
            scrittore.chiudi()
            print(f"\n  tabella in {scrittore.percorso}")
            print(f"  parametri in {percorso_parametri(scrittore.percorso)}")
    print(f"\n  finito in {round((time.monotonic() - inizio) / 60.0, 1)} minuti reali")

    riassunto = riassumi(righe)
    stampa_riassunto(riassunto)

    peggioramenti = 0
    if args.confronta:
        avvisa_parametri_diversi(Path(args.confronta), param)
        peggioramenti = confronta(righe, leggi_csv(Path(args.confronta)))
    return 2 if peggioramenti else 0


if __name__ == "__main__":
    raise SystemExit(main())
