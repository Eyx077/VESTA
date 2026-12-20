---
name: rilascio
disable-model-invocation: true
description: Preparare e pubblicare una nuova versione di VESTA con il programma di installazione scaricabile (numero di versione, note di rilascio, controlli, pulsante di rilascio su GitHub). Da usare quando si chiede di fare un rilascio, una nuova versione, un tag, o di preparare il programma di installazione per la postazione.
---

# Rilascio di una versione

Una versione va sul PC di una postazione che deve sorvegliare senza nessuno
davanti: un difetto si scopre durante un incendio. Il programma di installazione
lo compila e lo pubblica la CI: nessun PC, nessun comando locale.

## 1. Controlli, in una PR verso `master`

- **CI verde su tutti e tre i job** (`prove`, `prove-linux`, `pacchetto`), letta
  con gli strumenti GitHub e non dedotta. Il job `pacchetto` installa il
  programma senza interfaccia, esegue `diagnostica` e lo disinstalla: se è verde,
  il programma di installazione funziona.
- **Misura di riferimento**, se dall'ultima versione sono cambiati la pipeline, i
  valori predefiniti o i pesi: skill `misura-benchmark` con `--predefinita`, e i
  numeri nuovi in `docs/MISURE.md` e nel README.
- **Lock delle librerie**: se si aggiorna (comando nell'intestazione di
  `requisiti-windows.lock.txt`), da solo in un commit, con la CI verde. Una
  versione principale nuova di una libreria va provata, non solo installata.
- **Pesi**: se cambiano, revisione e sha256 in `PESI_DISPONIBILI` insieme, e la
  chiave della cache dei pesi nel job `pacchetto`.

## 2. Numero di versione e note

- `__version__` in `vesta/__init__.py`. Il programma di installazione si chiama
  `VESTA-<versione>-setup.exe`. Una versione con il trattino (`-alpha`) esce come
  pre-rilascio.
- In `CITATION.cff` la stessa versione (una prova lo controlla) e la data di
  pubblicazione in `date-released`.
- `docs/NOTE_DI_RILASCIO.md` diventa il testo del rilascio su GitHub. Va riscritto
  per la nuova versione, per chi usa VESTA e non per chi la sviluppa: cosa cambia
  sulla postazione, in parole semplici, e cosa fare dopo l'aggiornamento.
- Commit di una riga: `VESTA <versione>`.

## 3. Pubblicare

Dopo che la PR è unita in `master`, l'utente, o io se me lo chiede, avvia da
GitHub *Actions → prove → Run workflow*, ramo `master`, casella **rilascio**
spuntata. La CI:
1. rifiuta una versione già pubblicata;
2. compila e prova il programma di installazione, poi lo allega a una bozza di
   rilascio, aggiungendo in fondo alle note la sua impronta SHA-256 (il README
   dice di confrontarla);
3. pubblica la bozza, creando il tag `v<versione>`, solo se sono verdi anche le
   prove su Windows e Linux.

Senza la casella spuntata, o da un altro ramo, *Run workflow* allega solo il
programma di installazione al run (artifact `installatore`, tre giorni): serve a
provarlo prima di un rilascio.

Il programma non è firmato: SmartScreen lo segnala alla prima apertura, e il
README spiega cosa premere.

## 4. Sulla postazione

Da fare con l'utente, davanti alla postazione:
- installare sopra la versione precedente: l'aggiornamento sostituisce la
  cartella, i dati in `VESTA-dati` restano;
- controllare la barra di stato, la pagina Storico (rilevatore in esecuzione, non
  simulato) e un messaggio di prova su Telegram;
- se è attivo l'accesso automatico: un riavvio senza toccare niente deve far
  ripartire VESTA e arrivare il messaggio "ripartita dopo un riavvio".
