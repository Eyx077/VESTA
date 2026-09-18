# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella prossima stagione degli
incendi. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata.

Versione interattiva con gli stessi contenuti: https://claude.ai/code/artifact/fae1e5fe-46a0-4fc9-b1d6-ea7c8fa960cf

---

## Prossima attività

**Separare un cespuglio da un fumo che la verifica temporale non vede.**

Riguarda cinque incendi su trenta. Il veto `statico` scatta quando la maschera di
variazione resta vuota, e questo succede sia davanti a un sasso sia davanti a un
pennacchio chiaro contro la foschia: il veto non distingue i due casi, e per
questo non scade mai. È il punto in cui VESTA perde qualcosa di reale.

Quello che è già misurato, e che vincola la ricerca:

- togliere il veto funziona e costa troppo: `modo_verifica=disattivata` porta gli
  incendi da 19 a 28 su 30, e i falsi allarmi da zero a 24,4 per
  telecamera-giorno (`misure/verifica_disattivata_30.csv`). Far scadere il veto
  invece di ignorarlo non è un compromesso: 27 incendi e 19,5 falsi
  (`misure/scadenza_anche_statico_30.csv`);
- cinque dei nove incendi recuperati guadagnano allerte premature **sulla stessa
  sequenza**: quel veto non tratteneva solo incendi;
- abbassare `soglia_verifica` non recupera nessuno dei dodici mancati, perché
  nessuno si è fermato su un punteggio: la risposta era sempre `statico`;
- dimezzare le soglie della verifica dà 24 incendi su 30 con 5 falsi allarmi.

Serve quindi un criterio che guardi qualcosa che il veto oggi non guarda, non una
soglia diversa su quello che già guarda. Con `--da-cache` una variante si prova in
due minuti invece che in due ore e mezzo, quindi il vincolo non è più il calcolo.

**Fatta quando** una variante recupera incendi mantenendo le allerte premature a
zero sulle 19,7 ore di negativo, oppure quando è scritto perché nessuna ci riesce
e cosa servirebbe per deciderlo (immagini del versante reale, verosimilmente).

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
