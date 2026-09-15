# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella prossima stagione degli
incendi. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata.

Versione interattiva con gli stessi contenuti: https://claude.ai/code/artifact/fae1e5fe-46a0-4fc9-b1d6-ea7c8fa960cf

---

## Prossima attività

**Portare nel repository la riproduzione dalla cache.**

Il 13/09/2026 le uscite del rilevatore sulle 30 sequenze FIgLib sono state
salvate una volta; da quel momento la pipeline si riproduceva in 20 secondi
invece di 90 minuti, con esiti identici fotogramma per fotogramma. Senza cache,
capire perché la verifica temporale scartava i dodici incendi (README, *Limiti
noti*) avrebbe richiesto una giornata di benchmark; con la cache sono bastate
tredici varianti in un pomeriggio. Oggi è uno script temporaneo fuori dal
repository.

Requisiti:

- `benchmark --registra-rilevatore` salva, sequenza per sequenza, la risposta
  del rilevatore a ogni fotogramma;
- `benchmark --da-cache` riproduce solo la pipeline, con la configurazione
  corrente;
- la cache registra l'impronta dei parametri che determinano le uscite del
  rilevatore (pesi, `risoluzione_inferenza`, `analisi_a_tasselli`,
  `lato_tassello`, `soglia_inferenza`, `soglia_iou`) e rifiuta la riproduzione
  se non coincide;
- prima prova: la riproduzione senza modifiche restituisce
  `misure/baseline_30.csv` identica.

Con la cache le altre misure dell'autunno richiedono secondi, e in primavera lo
stesso vale per ogni ciclo di taratura.

**Da evitare:** abbassare `soglia_verifica` per recuperare incendi. Nessuno dei
dodici incendi non rilevati si è fermato sul punteggio della verifica temporale:
la risposta era sempre `statico`, e una soglia più bassa non la modifica.

---

## Stagioni

Il vincolo è il calendario, non il tempo di calcolo. Le sequenze sono già sul
disco e si analizzano in qualsiasi momento; la nebbia di dicembre sul versante
si registra solo a dicembre.

### Autunno 2026 (set-nov): analisi degli incendi non rilevati

- [x] Rimisurare la baseline con i valori predefiniti (13/09: nessuna
      differenza rispetto al 2 settembre, parametri allegati)
- [x] Capire perché la verifica temporale scarta: sempre `statico`, mai per
      punteggio. Quattro cause; la verifica a 2048 px con apertura 3x3 recupera
      un incendio senza falsi allarmi (2.0.10)
- [ ] Portare nel repository la riproduzione dalla cache
- [ ] Il veto `statico` non distingue un cespuglio da un fumo che la verifica
      temporale non vede: trovare un criterio che li separi. Riguarda cinque
      incendi su trenta
- [ ] Misurare `SOVRAPPOSIZIONE_IMMOBILE = 0,92`; nella baseline la scadenza
      della verifica temporale non interviene mai: valutare se serve ancora
- [ ] Ripetere il confronto dell'analisi a tasselli con la soglia predefinita,
      invece di 0,05

**Completata quando** le priorità di lavoro derivano da misure.

### Inverno 2026-27 (dic-feb): installazione della telecamera

- [ ] Acquistare e installare la telecamera (`docs/TELECAMERA.md`)
- [ ] Alimentazione, rete e computer in sede con il programma compilato: almeno
      8 GB di RAM, altrimenti la verifica temporale lavora a 960 px e conferma
      un incendio su trenta in meno
- [ ] VESTA in funzione con `invio_attivo` disattivato: analizza e registra
      senza inviare allerte
- [ ] Verificare che la telecamera resti a colori di giorno: se all'alba, al
      tramonto o con la nebbia passa al bianco e nero, la barra di stato mostra
      BIANCO E NERO e in quelle ore VESTA non genera allerte
- [ ] Catalogare i falsi positivi del versante: nebbia, camini, foschia in
      controluce, polvere, ragnatele sull'obiettivo
- [ ] Definire le zone escluse: strade sterrate, case, ciminiere

**Completata quando** ci sono tre mesi di immagini reali registrate e l'elenco
scritto degli errori di VESTA, con la frequenza di ciascuno.

### Primavera 2027 (mar-mag): validazione

- [ ] Tarare soglie, zone escluse e persistenza su quelle immagini negative,
      rimisurando FIgLib a ogni ciclo
- [ ] Scegliere fra le varianti della verifica temporale che recuperano più
      incendi (soglie dimezzate: 24 su 30 con 5 falsi allarmi su FIgLib) in base
      ai falsi allarmi reali del versante, non a quelli di FIgLib
- [ ] Gli abbruciamenti autorizzati producono fumo reale: gestirli con una
      fascia oraria o una zona esclusa
- [ ] Inviare le allerte a **una sola** persona, che le verifica tutte
- [ ] Comunicare per iscritto alla squadra i limiti di VESTA

**Completata quando** passa una settimana senza falsi allarmi, con una persona
che ha verificato ogni messaggio ricevuto.

### Estate 2027 (giu-set): servizio operativo

- [ ] Inviare le allerte al gruppo
- [ ] Verificare l'avvio automatico dopo un'interruzione reale di corrente
- [ ] Firmare il codice, oppure documentare la procedura per SmartScreen
- [ ] Definire chi controlla la postazione in assenza di chi l'ha realizzata
- [ ] A fine stagione: allerte corrette, falsi allarmi, incendi non rilevati da
      VESTA ma segnalati da altri

**Completata quando** la squadra è intervenuta almeno una volta su un'allerta
di VESTA e a fine stagione esiste un resoconto con i numeri reali.

---

## Rischi

**Cinque incendi su trenta si fermano sul veto `statico`, e le correzioni
provate generano falsi allarmi.** A 2048 px, dimezzare le soglie della verifica
temporale porta gli incendi rilevati da 19 a 24 su 30 e i falsi allarmi da zero
a cinque su 19,7 ore di immagini negative. Se le immagini del versante
confermano quella frequenza, i 19 su 30 attuali sono vicini al massimo
ottenibile dalla verifica temporale senza un nuovo criterio.

**Di notte VESTA non vede il fumo, e non esiste una correzione software:** senza
luce il fumo non è visibile, e molti incendi dolosi iniziano di notte. Con
l'infrarosso attivo la barra di stato mostra BIANCO E NERO ogni sera: la
squadra deve saperlo da dicembre, non scoprirlo a luglio.

**La telecamera non è ancora stata acquistata.** Tutte le attività da dicembre
in poi dipendono da questa decisione, che non è tecnica.
