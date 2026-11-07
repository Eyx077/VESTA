---
name: misura-benchmark
description: Misurare l'effetto di una modifica alla pipeline o ai parametri di VESTA sulle 30 sequenze FIgLib (incendi rilevati, ritardo, falsi allarmi) e confrontarlo con la baseline. Da usare prima di cambiare un valore predefinito, una soglia, la verifica temporale, i pesi, o prima di riportare un numero nei documenti.
---

# Misura sulle 30 sequenze FIgLib

Una modifica che tocca il rilevamento si adotta solo con una misura confrontata con
`misure/baseline_30.csv`. I numeri del README e di `.claude/rules/` vengono da lì.

## Preparazione (una volta per computer)

Da sorgente la cartella dati è `~/VESTA-sviluppo`, mai la `VESTA-dati` della
VESTA installata; sul cloud si perde con il contenitore. Le misure lunghe si fanno
in cloud: sul PC il computer non deve andare in sospensione.

1. Le sequenze non stanno nel repository. Scaricarle con i nomi della baseline,
   circa 2 GB, pochi minuti:
   ```
   SEQ=$(tail -n +2 misure/baseline_30.csv | cut -d, -f1 | tr '\n' ' ')
   python vesta.py scarica --figlib $SEQ
   ```
2. Registrare una volta le uscite del rilevatore, in `cache-rilevatore` dentro la
   cartella dati. Se c'è lo zip delle cache preparato il 02/11/2026, basta
   estrarlo lì e saltare questo passo. Altrimenti sono circa 2,5 ore con 4 core,
   due sequenze alla volta:
   ```
   python vesta.py benchmark --predefinita --registra-rilevatore \
       --csv <scratchpad>/registrazione_30.csv --confronta misure/baseline_30.csv
   ```
   - Sul PC si lancia in una volta, come attività Bash in sottofondo o da un
     terminale. Il computer non deve andare in sospensione.
   - Sul cloud un'attività in sottofondo dura al massimo 2 ore: lanciarla con
     `run_in_background` e non con `nohup`, perché un processo staccato muore
     quando la sessione resta inattiva. Se l'attività viene fermata, rilanciare
     lo stesso comando: le sequenze già registrate si rileggono e si calcolano
     solo quelle mancanti.

   Alla fine il confronto con la baseline deve dare zero differenze. Se ne dà,
   è cambiato qualcosa fra codice, pesi e configurazione, e va capito prima di
   misurare altro. La baseline è calcolata su Linux: su Windows una differenza
   può venire dalla decodifica JPEG di OpenCV. Annotare sequenze e minuti, e se
   restano stabili rigenerare la baseline su Windows.
3. La registrazione non va mai committata (l'hook dei commit la blocca).

## Misurare una variante (circa 2-4 minuti)

```
python vesta.py benchmark --predefinita --da-cache \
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
- Per una costante di `temporale.py` senza toccare il codice, `variante.py` in
  questa cartella accetta gli stessi argomenti del benchmark:
  ```
  VARIANTE=SOGLIA_LUMINOSITA_LOCALE:4,APERTURA_MASCHERA:5 \
      python .claude/skills/misura-benchmark/variante.py --predefinita --da-cache \
      --csv <scratchpad>/variante.csv --confronta misure/baseline_30.csv
  ```
  Scrive la variante nel `.parametri.json`. Vale solo per le costanti lette dentro
  le funzioni: i valori predefiniti degli argomenti (`RITARDO_RIFERIMENTO`,
  `PERSISTENZA_K`, `SCADENZA_VERIFICA`) sono fissati all'import, e si cambiano con
  `--imposta` dove esiste un campo di `Config`.

## Come leggere il risultato

- Il riepilogo riporta l'intervallo di Wilson degli incendi rilevati, il limite
  superiore di Poisson dei falsi allarmi e il ritardo censurato (un incendio perso
  conta 40 minuti).
- `--confronta` stampa il McNemar esatto: sotto sei incendi discordanti nello
  stesso verso non si arriva a p<0,05. Una differenza di 1-3 incendi indica una
  direzione, non una prova, e va scritto così.
- I falsi allarmi si contano sulle 19,7 ore prima delle ignizioni: zero falsi
  allarmi è compatibile con fino a 3,66 al giorno.
- Le colonne `*_criterio_luminosita` dicono cosa avrebbe dato il criterio della
  luminosità, che in VESTA è in prova e non invia allerte. Il riepilogo le
  riassume in una riga; il confronto con la baseline usa solo le colonne reali.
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
  `--predefinita`, poi aggiornare i numeri in apertura del README e le regole in
  `.claude/rules/` che li citano.
- La larghezza di analisi dipende dalla RAM (`larghezza_analisi_consigliata`):
  confrontare solo misure con la stessa `larghezza_analisi` nel file dei parametri.
