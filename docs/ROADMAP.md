# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella prossima stagione degli
incendi. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata.

Versione interattiva con gli stessi contenuti: https://claude.ai/code/artifact/fae1e5fe-46a0-4fc9-b1d6-ea7c8fa960cf

---

## Prossima attività

Dal 02/11/2026 lo sviluppo prosegue sul PC locale: la preparazione è in
`docs/SVILUPPO.md`, insieme alle cache del rilevatore già registrate.


**Contare le allerte del criterio della luminosità su una telecamera vera.**

Dal 02/11/2026 VESTA calcola il criterio della luminosità e lo registra nello
storico senza inviare niente. Il criterio è pensato per i cinque incendi su
trenta che si fermano sul veto `statico`. Su FIgLib porta gli incendi da 22 a 24
su 30 senza allerte premature, ma le 19,7 ore di immagini negative sono poche, e
vengono dalla California. Il rischio che FIgLib non misura è un'ombra di nuvola
che passa su un cespuglio, di giorno e a colori.

Prima che arrivi la telecamera della postazione si può usare Montalbano con
FireWeb: una raccolta dal vivo (skill `raccolta-dal-vivo`) con `MODO=richiesta`,
perché il criterio lavora solo con la verifica attiva. Senza un incendio in
corso, ogni episodio è un falso allarme, e la pagina Storico li conta. Sul PC
locale la raccolta non ha il limite di due ore delle sessioni cloud.

FireWeb non è la telecamera della postazione: gira su sette posizioni e la
verifica lì misura poco. Il conteggio dice un ordine di grandezza, non quanto
costerà il criterio sul nostro versante.

**Fatta quando** ci sono almeno tre giorni e tre notti registrati, con gli
episodi del criterio contati per giorno e le loro immagini controllate.

### Come si è arrivati al criterio (02/11/2026)

Il veto `statico` scatta quando la maschera di variazione resta vuota. Succede sia
davanti a un sasso sia davanti a un pennacchio chiaro contro la foschia: il veto
non distingue i due casi, e per questo non scade mai.

Quello che era già misurato, con i tasselli allora attivi:

- togliere il veto funziona e costa troppo: `modo_verifica=disattivata` porta gli
  incendi da 19 a 28 su 30, e i falsi allarmi da zero a 24,4 per
  telecamera-giorno. Far scadere il veto invece di ignorarlo non è un
  compromesso: 27 incendi e 19,5 falsi (`misure/*_tasselli_30.csv`). Senza
  tasselli: 29 e 11,0, 28 e 9,8;
- cinque dei nove incendi recuperati guadagnano allerte premature **sulla stessa
  sequenza**: quel veto non tratteneva solo incendi;
- abbassare `soglia_verifica` non recupera nessuno dei dodici mancati, perché
  nessuno si è fermato su un punteggio: la risposta era sempre `statico`;
- dimezzare le soglie della verifica dà 24 incendi su 30 con 5 falsi allarmi.

**Prima misura, 02/11/2026: la luminosità locale a undici minuti.** Su 28 delle 30
sequenze (le altre due non erano ancora registrate), dalla cache. A ogni veto
`statico` si è misurato, sulla zona della persistenza allargata come nella
verifica, quanto è cambiata la luminosità media rispetto al fotogramma più vecchio
del buffer (11 minuti prima), tolta la variazione dei dintorni. La correlazione
normalizzata, il contrasto e il canale scuro non separano fumo e falsi positivi.
La luminosità li separa in parte: mediana 0,8 sui veti prima dell'ignizione e 2,6
dopo, ma con code che si sovrappongono.

| criterio che toglie il veto (poi scadenza) | incendi | premature |
|---|---|---|
| nessuno (baseline) | 18/28 | 0 |
| luminosità ≥ 3 | 22/28 | 1 (`rm-s`, bianco e nero, notte) |
| ≥ 3, solo a colori | 21/28 | 0 |
| ≥ 3, a colori e non al buio | **20/28** | **0** |
| ≥ 2, a colori | 21/28 | 3 |
| ≥ 5, a colori | 20/28 | 0 |
| ≥ 6, a colori | 19/28 | 0 |

**I numeri da soli ingannano: due "recuperi" su quattro erano falsi.** `rm-e` era
un lampione di 19×14 pixel alle 21, dopo l'ignizione e quindi contato come
rilevato; `rm-s` le luci della città su un'immagine in bianco e nero. Restano
`bm-e` (riquadro sul pennacchio) e `pi-e` (riquadro accanto a una macchia di fumo
all'orizzonte), più alcuni ritardi più brevi (`tp-s` da 19 a 12 minuti, `rm-w` da
13 a 8). Due incendi su 28 danno p = 0,5 al McNemar: una direzione, non una prova.
La soglia è stata scelta sugli stessi dati su cui è misurata, e la finestra senza
falsi allarmi è stretta (a 2 compaiono già). Con l'allerta subito invece che dopo
la scadenza servono soglie da 6 in su: a 4 le premature sono quattro.

Su una telecamera vera il rischio è un'ombra di nuvola che passa su un cespuglio a
colori di giorno: è la misura che FIgLib non può dare. Da qui la proposta di
registrare il criterio nello storico senza che decida niente, e di adottarlo solo
con i dati del versante.

**Seconda misura, stesso giorno: senza tasselli e con il criterio insieme**, sulle
30 sequenze. Senza tasselli la baseline sale da 19 a 22 incendi, ed è diventata
il valore predefinito (`misure/baseline_30.csv` contro `misure/tasselli_30.csv`).
Aggiungendo il criterio della
luminosità (≥ 3, a colori, non al buio) si arriva a **24 su 30, zero premature**,
ritardo censurato 18,2 minuti. I due in più sono `pi-e` e `bh-w` del 2023, e
`bh-w` è il caso per cui il criterio è nato: un pennacchio chiaro ben visibile
sopra una foschia già desaturata, mai confermato dalla verifica. Con la soglia a 4
nessuno dei due viene recuperato: il risultato dipende da un'unità di soglia.
Per questo il criterio è in VESTA solo in prova. Il benchmark lo misura nelle
colonne `*_criterio_luminosita`, che riproducono la variante sequenza per
sequenza.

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
- [x] Portare nel repository la riproduzione dalla cache (17/09:
      `--registra-rilevatore` e `--da-cache`; 149,2 minuti contro 2,1, CSV
      identico alla baseline)
- [x] Il veto `statico` non distingue un cespuglio da un fumo che la verifica
      temporale non vede: trovare un criterio che li separi (02/11: criterio
      della luminosità, 24 incendi su 30 senza premature, registrato nello
      storico senza inviare allerte)
- [ ] Contare le allerte del criterio della luminosità su Montalbano
      (prossima attività)
- [ ] Misurare `SOVRAPPOSIZIONE_IMMOBILE = 0,92`; nella baseline la scadenza
      della verifica temporale non interviene mai: valutare se serve ancora
- [x] Ripetere il confronto dell'analisi a tasselli con la soglia predefinita,
      invece di 0,05 (02/11: senza tasselli 22 incendi su 30 contro 19, zero
      premature, un tredicesimo del calcolo; tasselli spenti per
      impostazione predefinita)

**Completata quando** le priorità di lavoro derivano da misure.

### Inverno 2026-27 (dic-feb): installazione della telecamera

- [ ] Acquistare e installare la telecamera (`docs/TELECAMERA.md`)
- [ ] Alimentazione, rete e computer in sede con il programma compilato: almeno
      8 GB di RAM, altrimenti la verifica temporale lavora a 960 px e conferma
      tre incendi su trenta in meno (19 invece di 22)
- [ ] VESTA in funzione con `invio_attivo` disattivato: analizza e registra
      senza inviare allerte
- [ ] Verificare che la telecamera resti a colori di giorno: se all'alba, al
      tramonto o con la nebbia passa al bianco e nero, la barra di stato mostra
      BIANCO E NERO e in quelle ore VESTA non genera allerte
- [ ] Catalogare i falsi positivi del versante: nebbia, camini, foschia in
      controluce, polvere, ragnatele sull'obiettivo
- [ ] Contare gli episodi del criterio della luminosità sulla telecamera della
      postazione (pagina Storico), e decidere se adottarlo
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

**Otto incendi su trenta non vengono rilevati, e le correzioni provate sono
fragili o generano falsi allarmi.** Dimezzare le soglie della verifica temporale
(misurato con i tasselli) porta gli incendi da 19 a 24 su 30 e i falsi allarmi da
zero a cinque su 19,7 ore di immagini negative. Il criterio della luminosità
porta la baseline senza tasselli da 22 a 24 senza falsi allarmi, ma con
un'unità di soglia in più non recupera niente. Se le immagini del versante
smentiscono il criterio, i 22 su 30 attuali sono vicini al massimo ottenibile
dalla verifica temporale.

**Di notte VESTA non vede il fumo, e non esiste una correzione software:** senza
luce il fumo non è visibile, e molti incendi dolosi iniziano di notte. Con
l'infrarosso attivo la barra di stato mostra BIANCO E NERO ogni sera: la
squadra deve saperlo da dicembre, non scoprirlo a luglio.

**La telecamera non è ancora stata acquistata.** Tutte le attività da dicembre
in poi dipendono da questa decisione, che non è tecnica.
