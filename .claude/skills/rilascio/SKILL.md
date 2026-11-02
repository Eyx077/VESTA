---
name: rilascio
description: Preparare una nuova versione di VESTA da installare su una postazione (numero di versione, controlli, lock delle librerie, misura di riferimento, programma di installazione). Da usare quando si chiede di fare un rilascio, una nuova versione, un tag, o di preparare il programma di installazione per la postazione.
---

# Rilascio di una versione

Una versione va sul PC di una postazione che deve sorvegliare senza nessuno
davanti: un difetto si scopre durante un incendio. Ogni passo qui sotto ha già
evitato, o causato, un guasto.

## Prima del numero di versione

1. **CI verde su tutti e tre i job** (`prove`, `prove-linux`, `pacchetto`)
   per il commit da rilasciare, letta con gli strumenti GitHub e non dedotta. Il
   job Linux deve uscire con 0: un conteggio tutto superato non basta.
2. **Prove locali**: `python vesta.py prove` con codice di uscita 0. Riferimento
   in CLAUDE.md, da aggiornare se il numero di prove è cambiato.
3. **Misura di riferimento**, se dall'ultima versione è cambiato qualcosa nella
   pipeline, nei valori predefiniti o nei pesi: skill `misura-benchmark`, con
   `--predefinita`. Se i numeri cambiano, rigenerare `misure/baseline_30.csv` e
   aggiornare il README (apertura e "Prestazioni misurate") con i numeri e i loro
   intervalli, non con frasi qualitative.
4. **Lock delle librerie**: decidere se aggiornarlo. Il comando è nell'intestazione
   di `requisiti-windows.lock.txt`, con `--upgrade`. Se si aggiorna, il lock va
   committato da solo, la CI deve tornare verde e le librerie nuove vanno
   guardate una per una: una versione principale nuova, come OpenCV 5 o PySide6
   6.12, va provata e non solo installata.
5. **Pesi**: se cambiano, revisione e sha256 in `PESI_DISPONIBILI` insieme, e la
   chiave della cache dei pesi nel job `pacchetto`.

## Il numero di versione

- Sta in `vesta/__init__.py` (`__version__`) e nel nome del programma di
  installazione citato nel README (`VESTA-<versione>-setup.exe`).
- Commit di una riga: `VESTA <versione>`.
- Il tag (`v<versione>`, annotato, messaggio `VESTA <versione>`) lo crea e lo
  spinge l'utente, o io solo se me lo chiede esplicitamente.

## Il programma di installazione

- Si compila su Windows con `python vesta.py compila`, che installa senza
  interfaccia in una cartella temporanea, esegue `diagnostica` e disinstalla. Sul
  PC locale lo si esegue direttamente, nel clone di sviluppo e con l'albero pulito.
  Dal cloud non si può: si prende dal job `pacchetto`.
- La revisione del pacchetto non deve finire con `-dirty`: vuol dire modifiche
  tracciate non committate al momento della build.
- `vesta/_revisione_build.py` non deve restare nell'albero dopo la build (una prova
  lo controlla).
- Il programma non è firmato: Windows SmartScreen lo segnala alla prima apertura.
  Se l'antivirus mette in quarantena un file, la causa è descritta in `VESTA.spec`.

## Sulla postazione

Da fare con l'utente, davanti alla postazione:
- installare sopra la versione precedente (l'aggiornamento sostituisce la
  cartella, i dati in `VESTA-dati` restano);
- controllare la barra di stato, la pagina Storico (rilevatore in esecuzione, non
  simulato) e un messaggio di prova su Telegram;
- se è attivo l'accesso automatico: un riavvio senza toccare niente deve far
  ripartire VESTA e arrivare il messaggio "ripartita dopo un riavvio".
