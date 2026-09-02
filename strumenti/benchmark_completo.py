#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/benchmark_completo.py
La baseline: tutte le sequenze in un colpo, una tabella, un file da confrontare.

    python vesta.py benchmark                      tutte le sequenze in figlib/
    python vesta.py benchmark --csv base.csv       salva la baseline
    python vesta.py benchmark --confronta base.csv dice se sei peggiorato

PERCHE' NON BASTA 'collauda'
----------------------------
'collauda' misura UNA sequenza e stampa un verdetto a parole. Serve per capire
cosa succede su un incendio. Ma tre sequenze non sono una misura: il nostro
ritardo medio di 5,7 minuti nasce da 2, 4 e 11, e con tre numeri cosi' sparsi
la media non dice quasi niente. Per decidere se una modifica al codice migliora
o peggiora VESTA servono decine di sequenze e un confronto numerico, non un
aggettivo.

DA DOVE ESCONO LE ORE DI NEGATIVO
---------------------------------
Ogni sequenza FIgLib comincia 40 minuti PRIMA dell'ignizione. Quei 40 minuti
sono negativo vero: stessa telecamera, stessa luce, stesso giorno, e nessun
incendio. Un'allerta li' dentro e' un falso allarme, ed e' esattamente quello
che 'allerte_premature' conta gia' in collauda.misura().

Quindi: 30 sequenze = 20 ore di negativo, non 100. Per 100 ore servono circa
150 sequenze. E' un vincolo del materiale, non una scelta.

IL CONFRONTO E' LA PARTE CHE CONTA
----------------------------------
La regola del progetto e' 'ogni modifica -> prove + benchmark; se i numeri
peggiorano, annulla'. --confronta la applica: rimette a fianco le stesse
sequenze prima e dopo, e dice quali sono peggiorate, di quanto, e se il totale
regge. Senza questo, 'benchmark' sarebbe solo una tabella piu' lunga.
"""

from __future__ import annotations

import argparse
import csv
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod

# Colonne del CSV. L'ordine e' quello, e non cambia: un file di baseline
# scritto oggi deve restare leggibile da una versione futura dello strumento.
COLONNE = [
    "sequenza", "fotogrammi", "ignizione", "rilevato", "ritardo_minuti",
    "allerte_premature", "minuti_negativi", "minuti_allerta", "secondi_calcolo",
]

# Ogni processo figlio si costruisce il rilevatore una volta sola e se lo
# tiene: caricare il modello ONNX costa piu' che rigiocare una sequenza.
_RILEVATORE = None
_CONFIG = None


def _avvia_processo(thread: int) -> None:
    global _RILEVATORE, _CONFIG
    from vesta.config import Config
    from vesta.motore import percorso_pesi_configurati
    from vesta.rilevatori import RilevatoreONNX, costruisci_rilevatore
    from vesta.temporale import RilevatoreATile

    cfgmod.prepara_cartelle()
    _CONFIG = Config.carica()
    percorso = percorso_pesi_configurati(_CONFIG)
    base = costruisci_rilevatore(_CONFIG, percorso)
    # Con piu' processi in parallelo, lasciare a ONNX tutti i core significa
    # 6 processi che se ne contendono 12: piu' lento del sequenziale. Un
    # numero fisso di thread per processo e' l'unico modo di non litigare.
    if isinstance(base, RilevatoreONNX):
        base.thread = thread
    base.carica()
    _RILEVATORE = RilevatoreATile(base, lato=_CONFIG.tile_lato) if _CONFIG.tiling else base


def _una_sequenza(cartella: str) -> dict:
    """Gira nel processo figlio. Ritorna una riga della tabella."""
    from strumenti.collauda import ignizione_dal_nome, misura, rigioca

    percorso = Path(cartella)
    inizio = time.monotonic()
    try:
        ignizione = ignizione_dal_nome(percorso)
        esiti = rigioca(percorso, _RILEVATORE, _CONFIG)
        m = misura(esiti, ignizione)
    except Exception as exc:                      # una sequenza rotta non ferma le altre
        return {"sequenza": percorso.name, "errore": f"{type(exc).__name__}: {exc}"}

    riga = {
        "sequenza": percorso.name,
        "fotogrammi": m["fotogrammi"],
        "ignizione": ignizione if ignizione is not None else "",
        "secondi_calcolo": round(time.monotonic() - inizio, 1),
        "minuti_allerta": " ".join(str(x) for x in m["minuti_allerta"][:12]),
    }
    if ignizione is None:
        # Nessuna convenzione FIgLib nel nome: la sequenza vale solo come
        # negativo, e va detto invece di inventarsi un'ignizione.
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


def esegui(cartelle: List[Path], processi: int, thread: int) -> List[dict]:
    from concurrent.futures import ProcessPoolExecutor

    righe: List[dict] = []
    totale = len(cartelle)
    if processi <= 1:
        _avvia_processo(thread)
        for i, c in enumerate(cartelle, 1):
            r = _una_sequenza(str(c))
            righe.append(r)
            _riga_a_video(i, totale, r)
        return righe

    with ProcessPoolExecutor(max_workers=processi, initializer=_avvia_processo,
                             initargs=(thread,)) as pool:
        for i, r in enumerate(pool.map(_una_sequenza, [str(c) for c in cartelle]), 1):
            righe.append(r)
            _riga_a_video(i, totale, r)
    return righe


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


def scrivi_csv(righe: List[dict], percorso: Path) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    with open(percorso, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNE + ["errore"], extrasaction="ignore")
        w.writeheader()
        for r in righe:
            w.writerow(r)
    print(f"\n  tabella in {percorso}")


def leggi_csv(percorso: Path) -> Dict[str, dict]:
    with open(percorso, newline="", encoding="utf-8") as f:
        return {r["sequenza"]: r for r in csv.DictReader(f)}


def confronta(righe: List[dict], baseline: Dict[str, dict]) -> int:
    """
    Rimette a fianco le stesse sequenze prima e dopo. Ritorna il numero di
    peggioramenti: zero vuol dire che la modifica si puo' tenere.
    """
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
        # Perdere del tutto un incendio che prima si vedeva e' il peggio che
        # possa capitare, e non e' un ritardo piu' grande: e' un'altra cosa.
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
    args = p.parse_args(argv)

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
    print(f"  fonte e credito obbligatorio: https://www.hpwren.ucsd.edu/\n")

    inizio = time.monotonic()
    righe = esegui(cartelle, processi, args.thread)
    print(f"\n  finito in {round((time.monotonic() - inizio) / 60.0, 1)} minuti reali")

    riassunto = riassumi(righe)
    stampa_riassunto(riassunto)

    if args.csv:
        scrivi_csv(righe, Path(args.csv))

    peggioramenti = 0
    if args.confronta:
        peggioramenti = confronta(righe, leggi_csv(Path(args.confronta)))
    # Uscita diversa da zero se sei peggiorato: cosi' si puo' usare in uno
    # script o in una GitHub Action senza dover leggere la tabella a occhio.
    return 2 if peggioramenti else 0


if __name__ == "__main__":
    raise SystemExit(main())
