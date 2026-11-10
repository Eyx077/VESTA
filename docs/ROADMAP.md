# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella stagione degli incendi
2027. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata. A che punto siamo, in una pagina: [STATO.md](STATO.md).

---

## Cose da fare, in ordine di urgenza

Aggiornata al 10/11/2026. **T** è un compito di Tommaso, **C** una sessione di
Claude, che finisce con una PR. Un punto fatto si spunta e resta dov'è, così i
numeri non cambiano.

La parte di Claude sull'installazione è finita: mancano il rilascio e le due
prove, che sono di Tommaso. Per questo le sessioni di Claude passano alle
correzioni e alla versione per l'inverno, e le misure tornano in parallelo.

### Questa settimana, entro il 15/11

1. [ ] **T · Pubblicare la 2.1.0-alpha.** `master` è pronto e la CI è verde:
   `/rilascio` in una sessione di Claude, oppure su GitHub *Actions → prove →
   Run workflow*, ramo `master`, casella *rilascio* spuntata. Finché non c'è, i
   punti 4 e 5 non possono cominciare.
2. [ ] **T · Scegliere la posizione e ordinare la telecamera.** È la decisione
   che blocca l'inverno: nebbia, camini e foschia del versante si registrano
   solo da dicembre a febbraio. Reolink RLC-811A
   ([TELECAMERA.md](TELECAMERA.md)). Con la telecamera servono un alimentatore
   PoE (iniettore o switch 802.3af: controllare se è nella confezione), il cavo
   di rete della lunghezza giusta e, in sede, un PC con Windows a 64 bit e
   almeno 8 GB di RAM. Per scegliere la posizione prima di spendere basta un
   vecchio telefono Android che trasmette in RTSP da una finestra per qualche
   giorno (*Prova senza costi* in TELECAMERA.md).
3. [ ] **C · Reinviare le allerte non consegnate.** Oggi VESTA riprova per 15
   minuti e poi rinuncia, e un riavvio svuota la coda: con la rete assente più
   a lungo l'allerta resta solo nello storico. Va reinviata al ritorno della
   rete e all'avvio, con il ritardo scritto nel messaggio. Lo stesso vale per
   il rapporto giornaliero, che deve anche contare le allerte non consegnate.

### Entro fine novembre

4. [ ] **T · Mezz'ora sul portatile, con l'installatore pubblicato.**
   Aggiornamento sopra la 2.0.11, *Configura* e *Disattiva* dell'accesso
   automatico, disinstallazione con la casella spuntata. Poi la verifica in
   fondo a [SVILUPPO.md](SVILUPPO.md).
5. [ ] **T · Prova con un volontario**, che installa e configura VESTA da solo
   mentre qualcuno annota dove si blocca, con la scheda
   [PROVA_VOLONTARIO.md](PROVA_VOLONTARIO.md). Il repository è privato: a chi
   non ha accesso vanno dati il file su una chiavetta e il README stampato.
   **Riuscita quando** il volontario, senza aiuto, installa VESTA, collega una
   telecamera e riceve il messaggio di prova nel gruppo Telegram.
6. [ ] **C · Archivio dei fotogrammi e controllo dello spazio su disco.** Oggi
   VESTA salva un'immagine solo per le allerte e, al massimo una ogni 10
   minuti, per i fotogrammi scartati dalla verifica temporale. La taratura di
   primavera riesegue l'analisi sulle sequenze intere del versante: serve
   un'opzione che salvi un fotogramma ogni N minuti, con la stima dello spazio
   accanto. Lo spazio libero oggi lo controlla solo il programma di
   installazione: va nel rapporto giornaliero, con un avviso sotto una soglia.
7. [ ] **C · Esito dell'operatore sugli eventi.** Nella pagina Storico ogni
   allerta e ogni scarto si segnano come incendio vero o falso allarme, con la
   causa (nebbia, camino, polvere, abbruciamento). È il catalogo dei falsi
   positivi dell'inverno e il resoconto di fine stagione.
8. [ ] **C · File per l'assistenza con un pulsante.** Uno zip con registro,
   registro delle modifiche e diagnostica, con password e token mascherati e
   mai `config.json`. Oggi la scheda del volontario chiede di copiarli a mano.

### Entro metà dicembre: la versione che va in sede

9. [ ] **C, poi T · 2.1.1-alpha.** Le correzioni uscite dal punto 5 e i punti
   3, 6, 7 e 8. È la versione da installare in sede con la telecamera, con
   `invio_attivo` disattivato (*Inverno*, più sotto). Insieme, una pagina per la
   squadra su cosa VESTA non vede: di notte e in bianco e nero (*Rischi*).

### In parallelo, senza scadenza: le misure

Non dipendono dal portatile né dal volontario. Una per sessione, in cloud
tranne la 11.

10. [ ] **C · Modello temporale di Pyronear** (`pyronear/temporal-model`)
    contro la verifica temporale, sulle stesse 30 sequenze con `collauda`:
    proposto il 30/08, mai provato. Oggi 22 incendi su 30.
11. [ ] **T e C · Criterio della luminosità su Montalbano**, almeno tre giorni
    e tre notti (skill `raccolta-dal-vivo`, `MODO=richiesta`). Sul PC, con
    `ORE=72` e la sospensione disattivata: in cloud il contenitore dura sei ore.
    Il perché è in [MISURE.md](MISURE.md#il-criterio-della-luminosità-in-prova).
12. [ ] **C · `SOVRAPPOSIZIONE_IMMOBILE = 0,92`.** Nella baseline la scadenza
    della verifica temporale non interviene mai: valutare se serve ancora.
13. [ ] **C · Pesi più recenti di Pyronear.** Controllare se ne sono usciti e,
    se sì, misurarli sulle 30 sequenze prima di cambiarli.
14. [ ] **C · Seconda passata sulla sola fascia dell'orizzonte**, dove il fumo
    lontano è piccolo. È un'ipotesi: si prova solo se il punto 10 non recupera
    incendi.

### Prima della primavera, entro febbraio

In primavera le allerte arrivano a una persona che le verifica tutte: questi
punti servono a lei.

15. [ ] **C · Comandi dal telefono.** `/stato` e `/foto` nel gruppo Telegram,
    accettati solo dalla chat configurata: chi riceve un'allerta guarda
    l'immagine di adesso senza andare in sede.
16. [ ] **C · Seguito dell'allerta.** Una seconda immagine dopo qualche minuto,
    o la sequenza dei fotogrammi che hanno fatto scattare la conferma: il fumo
    si riconosce dal movimento.
17. [ ] **C · Password della telecamera con `@ : / ? # %`.** Oggi viene
    rifiutata e va cambiata nell'app Reolink. Si prova a codificarla
    nell'indirizzo, prima con un server RTSP di prova, poi con la Reolink.

### Decisioni di Tommaso, prima dell'estate

18. [ ] **Installatore scaricabile da chi non ha accesso al repository.** Un
    repository pubblico con i soli rilasci lo risolve, ma i pesi di Pyronear
    sono AGPL-3.0: prima leggere [TECNICA.md](TECNICA.md#licenze).
19. [ ] **Firma del codice.** Si decide dopo il punto 5: se il volontario supera
    "Windows ha protetto il PC" con il solo README, basta documentarlo.
20. [ ] **Token Telegram e password della telecamera cifrati** in
    `config.json`, con la protezione di Windows legata all'utente. Il costo: una
    copia di sicurezza non si ripristina su un altro PC.

### Fatto

- [x] **Ordine nel progetto** (03/11): un solo ramo di lavoro, documenti divisi
  per lettore (README per chi usa VESTA, STATO, MISURE, TECNICA), tolti gli
  strumenti che non servivano.
- [x] **Installatore compilato e pubblicato da GitHub** (03/11), con un
  pulsante. Manca solo premerlo: punto 1.
- [x] **Configurazione guidata al primo avvio** (03/11). Telecamera con *Prova
  la telecamera*, Telegram con *Trova il gruppo*, messaggio di prova,
  sorveglianza che parte già configurata. Resta da provare con una Reolink vera.
- [x] **Impostazioni protette** (03/11). Impostazioni misurate sotto *Avanzate*,
  con conferma e *Ripristina i valori consigliati*; registro delle modifiche,
  anche nel rapporto giornaliero; avvio e accesso automatico da Impostazioni.
- [x] **Sviluppo sul PC con un comando** (10/11): `python vesta.py sviluppo`, e
  da sorgente una cartella dati separata, `VESTA-sviluppo`.

---

## Stagioni

Il vincolo è il calendario: la nebbia di dicembre sul versante si registra solo a
dicembre.

### Inverno 2026-27 (dic-feb): installazione della telecamera

- [ ] Installare la telecamera ordinata al punto 2 (`docs/TELECAMERA.md`)
- [ ] Alimentazione, rete e computer in sede con il programma compilato: almeno
      8 GB di RAM, altrimenti la verifica temporale lavora a 960 px e conferma
      tre incendi su trenta in meno (19 invece di 22)
- [ ] VESTA in funzione con `invio_attivo` disattivato: analizza e registra
      senza inviare allerte, con l'archivio dei fotogrammi acceso (punto 6)
- [ ] Verificare che la telecamera resti a colori di giorno: se all'alba, al
      tramonto o con la nebbia passa al bianco e nero, la barra di stato mostra
      BIANCO E NERO e in quelle ore VESTA non genera allerte
- [ ] Catalogare i falsi positivi del versante con l'esito dell'operatore
      (punto 7): nebbia, camini, foschia in controluce, polvere, ragnatele
      sull'obiettivo
- [ ] Contare gli episodi del criterio della luminosità sulla telecamera della
      postazione (pagina Storico), e decidere se adottarlo
- [ ] Definire le zone escluse: strade sterrate, case, ciminiere
- [ ] Valutare una presa smart che spenga e riaccenda il PC quando VESTA resta
      bloccata senza chiudersi, il caso che il riavvio automatico non copre
      (Guida, capitolo 8). Le stazioni Pyronear lo fanno con una presa Shelly.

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
      (decisione al punto 19)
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
