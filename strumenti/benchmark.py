# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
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

from strumenti.statistica import (intervallo_wilson, limite_superiore_poisson,
                                  mcnemar_esatto)
from vesta import config as cfgmod

COLONNE = [
    "sequenza", "fotogrammi", "ignizione", "rilevato", "ritardo_minuti",
    "allerte_premature", "scartati_fermo", "scartati_verifica", "confermati",
    "minuti_negativi", "minuti_allerta", "secondi_calcolo",
    "ritardo_criterio_luminosita", "premature_criterio_luminosita",
]

# una misura senza i parametri che l'hanno prodotta non è confrontabile con
# nessun'altra: due CSV con ritardi diversi possono essere lo stesso codice con
# una K diversa. Sono le chiavi che cambiano l'esito, non tutta la Config
PARAMETRI_MISURA = (
    "soglia_rilevamento", "persistenza_k", "persistenza_n", "soglia_verifica",
    "scadenza_verifica", "modo_verifica",
    "analisi_a_tasselli", "lato_tassello", "risoluzione_inferenza", "soglia_inferenza",
    "soglia_iou", "intervallo_secondi", "pesi", "pesi_personalizzati",
)

_RILEVATORE = None
_CONFIG = None
_CACHE_CARTELLA = None
_CACHE_SCRITTURA = False
_IMPRONTA = None


def parametri(config) -> dict:
    fuori = {c: getattr(config, c) for c in PARAMETRI_MISURA if hasattr(config, c)}
    # con larghezza_analisi a 0 il valore dipende dalla RAM della macchina, e la
    # larghezza cambia quanti incendi conferma la verifica temporale: va registrato
    # il valore effettivo, non lo 0 della config
    fuori["larghezza_analisi"] = config.larghezza_analisi_effettiva()
    fuori["allerte_sospese_al_buio"] = config.telecamere[0].allerte_sospese_al_buio
    # la riproduzione usa la prima telecamera: se ha valori propri, il file dei
    # parametri deve dire quelli e non i valori generali
    fuori["modo_verifica"] = config.modo_verifica_di(config.telecamere[0])
    fuori["intervallo_secondi"] = config.intervallo_di(config.telecamere[0])
    return fuori


def _converti(esempio, testo: str):
    # bool prima di int: bool è sottoclasse di int e bool("0") è True, quindi
    # --imposta analisi_a_tasselli=0 attiverebbe l'analisi invece di disattivarla
    if isinstance(esempio, bool):
        return testo.strip().lower() in ("1", "si", "sì", "true", "vero", "attivo")
    return type(esempio)(testo)


def costruisci_config(predefinita: bool, imposta=()):
    from vesta.config import Config
    config = Config() if predefinita else Config.carica()
    for chiave, testo in imposta:
        if not hasattr(config, chiave):
            raise SystemExit(f"  --imposta: '{chiave}' non è un campo di Config")
        setattr(config, chiave, _converti(getattr(config, chiave), testo))
    return config


def _inizializza_processo(thread: int, predefinita: bool = False, imposta=(),
                          cache_cartella=None, cache_scrittura: bool = False) -> None:
    global _RILEVATORE, _CONFIG, _CACHE_CARTELLA, _CACHE_SCRITTURA, _IMPRONTA
    from strumenti.cache_rilevatore import impronta
    from vesta.motore import percorso_pesi_configurati
    from vesta.rilevatori import RilevatoreONNX, costruisci_rilevatore
    from vesta.temporale import RilevatoreATasselli

    cfgmod.crea_cartelle()
    _CONFIG = costruisci_config(predefinita, imposta)
    percorso = percorso_pesi_configurati(_CONFIG)
    _CACHE_CARTELLA = Path(cache_cartella) if cache_cartella else None
    _CACHE_SCRITTURA = cache_scrittura
    _IMPRONTA = impronta(_CONFIG, percorso) if _CACHE_CARTELLA else None

    # riproducendo dalla registrazione la sessione ONNX non serve: è il caricamento
    # dei pesi piu' l'inferenza, cioe' quasi tutto il tempo di un benchmark
    if _CACHE_CARTELLA is not None and not cache_scrittura:
        _RILEVATORE = None
        return

    base = costruisci_rilevatore(_CONFIG, percorso)
    if isinstance(base, RilevatoreONNX):
        # thread ONNX fissi per processo, altrimenti i pool si contendono i core
        base.thread = thread
    base.carica()
    _RILEVATORE = RilevatoreATasselli(base, lato=_CONFIG.lato_tassello) if _CONFIG.analisi_a_tasselli else base


def _elabora_sequenza(cartella: str) -> dict:
    from strumenti.collauda import ignizione_dal_nome, misura, riproduci

    percorso = Path(cartella)
    inizio = time.monotonic()
    cache = None
    try:
        if _CACHE_CARTELLA is not None:
            from strumenti.cache_rilevatore import apri
            cache = apri(_CACHE_CARTELLA, percorso.name, _IMPRONTA, _CACHE_SCRITTURA)
        ignizione = ignizione_dal_nome(percorso)
        esiti = riproduci(percorso, _RILEVATORE, _CONFIG, cache=cache)
        m = misura(esiti, ignizione)
        # solo dopo una sequenza completa: una registrazione parziale verrebbe
        # riletta come valida e la misura successiva si fermerebbe a meta'
        if cache is not None:
            cache.chiudi()
    except Exception as errore:
        return {"sequenza": percorso.name, "errore": f"{type(errore).__name__}: {errore}"}

    riga = {
        "sequenza": percorso.name,
        "fotogrammi": m["fotogrammi"],
        "scartati_fermo": m["scartati_fermo"],
        "scartati_verifica": m["scartati_verifica"],
        "confermati": m["confermati"],
        "ignizione": ignizione if ignizione is not None else "",
        "secondi_calcolo": round(time.monotonic() - inizio, 1),
        "minuti_allerta": " ".join(str(x) for x in m["minuti_allerta"][:12]),
        "premature_criterio_luminosita": m["premature_criterio_luminosita"],
        "ritardo_criterio_luminosita": "" if m.get("ritardo_criterio_luminosita") is None
                                       else m["ritardo_criterio_luminosita"],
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
           alla_riga=None, cache_cartella=None, cache_scrittura: bool = False) -> List[dict]:
    from concurrent.futures import ProcessPoolExecutor

    righe: List[dict] = []
    totale = len(cartelle)

    def _registra_riga(i, r):
        righe.append(r)
        _stampa_riga(i, totale, r)
        if alla_riga is not None:
            alla_riga(r)

    argomenti = (thread, predefinita, imposta,
                 str(cache_cartella) if cache_cartella else None, cache_scrittura)

    if processi <= 1:
        _inizializza_processo(*argomenti)
        for i, c in enumerate(cartelle, 1):
            _registra_riga(i, _elabora_sequenza(str(c)))
        return righe

    with ProcessPoolExecutor(max_workers=processi, initializer=_inizializza_processo,
                             initargs=argomenti) as pool:
        for i, r in enumerate(pool.map(_elabora_sequenza, [str(c) for c in cartelle]), 1):
            _registra_riga(i, r)
    return righe


class ScrittoreCsvIncrementale:
    # due ore di calcolo sono andate perse con la sessione perché il CSV veniva
    # scritto solo alla fine: ora ogni sequenza completata è subito su disco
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


def _stampa_riga(i: int, totale: int, r: dict) -> None:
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
    dettagli = f"  premature {premature}" if premature not in ("", 0) else ""
    if r.get("scartati_fermo"):
        dettagli += f"  fermo {r['scartati_fermo']}"
    if r.get("scartati_verifica"):
        dettagli += f"  verifica {r['scartati_verifica']}"
    print(f"  [{i:>3}/{totale}] {r['sequenza']:<34} {esito:>13}{dettagli}"
          f"   ({r['secondi_calcolo']}s)")


# una sequenza FIgLib arriva a circa 40 minuti dopo l'ignizione: un incendio
# mancato vale almeno quanto, e la media dei soli rilevati premia una variante
# che ne perde di più ma rileva prima quelli facili
RITARDO_CENSURATO_MINUTI = 40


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
        "rilevati_ic95": (lambda ic: [round(100 * ic[0], 1), round(100 * ic[1], 1)] if ic else None)(
            intervallo_wilson(len(ritardi), len(con_ignizione))),
        "falsi_al_giorno_massimo_95": (lambda v: round(v, 2) if v is not None else None)(
            limite_superiore_poisson(premature, giorni)),
        "ritardo_censurato_medio": round(statistics.mean(
            ritardi + [RITARDO_CENSURATO_MINUTI] * (len(con_ignizione) - len(ritardi))), 2)
            if con_ignizione else None,
        "secondi_calcolo": round(sum(float(r["secondi_calcolo"]) for r in buone), 1),
        **_riassumi_criterio(buone, con_ignizione),
    }


# un CSV precedente al criterio della luminosità non ha le sue colonne: il
# riepilogo lo tace invece di riportare zero incendi rilevati
def _riassumi_criterio(buone: List[dict], con_ignizione: List[dict]) -> dict:
    if not buone or any(r.get("premature_criterio_luminosita") in (None, "") for r in buone):
        return {}
    return {
        "rilevati_criterio_luminosita": sum(
            1 for r in con_ignizione if r.get("ritardo_criterio_luminosita") not in (None, "")),
        "premature_criterio_luminosita": sum(
            int(r["premature_criterio_luminosita"]) for r in buone),
    }


def stampa_riassunto(s: dict) -> None:
    print("\n  RIEPILOGO")
    print(f"    sequenze                {s['sequenze']}"
          + (f"  ({s['errori']} con errore)" if s["errori"] else ""))
    print(f"    con ignizione nota      {s['con_ignizione']}")
    print(f"    rilevati                {s['rilevati']} su {s['con_ignizione']}"
          + (f",  {s['non_rilevati']} NON RILEVATI" if s["non_rilevati"] else ""))
    if s["ritardo_medio"] is not None:
        print(f"    ritardo medio           {s['ritardo_medio']} min"
              f"   (mediano {s['ritardo_mediano']}, da {s['ritardo_min']} a {s['ritardo_max']})")
        print(f"                            riferimento SmokeyNet su FIgLib: 3,12 min,"
              f" su sequenze diverse")
    if s.get("rilevati_ic95"):
        basso, alto = s["rilevati_ic95"]
        print(f"    intervallo al 95%       {basso}-{alto}% degli incendi"
              f"   (con {s['con_ignizione']} sequenze)")
    if s.get("ritardo_censurato_medio") is not None:
        print(f"    ritardo censurato       {s['ritardo_censurato_medio']} min"
              f"   (ogni incendio mancato conta {RITARDO_CENSURATO_MINUTI} min)")
    print(f"    ore di negativo         {s['ore_negativo']} h"
          f"   (i 40 minuti prima dell'ignizione di ogni sequenza)")
    print(f"    allerte premature       {s['allerte_premature']}")
    if s["falsi_al_giorno"] is not None:
        print(f"    falsi per telecamera-giorno   {s['falsi_al_giorno']}"
              f"   (obiettivo: sotto 1)")
    if s.get("falsi_al_giorno_massimo_95") is not None:
        print(f"    compatibili al 95% con   fino a {s['falsi_al_giorno_massimo_95']}"
              f" falsi per telecamera-giorno   (servono più ore di negativo per abbassarlo)")
    if "rilevati_criterio_luminosita" in s:
        print(f"    con il criterio della luminosità, in prova:"
              f" rilevati {s['rilevati_criterio_luminosita']} su {s['con_ignizione']},"
              f" premature {s['premature_criterio_luminosita']}")
    print(f"\n    tempo di calcolo        {s['secondi_calcolo']} s sommati sui processi")


def percorso_parametri(csv_: Path) -> Path:
    return csv_.with_suffix(".parametri.json")


def leggi_csv(percorso: Path) -> Dict[str, dict]:
    with open(percorso, newline="", encoding="utf-8") as f:
        return {r["sequenza"]: r for r in csv.DictReader(f)}


# parametri nati dopo una misura: un file che non li nomina è stato misurato con
# il comportamento di prima, che è il valore indicato qui. Senza, ogni confronto
# con misure/baseline_30.csv avvisava di parametri diversi che non lo erano
PARAMETRI_AGGIUNTI = {"modo_verifica": "richiesta", "allerte_sospese_al_buio": False}


def leggi_parametri(csv_: Path) -> Optional[dict]:
    f = percorso_parametri(csv_)
    if not f.exists():
        return None
    try:
        letti = json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    return {**PARAMETRI_AGGIUNTI, **letti}


def avvisa_parametri_diversi(baseline_csv: Path, adesso: dict) -> None:
    prima = leggi_parametri(baseline_csv)
    if prima is None:
        print(f"\n  ATTENZIONE: {percorso_parametri(baseline_csv).name} non trovato.")
        print("    I parametri con cui è stata misurata questa baseline sono sconosciuti,")
        print("    quindi il confronto seguente potrebbe non essere significativo.")
        return
    diverse = [(c, prima.get(c), adesso.get(c)) for c in sorted(set(prima) | set(adesso))
               if prima.get(c) != adesso.get(c)]
    if not diverse:
        return
    print("\n  ATTENZIONE: la baseline è stata misurata con altri parametri.")
    for c, vecchio, nuovo in diverse:
        print(f"    {c:<22} baseline {vecchio}   attuale {nuovo}")
    print("    Il confronto seguente riflette anche questa differenza, non solo il codice.")


def confronta(righe: List[dict], baseline: Dict[str, dict]) -> int:
    comuni = [r for r in righe if not r.get("errore") and r["sequenza"] in baseline]
    if not comuni:
        print("\n  Nessuna sequenza in comune con la baseline: confronto impossibile.")
        return 0

    def _intero(v):
        return None if v in ("", None) else int(v)

    peggiorate, migliorate = [], []
    solo_baseline = solo_adesso = 0
    for r in comuni:
        b = baseline[r["sequenza"]]
        prima, dopo = _intero(b.get("ritardo_minuti")), _intero(r.get("ritardo_minuti"))
        solo_baseline += prima is not None and dopo is None
        solo_adesso += prima is None and dopo is not None
        if prima is not None and dopo is None:
            peggiorate.append((r["sequenza"], f"{prima} min -> MAI RILEVATO"))
        elif prima is None and dopo is not None:
            migliorate.append((r["sequenza"], f"MAI RILEVATO -> {dopo} min"))
        elif prima is not None and dopo is not None and dopo != prima:
            (peggiorate if dopo > prima else migliorate).append(
                (r["sequenza"], f"{prima} -> {dopo} min"))
        pb, pd = _intero(b.get("allerte_premature")), _intero(r.get("allerte_premature"))
        if pb is not None and pd is not None and pd > pb:
            peggiorate.append((r["sequenza"], f"falsi allarmi {pb} -> {pd}"))

    print(f"\n  CONFRONTO CON LA BASELINE ({len(comuni)} sequenze in comune)")
    for nome, dettaglio in migliorate:
        print(f"    migliorata   {nome:<34} {dettaglio}")
    for nome, dettaglio in peggiorate:
        print(f"    PEGGIORATA   {nome:<34} {dettaglio}")
    if not migliorate and not peggiorate:
        print("    nessuna differenza su nessuna sequenza")
    if solo_baseline or solo_adesso:
        p = mcnemar_esatto(solo_baseline, solo_adesso)
        print(f"\n    incendi persi {solo_baseline}, recuperati {solo_adesso}: "
              f"p = {p:.3f} (McNemar esatto)")
        if p >= 0.05:
            print("    con queste sequenze la differenza nel numero di incendi non è "
                  "statisticamente distinguibile: indica una direzione, non la prova")
    print()
    if peggiorate:
        print(f"  {len(peggiorate)} peggioramenti: secondo la regola del progetto "
              f"la modifica va annullata.\n")
    else:
        print("  Nessun peggioramento: la modifica si può tenere.\n")
    return len(peggiorate)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py benchmark",
        description="Riproduce tutte le sequenze FIgLib e produce la tabella di riferimento")
    p.add_argument("--cartella", help="cartella delle sequenze (predefinita: VESTA-dati/figlib)")
    p.add_argument("--csv", metavar="FILE", help="file CSV in cui scrivere la tabella")
    p.add_argument("--confronta", metavar="FILE", help="CSV di baseline da confrontare")
    p.add_argument("--processi", type=int, default=0,
                   help="sequenze elaborate in parallelo (predefinito: metà dei core)")
    p.add_argument("--thread", type=int, default=2,
                   help="thread ONNX per processo (predefinito: 2)")
    p.add_argument("--limite", type=int, default=0, help="elabora solo le prime N sequenze")
    p.add_argument("--predefinita", action="store_true",
                   help="ignora config.json e misura con i valori predefiniti")
    p.add_argument("--imposta", metavar="CHIAVE=VALORE", action="append", default=[],
                   help="imposta un parametro solo per questa misura (ripetibile)")
    p.add_argument("--registra-rilevatore", action="store_true",
                   help="salva le uscite del rilevatore, per riprodurre senza inferenza; "
                        "le sequenze già registrate si rileggono")
    p.add_argument("--da-cache", action="store_true",
                   help="riproduce la pipeline sulle uscite registrate, senza inferenza")
    p.add_argument("--cache", metavar="CARTELLA",
                   help="cartella della registrazione (predefinita: VESTA-dati/cache-rilevatore)")
    args = p.parse_args(argv)
    if args.registra_rilevatore and args.da_cache:
        print("\n  --registra-rilevatore e --da-cache si escludono: o si registra o si riproduce\n")
        return 1
    imposta = tuple(tuple(v.split("=", 1)) for v in args.imposta)
    for coppia in imposta:
        if len(coppia) != 2:
            print(f"\n  --imposta richiede CHIAVE=VALORE, ricevuto '{coppia[0]}'\n")
            return 1

    cfgmod.crea_cartelle()
    cartella = Path(args.cartella) if args.cartella else cfgmod.CARTELLA_DATI / "figlib"
    cartelle = sequenze_disponibili(cartella)
    if not cartelle:
        print(f"\n  Nessuna sequenza in {cartella}.")
        print("  Per scaricarle:  python vesta.py scarica --figlib\n")
        return 1
    if args.limite:
        cartelle = cartelle[:args.limite]

    processi = args.processi or max(1, min(len(cartelle), (os.cpu_count() or 2) // 2))
    print(f"\n  BENCHMARK: {len(cartelle)} sequenze, {processi} in parallelo, "
          f"{args.thread} thread ciascuna")
    print(f"  sequenze da {cartella}")
    print(f"  fonte e credito obbligatorio: https://www.hpwren.ucsd.edu/")

    valori_parametri = parametri(costruisci_config(args.predefinita, imposta))
    print(f"\n  parametri {'predefiniti' if args.predefinita else 'di config.json'}"
          f"{', con valori impostati' if imposta else ''}:")
    for chiave, valore in valori_parametri.items():
        print(f"    {chiave:<22} {valore}")
    print()

    cache_cartella = None
    if args.registra_rilevatore or args.da_cache:
        from strumenti.cache_rilevatore import (CacheIncompatibile, cartella_predefinita,
                                                controlla_impronta)
        from vesta.motore import percorso_pesi_configurati
        cache_cartella = Path(args.cache) if args.cache else cartella_predefinita()
        # controllata qui e non nel processo figlio: altrimenti l'impronta
        # sbagliata diventa trenta righe di errore dopo trenta avvii inutili
        config = costruisci_config(args.predefinita, imposta)
        try:
            controlla_impronta(cache_cartella, config,
                               percorso_pesi_configurati(config), args.da_cache)
        except CacheIncompatibile as errore:
            print(f"\n  {errore}\n")
            return 1
        print(f"  uscite del rilevatore: "
              f"{'registrate in' if args.registra_rilevatore else 'riprodotte da'} "
              f"{cache_cartella}\n")

    scrittore = ScrittoreCsvIncrementale(Path(args.csv), valori_parametri) if args.csv else None
    inizio = time.monotonic()
    try:
        righe = esegui(cartelle, processi, args.thread, args.predefinita, imposta,
                       alla_riga=scrittore, cache_cartella=cache_cartella,
                       cache_scrittura=args.registra_rilevatore)
    finally:
        if scrittore is not None:
            scrittore.chiudi()
            print(f"\n  tabella in {scrittore.percorso}")
            print(f"  parametri in {percorso_parametri(scrittore.percorso)}")
    print(f"\n  completato in {round((time.monotonic() - inizio) / 60.0, 1)} minuti")

    riassunto = riassumi(righe)
    stampa_riassunto(riassunto)

    peggioramenti = 0
    if args.confronta:
        avvisa_parametri_diversi(Path(args.confronta), valori_parametri)
        peggioramenti = confronta(righe, leggi_csv(Path(args.confronta)))
    return 2 if peggioramenti else 0


if __name__ == "__main__":
    raise SystemExit(main())
