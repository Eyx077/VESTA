---
paths:
  - "strumenti/benchmark.py"
  - "strumenti/collauda.py"
  - "strumenti/cache_rilevatore.py"
  - "strumenti/statistica.py"
  - "misure/**"
  - "docs/MISURE.md"
  - ".claude/skills/misura-benchmark/**"
---

# Misure e benchmark

- Il benchmark scrive il CSV una riga per sequenza, con `flush()`: un'esecuzione
  dura ore. Accanto salva `<nome>.parametri.json`.
- Il benchmark usa la `config.json` del computer. Per rigenerare
  `misure/baseline_30.csv` serve `--predefinita`.
- Un parametro aggiunto dopo una misura va anche in `PARAMETRI_AGGIUNTI`
  (`strumenti/benchmark.py`), con il valore che riproduce il comportamento di
  prima.
- `riproduci()` (`strumenti/collauda.py`) deve applicare ogni chiave di
  `PARAMETRI_MISURA`, tolte quelle del rilevatore: una prova lo controlla.
- `--registra-rilevatore` salva le uscite ONNX in `cache-rilevatore` e
  `--da-cache` riproduce la sola pipeline (circa 2 minuti invece di 2,5 ore).
  L'impronta della cache copre risoluzione, soglie del rilevatore, tasselli e
  sha256 dei pesi, ma non `soglia_rilevamento` né `larghezza_analisi`, di
  proposito. Un fotogramma mancante dalla cache è un errore. Ogni sequenza si
  scrive con `os.replace`, e una registrazione interrotta riparte da quelle
  mancanti.
- `larghezza_analisi_consigliata()` dipende dalla RAM, quindi `parametri()`
  registra la larghezza effettiva.
- Le colonne `scartati_*` contano anche i minuti prima dell'ignizione.
