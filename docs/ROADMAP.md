# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella stagione degli incendi
2027. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata. A che punto siamo, in una pagina: [STATO.md](STATO.md).

---

## Adesso: VESTA installabile da chi la userà (novembre-dicembre 2026)

Fino a novembre il lavoro è andato quasi tutto in misure. Intanto chi deve
installare VESTA non trova un installatore da scaricare, non riesce a configurare
Telegram dalle istruzioni e trova le impostazioni delicate accanto a quelle
essenziali. Prima di misurare altro, si sistema questo, in ordine:

1. [x] **Ordine nel progetto** (03/11): un solo ramo di lavoro, documenti divisi
   per lettore (README per chi usa VESTA, STATO, MISURE, TECNICA), tolti gli
   strumenti che non servivano.
2. [ ] **L'installatore si scarica da un link.** GitHub lo compila e lo pubblica
   con un pulsante (*Actions → prove → Run workflow*, con la casella del
   rilascio). Prima versione: 2.1.0-alpha, con tutto il lavoro dell'autunno.
3. [x] **Configurazione guidata al primo avvio** (03/11). Telecamera con un
   pulsante *Prova* che mostra l'immagine o spiega l'errore; Telegram con *Trova il
   gruppo*, così il Chat ID non si digita; messaggio di prova; sorveglianza che
   parte già configurata. Da provare sul portatile con una Reolink vera.
4. [x] **Impostazioni protette** (03/11). Le impostazioni misurate stanno in una
   sezione *Avanzate* chiusa, con una conferma prima di salvarle, *Ripristina i
   valori consigliati* e il registro di chi ha cambiato cosa, che finisce anche
   nel rapporto giornaliero. Avvio e accesso automatico si gestiscono da
   Impostazioni; la disinstallazione propone di disattivare l'accesso
   automatico; la Guida non cita più comandi da console; il messaggio di prova
   sta accanto ai campi Telegram. Da provare sul portatile: *Configura* e
   *Disattiva* dell'accesso automatico, e la disinstallazione.
5. [ ] **Prova con chi la userà.** Un volontario installa e configura VESTA da
   solo, mentre qualcuno annota dove si blocca, con la scheda
   [PROVA_VOLONTARIO.md](PROVA_VOLONTARIO.md). Correzioni, poi 2.1.x.

**Fatta quando** un volontario, senza aiuto, installa VESTA dal link, collega una
telecamera e riceve il messaggio di prova nel gruppo Telegram.

---

## Dopo: le misure rimaste in sospeso

- [ ] Contare gli episodi del criterio della luminosità su una telecamera vera
      (Montalbano con FireWeb, skill `raccolta-dal-vivo`, `MODO=richiesta`): almeno
      tre giorni e tre notti. Il perché è in [MISURE.md](MISURE.md#il-criterio-della-luminosità-in-prova).
- [ ] Misurare `SOVRAPPOSIZIONE_IMMOBILE = 0,92`; nella baseline la scadenza
      della verifica temporale non interviene mai: valutare se serve ancora.
- [ ] Confrontare il modello temporale di Pyronear (`pyronear/temporal-model`)
      con la verifica temporale, sulle stesse 30 sequenze con `collauda`: proposto
      il 30/08, mai provato.

---

## Stagioni

Il vincolo è il calendario: la nebbia di dicembre sul versante si registra solo a
dicembre.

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
