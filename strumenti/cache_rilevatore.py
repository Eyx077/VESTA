# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from vesta import config as cfgmod
from vesta.rilevatori import Rilevamento, RisultatoInferenza

NOME_IMPRONTA = "impronta.json"

# i parametri che determinano le uscite del rilevatore, e solo quelli. Restano
# fuori di proposito:
#   soglia_rilevamento  la applica PipelineTemporale, non il rilevatore, ed è il
#                       parametro che si prova più spesso: dentro l'impronta la
#                       cache sarebbe inutile proprio nell'uso principale
#   larghezza_analisi   riguarda il buffer temporale e dipende dalla RAM della
#                       macchina, quindi una cache non sarebbe riusabile altrove
PARAMETRI_RILEVATORE = (
    "risoluzione_inferenza", "soglia_inferenza", "soglia_iou",
    "analisi_a_tasselli", "lato_tassello",
)


class CacheIncompatibile(Exception):
    pass


def cartella_predefinita() -> Path:
    return cfgmod.CARTELLA_DATI / "cache-rilevatore"


def _impronta_pesi(percorso: Optional[Path]) -> Dict[str, Any]:
    if percorso is None or not Path(percorso).exists():
        return {"pesi_file": None, "pesi_sha256": None}
    digest = hashlib.sha256()
    with open(percorso, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            digest.update(blocco)
    return {"pesi_file": Path(percorso).name, "pesi_sha256": digest.hexdigest()}


def impronta(config, percorso_pesi: Optional[Path]) -> Dict[str, Any]:
    valori = {c: getattr(config, c) for c in PARAMETRI_RILEVATORE}
    valori.update(_impronta_pesi(percorso_pesi))
    return valori


def _da_dizionario(dati: Dict[str, Any]) -> RisultatoInferenza:
    rilevamenti = [Rilevamento(classe=r["classe"], confidenza=r["confidenza"],
                               bbox=tuple(r["bbox"]) if r.get("bbox") else None)
                   for r in dati.get("rilevamenti", [])]
    return RisultatoInferenza(modello=dati.get("modello", ""),
                              confidenza=dati.get("confidenza", 0.0),
                              rilevamenti=rilevamenti,
                              millisecondi=dati.get("millisecondi", 0.0),
                              errore=dati.get("errore"))


def _a_dizionario(r: RisultatoInferenza) -> Dict[str, Any]:
    return {
        "modello": r.modello,
        "confidenza": r.confidenza,
        "millisecondi": r.millisecondi,
        "errore": r.errore,
        "rilevamenti": [{"classe": d.classe, "confidenza": d.confidenza,
                         "bbox": list(d.bbox) if d.bbox else None}
                        for d in r.rilevamenti],
    }


# le uscite del rilevatore sono le stesse a ogni riproduzione, e costano il 99%
# del tempo di un benchmark: registrarle una volta rende una variante della
# pipeline questione di minuti invece che di ore
class CacheRilevatore:
    def __init__(self, cartella: Path, sequenza: str, impronta_attesa: Dict[str, Any],
                 scrittura: bool = False) -> None:
        self.cartella = Path(cartella)
        self.sequenza = sequenza
        self.impronta_attesa = impronta_attesa
        self.scrittura = scrittura
        self.percorso = self.cartella / f"{sequenza}.json"
        self._uscite: Dict[str, Any] = {}
        self._verifica_impronta()
        if scrittura:
            self._scrivi_impronta()
        else:
            self._carica()

    @property
    def percorso_impronta(self) -> Path:
        return self.cartella / NOME_IMPRONTA

    def _scrivi_impronta(self) -> None:
        # con os.replace e non con write_text: due processi che registrano due
        # sequenze insieme aprirebbero lo stesso file in troncamento nello
        # stesso momento, e un'impronta troncata rifiuta la riproduzione
        self.cartella.mkdir(parents=True, exist_ok=True)
        temporaneo = self.percorso_impronta.with_suffix(f".{os.getpid()}.tmp")
        temporaneo.write_text(json.dumps(self.impronta_attesa, indent=2, ensure_ascii=False),
                              encoding="utf-8")
        os.replace(temporaneo, self.percorso_impronta)

    def _impronta_registrata(self) -> Optional[Dict[str, Any]]:
        if not self.percorso_impronta.exists():
            return None
        return json.loads(self.percorso_impronta.read_text(encoding="utf-8"))

    def _verifica_impronta(self) -> None:
        registrata = self._impronta_registrata()
        if registrata is None:
            if self.scrittura:
                return
            raise CacheIncompatibile(
                f"nessuna registrazione in {self.cartella}: prima "
                f"'benchmark --registra-rilevatore'")
        if registrata != self.impronta_attesa:
            raise CacheIncompatibile(
                f"la registrazione in {self.cartella} non vale per questi "
                f"parametri ({_differenze(registrata, self.impronta_attesa)})")

    def _carica(self) -> None:
        if not self.percorso.exists():
            raise CacheIncompatibile(
                f"sequenza '{self.sequenza}' non registrata in {self.cartella}")
        self._uscite = json.loads(self.percorso.read_text(encoding="utf-8"))

    def leggi(self, nome_file: str) -> RisultatoInferenza:
        # un fotogramma assente è un errore e non un fotogramma saltato: una
        # misura su una registrazione incompleta sarebbe sbagliata in silenzio
        if nome_file not in self._uscite:
            raise CacheIncompatibile(
                f"'{nome_file}' non è nella registrazione di '{self.sequenza}'")
        return _da_dizionario(self._uscite[nome_file])

    def scrivi(self, nome_file: str, risultato: RisultatoInferenza) -> None:
        self._uscite[nome_file] = _a_dizionario(risultato)

    def chiudi(self) -> None:
        # con os.replace: una sessione chiusa durante la scrittura lascerebbe un
        # file troncato, che la ripresa scambierebbe per una sequenza completa
        if self.scrittura:
            self.cartella.mkdir(parents=True, exist_ok=True)
            temporaneo = self.percorso.with_suffix(f".{os.getpid()}.tmp")
            temporaneo.write_text(json.dumps(self._uscite, ensure_ascii=False),
                                  encoding="utf-8")
            os.replace(temporaneo, self.percorso)


def apri(cartella: Path, sequenza: str, impronta_attesa: Dict[str, Any],
         registrazione: bool) -> CacheRilevatore:
    # una registrazione interrotta riparte dalle sequenze mancanti: le 30 costano
    # due ore e mezza, piu' di quanto resti viva una sessione cloud
    gia_registrata = (Path(cartella) / f"{sequenza}.json").exists()
    return CacheRilevatore(cartella, sequenza, impronta_attesa,
                           scrittura=registrazione and not gia_registrata)


def _differenze(registrata: Dict[str, Any], attesa: Dict[str, Any]) -> str:
    diverse = [f"{c}: registrato {registrata.get(c)!r}, ora {attesa.get(c)!r}"
               for c in sorted(set(registrata) | set(attesa))
               if registrata.get(c) != attesa.get(c)]
    return "; ".join(diverse) or "impronte diverse"


def controlla_impronta(cartella: Path, config, percorso_pesi, riproduzione: bool) -> None:
    attesa = impronta(config, percorso_pesi)
    percorso = Path(cartella) / NOME_IMPRONTA
    registrata = (json.loads(percorso.read_text(encoding="utf-8"))
                  if percorso.exists() else None)
    if registrata is not None and registrata != attesa:
        raise CacheIncompatibile(
            f"la registrazione in {cartella} non vale per questi parametri "
            f"({_differenze(registrata, attesa)}). Usa un'altra cartella o eliminala.")
    if registrata is None and riproduzione:
        raise CacheIncompatibile(
            f"nessuna registrazione in {cartella}: prima "
            f"'benchmark --registra-rilevatore'")
