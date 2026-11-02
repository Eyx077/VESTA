---
name: misura-benchmark
description: Misurare l'effetto di una modifica alla pipeline o ai parametri di VESTA sulle 30 sequenze FIgLib (incendi rilevati, ritardo, falsi allarmi) e confrontarlo con la baseline. Da usare prima di cambiare un valore predefinito, una soglia, la verifica temporale, i pesi, o prima di riportare un numero nei documenti.
---

# Misura sulle 30 sequenze FIgLib

Una modifica che tocca il rilevamento si adotta solo con una misura confrontata con
`misure/baseline_30.csv`. I numeri del README e di CLAUDE.md vengono da lì.

## Preparazione (una volta per contenitore)

1. Le sequenze non stanno nel repository. Scaricarle con i nomi della baseline,
   circa 2 GB, pochi minuti:
   ```
   SEQ=$(tail -n +2 misure/baseline_30.csv | cut -d, -f1 | tr '\n' ' ')
   python3 vesta.py scarica --figlib $SEQ
   ```
2. Registrare una volta le uscite del rilevatore. Sono circa 2,5 ore con 4 core,
   due sequenze alla volta. Lanciarla come attività Bash in sottofondo
   (`run_in_background`, timeout massimo 2 ore), **non** con `nohup`: un processo
   staccato muore quando la sessione resta inattiva.
   ```
   python3 vesta.py benchmark --predefinita --registra-rilevatore \
       --csv <scratchpad>/registrazione_30.csv --confronta misure/baseline_30.csv
   ```
   Se l'attività viene fermata, rilanciare lo stesso comando: le sequenze già
   registrate si rileggono, si calcolano solo quelle mancanti.
   Alla fine il confronto con la baseline deve dare zero differenze. Se ne dà,
   è cambiato qualcosa fra codice, pesi e configurazione, e va capito prima di
   misurare altro.
3. La registrazione sta in `~/VESTA-dati/cache-rilevatore` e si perde con il
   contenitore: le misure vanno fatte nella stessa sessione. Non va mai committata
   (l'hook dei commit la blocca).

## Misurare una variante (circa 2 minuti)

```
python3 vesta.py benchmark --predefinita --da-cache \
    --imposta CHIAVE=VALORE --csv <scratchpad>/variante.csv \
    --confronta misure/baseline_30.csv
```

- `--predefinita` sempre: senza, il benchmark usa la `config.json` del computer.
- `--da-cache` riproduce solo la pipeline. Una modifica che cambia le uscite del
  rilevatore (risoluzione, soglia di inferenza, tasselli, pesi) cambia l'impronta.
  La riproduzione viene rifiutata e serve una nuova registrazione, in un'altra
  cartella `--cache`.
- Per una modifica al codice della pipeline (`temporale.py`), lo stesso comando
  senza `--imposta` dopo la modifica.

## Come leggere il risultato

- Il riepilogo riporta l'intervallo di Wilson degli incendi rilevati, il limite
  superiore di Poisson dei falsi allarmi e il ritardo censurato (un incendio perso
  conta 40 minuti).
- `--confronta` stampa il McNemar esatto: sotto sei incendi discordanti nello
  stesso verso non si arriva a p<0,05. Una differenza di 1-3 incendi indica una
  direzione, non una prova, e va scritto così.
- I falsi allarmi si contano sulle 19,7 ore prima delle ignizioni: zero falsi
  allarmi è compatibile con fino a 3,66 al giorno.
- Le colonne `scartati_*` contano anche i minuti prima dell'ignizione. Per sapere
  dove si ferma un incendio bisogna riprodurre la sequenza e leggere gli esiti dal
  minuto dell'ignizione (`strumenti/collauda.py`, `riproduci`).
- Una variante che recupera incendi ma genera falsi allarmi sulla stessa sequenza
  non "recupera" quell'incendio: va detto sequenza per sequenza.

## Cosa salvare

- Una misura che motiva una decisione va in `misure/<nome>.csv` insieme al suo
  `<nome>.parametri.json`, scritto automaticamente accanto al CSV.
- Le immagini non entrano mai nel repository.
- Se cambia un valore predefinito, rigenerare `misure/baseline_30.csv` con
  `--predefinita`, poi aggiornare i numeri in apertura del README e le note in
  CLAUDE.md che li citano.
- La larghezza di analisi dipende dalla RAM (`larghezza_analisi_consigliata`):
  confrontare solo misure con la stessa `larghezza_analisi` nel file dei parametri.
