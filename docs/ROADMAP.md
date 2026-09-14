# Rotta per l'estate 2027

Traguardo: una postazione che sorveglia il bosco alla prossima stagione degli
incendi. Oggi VESTA gira su un portatile e non c'e' nessuna telecamera vera.

Versione a schermo, con le stesse cose: https://claude.ai/code/artifact/fae1e5fe-46a0-4fc9-b1d6-ea7c8fa960cf

---

## Il prossimo lavoro

**Portare nel repository il rigioco dalla cache.**

Il 13/09/2026 le uscite della rete sulle 30 sequenze FIgLib sono state salvate
una volta, e da li' la pipeline si e' rigiocata in 20 secondi invece di 90
minuti, con esiti identici fotogramma per fotogramma. Senza, capire perche' B
scartava i dodici incendi (README, *Limiti dichiarati*) sarebbe costato una
giornata di benchmark; con, sono bastate tredici varianti in un pomeriggio. Oggi
e' uno script usa e getta fuori dal repository.

Cosa deve fare:

- `benchmark --registra-rete` salva, sequenza per sequenza, cosa ha risposto la
  rete a ogni fotogramma;
- `benchmark --da-cache` rigioca solo la pipeline, con la config del momento;
- la cache porta l'impronta di quello che decide le uscite della rete (pesi,
  `imgsz`, `tiling`, `tile_lato`, `conf_rilevatore`, `iou`) e si rifiuta di
  rigiocare se non coincide;
- la prima prova: rigiocata senza modifiche, ridà `misure/baseline_30.csv`
  identica.

Con quello in mano le altre misure d'autunno costano secondi, e in primavera
ogni giro di taratura pure.

**Da non fare:** abbassare `soglia_verifica_b` per recuperare incendi. Nessuno
dei dodici mancati e' morto sul punteggio di B: la verifica rispondeva sempre
`statico`, e una soglia piu' bassa non cambia quella risposta.

---

## Le stagioni

Il calendario e' la risorsa scarsa, non il tempo di calcolo. Le sequenze sono
gia' sul disco e si analizzano in qualunque momento. La nebbia di dicembre sul
versante si raccoglie a dicembre.

### Autunno 2026 (set-nov) -- Capire i dodici

- [x] Rimisurare la baseline coi valori di fabbrica (13/09: zero differenze
      rispetto al 2 settembre, parametri allegati)
- [x] Perche' B dice no: sempre `statico`, mai il punteggio. Quattro cause, e
      B a 2048 px con apertura 3x3 ne recupera uno senza falsi allarmi (2.0.10)
- [ ] Il rigioco dalla cache nel repository
- [ ] Il veto `statico` non distingue un cespuglio da un fumo che B non vede:
      cercare una prova che li separi. Sono sei incendi su trenta
- [ ] Misurare `SOVRAPPOSIZIONE_IMMOBILE = 0,92`; la scadenza di B nella
      baseline non scatta mai, capire se serve ancora
- [ ] Rifare il confronto tiling alla soglia di serie, non a 0,05

**Fatto se:** so su cosa lavorare invece di indovinare.

### Inverno 2026-27 (dic-feb) -- L'occhio

- [ ] Comprare e montare la telecamera (`docs/TELECAMERA.md`)
- [ ] Corrente, rete, il PC in sede col pacchetto compilato: almeno 8 GB, o B
      lavora a 960 px e conferma un incendio su trenta in meno
- [ ] VESTA accesa con `invio_reale` spento: guarda, registra, non avvisa
- [ ] La telecamera resta a colori di giorno: se all'alba, al tramonto o con la
      nebbia passa in bianco e nero, la fascia dice SENZA COLORE e in quelle
      ore VESTA non allerta
- [ ] Il catalogo dei falsi positivi del versante: nebbia, camini, foschia in
      controluce, polvere, ragnatele sull'obiettivo
- [ ] Le zone da ignorare: strada bianca, case, ciminiere

**Fatto se:** ci sono tre mesi di cielo vero registrati e l'elenco scritto di
cosa ha fatto sbagliare VESTA, con quante volte.

### Primavera 2027 (mar-mag) -- Fidarsi

- [ ] Tarare soglie, maschere e persistenza su quei negativi, rimisurando
      FIgLib a ogni giro
- [ ] Scegliere fra le varianti di B che recuperano piu' incendi (soglie a
      meta': 24 su 30 con 5 falsi allarmi su FIgLib) guardando i falsi
      allarmi veri del versante, non quelli di FIgLib
- [ ] Gli abbruciamenti autorizzati *sono* fumo: finestra oraria o zona
- [ ] Allerte accese verso **una** persona sola, che le verifica tutte
- [ ] Scrivere alla squadra cosa VESTA non fa

**Fatto se:** una settimana senza un falso allarme, con una persona che ci ha
messo la faccia su ogni messaggio arrivato.

### Estate 2027 (giu-set) -- In servizio

- [ ] Allerte al gruppo
- [ ] Blackout: avvio automatico provato staccando la corrente davvero
- [ ] Firmare il codice, o scrivere le istruzioni per SmartScreen
- [ ] Chi guarda la postazione quando chi l'ha costruita non c'e'
- [ ] A fine stagione: quante allerte vere, quante false, quanti incendi che
      VESTA non ha visto e qualcun altro si'

**Fatto se:** la squadra e' uscita almeno una volta su un'allerta di VESTA, e a
fine stagione c'e' il verbale coi numeri veri.

---

## Cosa puo' far saltare il piano

**Sei incendi su trenta si perdono sul veto `statico`, e le correzioni provate
costano falsi allarmi.** A 2048 px, le soglie di B a meta' portano gli incendi
da 19 a 24 su 30 e i falsi allarmi da zero a cinque su 19,7 ore di negativo.
Se i negativi del versante confermano quel ritmo, i 19 su 30 di oggi sono
vicini al massimo che B puo' dare senza una prova nuova.

**Di notte VESTA e' cieca e non c'e' niente da correggere:** senza luce il fumo
non si vede, e diversi inneschi dolosi sono notturni. Con l'infrarosso acceso la
fascia diventa rossa ogni sera (SENZA COLORE): alla squadra va detto a dicembre
che e' voluto, non a luglio.

**Nessuno ha ancora comprato la telecamera.** Tutto quello che sta da dicembre
in poi aspetta quella decisione, e non e' una decisione tecnica.
