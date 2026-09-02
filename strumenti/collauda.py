#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/collauda.py
Le due metriche che contano davvero.

    python -m strumenti.collauda --incendio ./sequenza_incendio --ignizione 40
    python -m strumenti.collauda --negativo ./giornata_tranquilla
    python -m strumenti.collauda --incendio A --negativo B --griglia

PERCHE' NON BASTA L'ACCURATEZZA
-------------------------------
"Il modello e' accurato al 92%" non dice niente su un problema con questa base
rate. Una telecamera produce 1440 fotogrammi al giorno e vede un incendio vero
forse una volta l'anno. Le uniche due domande sensate sono:

    1. QUANTO CI METTE?   minuti fra l'ignizione e l'allerta.
       Riferimento di letteratura: SmokeyNet su FIgLib, 3,12 minuti medi.

    2. QUANTO ROMPE?      falsi allarmi per telecamera-giorno.
       Sopra 1 al giorno la squadra smette di guardare il telefono, e da quel
       momento il sistema vale zero anche se il modello e' ottimo.

Questo strumento le misura rigiocando sequenze reali attraverso TUTTA la
catena -- rete A, persistenza, Modello B, cooldown -- non solo il modello.
E' l'unico modo onesto di scegliere K, N e le soglie.

COME PROCURARSI LE SEQUENZE
---------------------------
  incendio:  FIgLib (HPWREN/UCSD) e' campionato a 1 frame/minuto con l'ora di
             ignizione nota. Una cartella per incendio, ordinata per nome.
  negativo:  la cosa migliore sei tu. Lascia girare VESTA una settimana con
             l'invio spento: la cartella 'evidenze' diventa il tuo set
             negativo, con la TUA nebbia e i TUOI camini.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2

from vesta import config as cfgmod
from vesta.config import Config
from vesta.motore import percorso_pesi_configurati
from vesta.rilevatori import costruisci_rilevatore
from vesta.temporale import MascheraStatica, PipelineTemporale, RilevatoreATile

ESTENSIONI = {".jpg", ".jpeg", ".png", ".bmp"}


def _immagini(cartella: Path) -> List[Path]:
    file = sorted(p for p in Path(cartella).iterdir() if p.suffix.lower() in ESTENSIONI)
    if not file:
        raise SystemExit(f"nessuna immagine in {cartella}")
    return file


def ignizione_dal_nome(cartella: Path) -> Optional[int]:
    """
    FIgLib scrive nel nome del file lo scarto IN SECONDI dalla comparsa del
    pennacchio: '1560198136_+00000.jpg' e' l'istante zero. Restituisce
    l'indice del fotogramma piu' vicino a zero, cioe' quello che --ignizione
    si aspetta (un indice, non un timestamp).

    Torna None se la cartella non segue quella convenzione: cosi' chi usa
    sequenze proprie non e' costretto ad adottarla.
    """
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


def rigioca(cartella: Path, rilevatore, config: Config) -> List[dict]:
    """Passa una sequenza attraverso l'intera catena, un'immagine = un minuto."""
    pipeline = PipelineTemporale(
        soglia_modello_a=config.soglia_modello_a,
        soglia_verifica=config.soglia_verifica_b,
        k=config.persistenza_k, n=config.persistenza_n,
        maschera=MascheraStatica(config.zone_ignorate),
        fov_gradi=config.fov_gradi, azimut_centro=config.azimut_centro,
        lato_analisi=config.lato_analisi_effettivo(),
    )
    t0 = datetime(2026, 1, 1, 0, 0, 0)
    esiti = []
    cooldown_fino: Optional[datetime] = None
    for minuto, percorso in enumerate(_immagini(cartella)):
        frame = cv2.imread(str(percorso))
        if frame is None:
            continue
        adesso = t0 + timedelta(minutes=minuto)
        risultato = rilevatore.analizza(frame)
        e = pipeline.passo(adesso, frame, risultato)
        e["minuto"] = minuto
        e["file"] = percorso.name
        # il cooldown conta: un'allerta soppressa non e' un falso allarme in piu'
        if e["allerta"] and cooldown_fino and adesso < cooldown_fino:
            e["allerta"] = False
            e["stato"] = "in_cooldown"
        elif e["allerta"]:
            cooldown_fino = adesso + timedelta(minutes=config.cooldown_minuti)
        esiti.append(e)
    return esiti


def misura(esiti: List[dict], ignizione: Optional[int]) -> dict:
    allerte = [e for e in esiti if e["allerta"]]
    minuti = len(esiti)
    fuori = {
        "fotogrammi": minuti,
        "ore_simulate": round(minuti / 60.0, 2),
        "allerte": len(allerte),
        "minuti_allerta": [e["minuto"] for e in allerte],
    }
    if ignizione is None:
        giorni = minuti / 1440.0
        fuori["falsi_allarmi_al_giorno"] = round(len(allerte) / giorni, 2) if giorni else None
        fuori["verdetto"] = _verdetto_negativo(fuori["falsi_allarmi_al_giorno"])
    else:
        dopo = [e for e in allerte if e["minuto"] >= ignizione]
        prima = [e for e in allerte if e["minuto"] < ignizione]
        fuori["ignizione_al_minuto"] = ignizione
        fuori["ritardo_minuti"] = (dopo[0]["minuto"] - ignizione) if dopo else None
        fuori["allerte_premature"] = len(prima)
        fuori["rilevato"] = bool(dopo)
        fuori["verdetto"] = _verdetto_incendio(fuori["ritardo_minuti"])
    return fuori


def _verdetto_incendio(ritardo: Optional[int]) -> str:
    if ritardo is None:
        return "NON RILEVATO — inaccettabile: abbassa la soglia A o K"
    if ritardo <= 5:
        return f"ottimo — allerta {ritardo} min dopo l'ignizione"
    if ritardo <= 12:
        return f"accettabile — {ritardo} min: in linea con i sistemi in esercizio"
    return f"lento — {ritardo} min: rischi che l'incendio sia gia' grande"


def _verdetto_negativo(al_giorno: Optional[float]) -> str:
    if al_giorno is None:
        return "sequenza troppo breve per stimare"
    if al_giorno == 0:
        return "nessun falso allarme sulla sequenza"
    if al_giorno <= 1:
        return f"{al_giorno}/giorno — sostenibile"
    if al_giorno <= 3:
        return f"{al_giorno}/giorno — fastidioso: alza K o la soglia B"
    return f"{al_giorno}/giorno — insostenibile, la squadra ignorera' le notifiche"


def griglia(cartella_incendio: Path, cartella_negativo: Path, config: Config,
            rilevatore, ignizione: Optional[int] = None) -> List[dict]:
    """
    Prova diverse combinazioni di K, N e soglia B e stampa la tabella.
    E' cosi' che si scelgono le soglie: guardando il compromesso, non a occhio.
    """
    righe = []
    for k, n, soglia_b in itertools.product((2, 3, 4), (5, 10, 15), (0.45, 0.55, 0.65)):
        prova = replace(config, zone_ignorate=deepcopy(config.zone_ignorate),
                        persistenza_k=k, persistenza_n=n, soglia_verifica_b=soglia_b)
        inc = misura(rigioca(cartella_incendio, rilevatore, prova), ignizione)
        neg = misura(rigioca(cartella_negativo, rilevatore, prova), None)
        righe.append({
            "K": k, "N": n, "soglia_B": soglia_b,
            "ritardo_min": inc.get("ritardo_minuti"),
            "falsi_al_giorno": neg.get("falsi_allarmi_al_giorno"),
        })
    print("\n   K    N   soglia B   ritardo   falsi/giorno")
    print("  " + "-" * 48)
    for r in righe:
        ritardo = "MAI" if r["ritardo_min"] is None else f"{r['ritardo_min']} min"
        print(f"   {r['K']}   {r['N']:>3}     {r['soglia_B']:.2f}     {ritardo:>7}   {r['falsi_al_giorno']}")
    print("\n  Scegli la riga con il ritardo piu' basso fra quelle sotto 1 falso/giorno.\n")
    return righe


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Misura ritardo di rilevazione e falsi allarmi")
    p.add_argument("--incendio", help="cartella con una sequenza che contiene un incendio")
    p.add_argument("--ignizione", default=None,
                   help="a quale fotogramma inizia l'incendio; 'auto' lo deduce "
                        "dal nome dei file (convenzione FIgLib: _+00000)")
    p.add_argument("--negativo", help="cartella con una sequenza senza incendi")
    p.add_argument("--griglia", action="store_true", help="prova diverse K e soglie B")
    p.add_argument("--json", metavar="FILE", help="salva i risultati")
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
                  "(_+00000): misuro senza ignizione.")
        else:
            print(f"  ignizione dedotta dal nome dei file: "
                  f"fotogramma {args.ignizione}")
        print()
    elif args.ignizione is not None:
        args.ignizione = int(args.ignizione)

    cfgmod.prepara_cartelle()
    config = Config.carica()
    base = costruisci_rilevatore(config, percorso_pesi_configurati(config))
    base.carica()
    rilevatore = RilevatoreATile(base, lato=config.tile_lato) if config.tiling else base
    if "FINTO" in getattr(rilevatore, "nome", ""):
        print("\n  ATTENZIONE: stai collaudando con il modello finto. I numeri non valgono.\n")

    risultati = {}
    if args.griglia and args.incendio and args.negativo:
        risultati["griglia"] = griglia(Path(args.incendio), Path(args.negativo),
                                       config, rilevatore, args.ignizione)
    else:
        if args.incendio:
            r = misura(rigioca(Path(args.incendio), rilevatore, config), args.ignizione)
            risultati["incendio"] = r
            print(f"\n  SEQUENZA CON INCENDIO ({args.incendio})")
            print(f"    fotogrammi        {r['fotogrammi']}")
            if args.ignizione is not None:
                print(f"    ignizione         minuto {r['ignizione_al_minuto']}")
                print(f"    allerte premature {r['allerte_premature']}")
            print(f"    minuti d'allerta  {r['minuti_allerta'][:10]}")
            print(f"    -> {r['verdetto']}")
        if args.negativo:
            r = misura(rigioca(Path(args.negativo), rilevatore, config), None)
            risultati["negativo"] = r
            print(f"\n  SEQUENZA TRANQUILLA ({args.negativo})")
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
