# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# regola scritta prima di guardare qualunque risultato (#42): si cambia solo
# rifacendo la scelta da capo, mai dopo aver misurato
DAL_ANNO = "2022"
# al più: se gli incendi di giorno disponibili sono meno, il banco li prende tutti
SEQUENZE = 100
ORA_MINIMA, ORA_MASSIMA = 8, 16
FUSO = "America/Los_Angeles"
ESCLUSE = "misure/baseline_30.csv"


def incendio(nome: str) -> Tuple[str, str, str]:
    """(data, nome dell'incendio, telecamera) da un nome di sequenza FIgLib."""
    base = re.sub(r"-mobo(-[cm])?$", "", nome)
    parti = base.split("-")
    if len(parti) < 4:
        parti = re.split(r"[-_]", base)
    data = nome[:8]
    # con le sole lettere: Jimfire-0921 e Jimfire-1101 sono lo stesso incendio,
    # e i nomi generici come FIRE dello stesso giorno contano una volta sola
    etichetta = "".join(c for c in "-".join(parti[1:-2]).lower() if c.isalpha())
    return data, etichetta, "-".join(parti[-2:])


def candidati(nomi: List[str], esclusi: List[str]) -> List[List[str]]:
    gia_usati = {incendio(n)[:2] for n in esclusi}
    per_incendio: Dict[Tuple[str, str], List[str]] = {}
    for n in nomi:
        if n[:4] < DAL_ANNO or not n.endswith("-c"):
            continue
        chiave = incendio(n)[:2]
        if chiave in gia_usati:
            continue
        per_incendio.setdefault(chiave, []).append(n)
    return [sorted(per_incendio[k]) for k in sorted(per_incendio, reverse=True)]


def ignizione(cartella: Path) -> Optional[datetime]:
    from zoneinfo import ZoneInfo
    for f in sorted(cartella.glob("*.jpg")):
        m = re.match(r"(\d+)_([+-]?\d+)$", f.stem)
        if m:
            return datetime.fromtimestamp(int(m.group(1)) - int(m.group(2)), ZoneInfo(FUSO))
    return None


def impronta(cartella: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(cartella.glob("*.jpg")):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="strumenti/banco_sigillato.py",
        description="Sceglie e scarica il banco sigillato V: incendi FIgLib recenti, a colori, "
                    "di giorno, uno per incendio, mai usati per tarare VESTA")
    p.add_argument("--uscita", default="misure/banco_v.csv")
    p.add_argument("--verifica", action="store_true",
                   help="ricontrolla le impronte delle sequenze già nel manifest")
    a = p.parse_args(argv)

    from strumenti.scarica import cartella_figlib, figlib_elenco, figlib_scarica
    radice = cartella_figlib()
    uscita = Path(a.uscita)

    if a.verifica:
        with open(uscita, encoding="utf-8") as f:
            righe = list(csv.DictReader(f))
        diverse = [r["sequenza"] for r in righe
                   if impronta(radice / r["sequenza"]) != r["sha256"]]
        print(f"  {len(righe) - len(diverse)} sequenze uguali al manifest, {len(diverse)} diverse")
        for n in diverse:
            print(f"    {n}")
        return 1 if diverse else 0

    with open(ESCLUSE, encoding="utf-8") as f:
        esclusi = [r["sequenza"] for r in csv.DictReader(f)]
    gruppi = candidati(figlib_elenco(), esclusi)
    print(f"  {len(gruppi)} incendi candidati dal {DAL_ANNO}, a colori, esclusi i {len(esclusi)} "
          f"della baseline\n")

    scelte, scartate = [], []
    for gruppo in gruppi:
        if len(scelte) >= SEQUENZE:
            break
        # la prima telecamera in ordine alfabetico: l'incendio ha comunque la stessa ora
        nome = gruppo[0]
        figlib_scarica([nome])
        cartella = radice / nome
        ora = ignizione(cartella)
        fotogrammi = len(list(cartella.glob("*.jpg")))
        if ora is None or not (ORA_MINIMA <= ora.hour < ORA_MASSIMA) or fotogrammi < 40:
            scartate.append({"sequenza": nome, "motivo": "notte o sequenza incompleta",
                             "ignizione_locale": ora.isoformat() if ora else ""})
            continue
        data, etichetta, telecamera = incendio(nome)
        scelte.append({"sequenza": nome, "incendio": f"{data}-{etichetta}",
                       "telecamera": telecamera, "ignizione_locale": ora.isoformat(),
                       "fotogrammi": fotogrammi, "sha256": impronta(cartella)})

    with open(uscita, "w", newline="", encoding="utf-8") as f:
        scrittore = csv.DictWriter(f, fieldnames=list(scelte[0]))
        scrittore.writeheader()
        scrittore.writerows(scelte)
    uscita.with_suffix(".parametri.json").write_text(json.dumps({
        "regola": {"dal_anno": DAL_ANNO, "sequenze": SEQUENZE, "solo_colori": True,
                   "ora_ignizione": [ORA_MINIMA, ORA_MASSIMA], "fuso": FUSO,
                   "uno_per_incendio": "il più recente prima; la prima telecamera in ordine alfabetico",
                   "esclusi": ESCLUSE},
        "scelte": len(scelte), "candidati_esauriti": len(scelte) < SEQUENZE,
        "scartate": scartate,
        "creato": datetime.now().isoformat(timespec="seconds"),
    }, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n  {len(scelte)} sequenze nel manifest {uscita}, {len(scartate)} scartate")
    if len(scelte) < SEQUENZE:
        print(f"  Gli incendi di giorno disponibili sono finiti prima di {SEQUENZE}: "
              "il banco li contiene tutti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
