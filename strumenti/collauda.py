# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import itertools
import json
import sys
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2

from vesta import config as cfgmod
from vesta.config import Config
from vesta.motore import percorso_pesi_configurati
from vesta.rilevatori import costruisci_rilevatore
from vesta.temporale import ZoneEscluse, PipelineTemporale, RilevatoreATasselli

ESTENSIONI = {".jpg", ".jpeg", ".png", ".bmp"}


def _immagini(cartella: Path) -> List[Path]:
    file = sorted(p for p in Path(cartella).iterdir() if p.suffix.lower() in ESTENSIONI)
    if not file:
        raise SystemExit(f"nessuna immagine in {cartella}")
    return file


def _istanti(file: List[Path]) -> List[datetime]:
    # una raccolta dal vivo si interrompe a ogni riavvio: contando un minuto per
    # file, la persistenza unirebbe fotogrammi lontani mezz'ora. I nomi FIgLib non
    # hanno l'orario e restano a un minuto per file, come nella baseline
    try:
        return [datetime.strptime(p.stem, "%Y%m%d_%H%M%S") for p in file]
    except ValueError:
        t0 = datetime(2026, 1, 1, 0, 0, 0)
        return [t0 + timedelta(minutes=i) for i in range(len(file))]


def ignizione_dal_nome(cartella: Path) -> Optional[int]:
    import re
    file = _immagini(cartella)
    migliore, scarto_migliore = None, None
    for indice, percorso in enumerate(file):
        m = re.search(r"_([+-]\d+)$", percorso.stem)
        if not m:
            continue
        scarto = abs(int(m.group(1)))
        if scarto_migliore is None or scarto < scarto_migliore:
            migliore, scarto_migliore = indice, scarto
    return migliore


def riproduci(cartella: Path, rilevatore, config: Config, cache=None) -> List[dict]:
    pipeline = PipelineTemporale(
        soglia_rilevamento=config.soglia_rilevamento,
        soglia_verifica=config.soglia_verifica,
        k=config.persistenza_k, n=config.persistenza_n,
        # senza questi due la riproduzione usava i valori predefiniti del
        # modulo, e i parametri salvati accanto al CSV dichiaravano una misura
        # che non era stata fatta
        scadenza_verifica=config.scadenza_verifica,
        modo_verifica=config.modo_verifica_di(config.telecamere[0]),
        zone_escluse=ZoneEscluse(config.telecamere[0].zone_escluse),
        campo_visivo_gradi=config.telecamere[0].campo_visivo_gradi,
        azimut_centro=config.telecamere[0].azimut_centro,
        larghezza_analisi=config.larghezza_analisi_effettiva(),
        sospendi_al_buio=config.telecamere[0].allerte_sospese_al_buio,
    )
    file = _immagini(cartella)
    esiti = []
    pausa_allerte_fino: Optional[datetime] = None
    for minuto, (percorso, adesso) in enumerate(zip(file, _istanti(file))):
        frame = cv2.imread(str(percorso))
        if frame is None:
            continue
        # la cache sostituisce solo l'inferenza: i pixel servono ancora alla
        # verifica temporale, quindi il fotogramma si legge comunque dal disco
        if cache is not None and not cache.scrittura:
            risultato = cache.leggi(percorso.name)
        else:
            risultato = rilevatore.analizza(frame)
            if cache is not None:
                cache.scrivi(percorso.name, risultato)
        e = pipeline.elabora(adesso, frame, risultato)
        e["minuto"] = minuto
        e["file"] = percorso.name
        if e["allerta"] and pausa_allerte_fino and adesso < pausa_allerte_fino:
            e["allerta"] = False
            e["stato"] = "in_pausa"
        elif e["allerta"]:
            pausa_allerte_fino = adesso + timedelta(minutes=config.pausa_allerte_minuti)
        esiti.append(e)
    return esiti


def _criterio(e: dict, chiave: str) -> bool:
    return bool((e.get("metriche_verifica") or {}).get(chiave))


def misura(esiti: List[dict], ignizione: Optional[int]) -> dict:
    allerte = [e for e in esiti if e["allerta"]]
    # il criterio della luminosità è in prova: le sue allerte non partono, e qui
    # si misura cosa sarebbe successo se partissero
    con_criterio = [e for e in esiti if e["allerta"] or _criterio(e, "allerta_criterio_luminosita")]
    episodi_criterio = [e for e in esiti if _criterio(e, "inizio_allerta_criterio_luminosita")]
    minuti = len(esiti)
    fuori = {
        "fotogrammi": minuti,
        "ore_simulate": round(minuti / 60.0, 2),
        "allerte": len(allerte),
        "minuti_allerta": [e["minuto"] for e in allerte],
        "scartati_fermo": sum(1 for e in esiti if e["stato"] == "oggetto_fermo"),
        "scartati_verifica": sum(1 for e in esiti if e["stato"] == "scartato_verifica"),
        "confermati": sum(1 for e in esiti if e.get("conteggio")),
    }
    if ignizione is None:
        giorni = minuti / 1440.0
        fuori["falsi_allarmi_al_giorno"] = round(len(allerte) / giorni, 2) if giorni else None
        fuori["premature_criterio_luminosita"] = len(allerte) + len(episodi_criterio)
        fuori["verdetto"] = _verdetto_negativo(fuori["falsi_allarmi_al_giorno"])
    else:
        dopo = [e for e in allerte if e["minuto"] >= ignizione]
        prima = [e for e in allerte if e["minuto"] < ignizione]
        fuori["ignizione_al_minuto"] = ignizione
        fuori["ritardo_minuti"] = (dopo[0]["minuto"] - ignizione) if dopo else None
        fuori["allerte_premature"] = len(prima)
        fuori["rilevato"] = bool(dopo)
        dopo_criterio = [e for e in con_criterio if e["minuto"] >= ignizione]
        fuori["ritardo_criterio_luminosita"] = (
            dopo_criterio[0]["minuto"] - ignizione) if dopo_criterio else None
        fuori["premature_criterio_luminosita"] = len(prima) + sum(
            1 for e in episodi_criterio if e["minuto"] < ignizione)
        fuori["verdetto"] = _verdetto_incendio(fuori["ritardo_minuti"])
    return fuori


def _verdetto_incendio(ritardo: Optional[int]) -> str:
    if ritardo is None:
        return "NON RILEVATO: inaccettabile, abbassare la soglia di rilevamento o K"
    if ritardo <= 5:
        return f"ottimo: allerta {ritardo} min dopo l'ignizione"
    if ritardo <= 12:
        return f"accettabile: {ritardo} min, in linea con i sistemi in esercizio"
    return f"lento: {ritardo} min, l'incendio potrebbe essere già esteso"


def _verdetto_negativo(al_giorno: Optional[float]) -> str:
    if al_giorno is None:
        return "sequenza troppo breve per stimare"
    if al_giorno == 0:
        return "nessun falso allarme sulla sequenza"
    if al_giorno <= 1:
        return f"{al_giorno}/giorno: sostenibile"
    if al_giorno <= 3:
        return f"{al_giorno}/giorno: eccessivo, alzare K o la soglia della verifica"
    return f"{al_giorno}/giorno: insostenibile, la squadra finirebbe per ignorare le notifiche"


def griglia(cartella_incendio: Path, cartella_negativo: Path, config: Config,
            rilevatore, ignizione: Optional[int] = None) -> List[dict]:
    righe = []
    for k, n, soglia_verifica in itertools.product((2, 3, 4), (5, 10, 15), (0.45, 0.55, 0.65)):
        prova = replace(config, telecamere=deepcopy(config.telecamere),
                        persistenza_k=k, persistenza_n=n, soglia_verifica=soglia_verifica)
        incendio = misura(riproduci(cartella_incendio, rilevatore, prova), ignizione)
        negativo = misura(riproduci(cartella_negativo, rilevatore, prova), None)
        righe.append({
            "K": k, "N": n, "soglia_verifica": soglia_verifica,
            "ritardo_min": incendio.get("ritardo_minuti"),
            "falsi_al_giorno": negativo.get("falsi_allarmi_al_giorno"),
        })
    print("\n   K    N   verifica   ritardo   falsi/giorno")
    print("  " + "-" * 48)
    for r in righe:
        ritardo = "MAI" if r["ritardo_min"] is None else f"{r['ritardo_min']} min"
        print(f"   {r['K']}   {r['N']:>3}     {r['soglia_verifica']:.2f}     {ritardo:>7}   {r['falsi_al_giorno']}")
    print("\n  Scegliere la riga con il ritardo minore fra quelle sotto 1 falso allarme al giorno.\n")
    return righe


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="vesta.py collauda",
                                description="Misura il ritardo di rilevamento e i falsi allarmi")
    p.add_argument("--incendio", help="cartella di una sequenza che contiene un incendio")
    p.add_argument("--ignizione", default=None,
                   help="fotogramma in cui inizia l'incendio; 'auto' lo deduce "
                        "dai nomi dei file (convenzione FIgLib: _+00000)")
    p.add_argument("--negativo", help="cartella di una sequenza senza incendi")
    p.add_argument("--griglia", action="store_true",
                   help="prova diverse combinazioni di K, N e soglia della verifica")
    p.add_argument("--json", metavar="FILE", help="file JSON in cui salvare i risultati")
    args = p.parse_args(argv)

    if not (args.incendio or args.negativo):
        p.print_help()
        return 0

    if args.ignizione == "auto":
        if not args.incendio:
            p.error("--ignizione auto ha senso solo insieme a --incendio")
        args.ignizione = ignizione_dal_nome(Path(args.incendio))
        print()
        if args.ignizione is None:
            print("  [!] i nomi dei file non seguono la convenzione FIgLib "
                  "(_+00000): misura senza ignizione.")
        else:
            print(f"  ignizione dedotta dal nome dei file: "
                  f"fotogramma {args.ignizione}")
        print()
    elif args.ignizione is not None:
        args.ignizione = int(args.ignizione)

    cfgmod.crea_cartelle()
    config = Config.carica()
    base = costruisci_rilevatore(config, percorso_pesi_configurati(config))
    base.carica()
    rilevatore = RilevatoreATasselli(base, lato=config.lato_tassello) if config.analisi_a_tasselli else base
    if getattr(rilevatore, "simulato", False):
        print("\n  ATTENZIONE: collaudo con il rilevatore simulato. I risultati non sono validi.\n")

    risultati = {}
    if args.griglia and args.incendio and args.negativo:
        risultati["griglia"] = griglia(Path(args.incendio), Path(args.negativo),
                                       config, rilevatore, args.ignizione)
    else:
        if args.incendio:
            r = misura(riproduci(Path(args.incendio), rilevatore, config), args.ignizione)
            risultati["incendio"] = r
            print(f"\n  SEQUENZA CON INCENDIO ({args.incendio})")
            print(f"    fotogrammi        {r['fotogrammi']}")
            if args.ignizione is not None:
                print(f"    ignizione         minuto {r['ignizione_al_minuto']}")
                print(f"    allerte premature {r['allerte_premature']}")
            print(f"    minuti d'allerta  {r['minuti_allerta'][:10]}")
            print(f"    -> {r['verdetto']}")
        if args.negativo:
            r = misura(riproduci(Path(args.negativo), rilevatore, config), None)
            risultati["negativo"] = r
            print(f"\n  SEQUENZA SENZA INCENDIO ({args.negativo})")
            print(f"    fotogrammi        {r['fotogrammi']}  ({r['ore_simulate']} ore)")
            print(f"    falsi allarmi     {r['allerte']}")
            print(f"    -> {r['verdetto']}")
        print()

    if args.json:
        Path(args.json).write_text(json.dumps(risultati, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  risultati in {args.json}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
