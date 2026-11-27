# Roadmap fino all'estate 2027

Obiettivo: una postazione che sorvegli il bosco nella stagione degli incendi
2027. Oggi VESTA funziona su un portatile e nessuna telecamera reale è
installata. A che punto siamo, in una pagina: [STATO.md](STATO.md).

---

## Cose da fare

Sono nella [bacheca](https://github.com/users/Eyx077/projects/1), divise in *Da fare*, *In corso* e *Fatto*. Ognuna ha
chi la fa (etichetta *Tommaso*, *Claude* o *misura*) e la scadenza (traguardo).
Un lavoro finito chiude la sua attività.

---

## Stagioni

Il vincolo è il calendario: la nebbia di dicembre sul versante si registra solo a
dicembre.

### Inverno 2026-27 (dic-feb): installazione della telecamera

- [ ] Installare la telecamera ordinata con [#17](https://github.com/Eyx077/VESTA/issues/17) (`docs/TELECAMERA.md`)
- [ ] Alimentazione, rete e computer in sede con il programma compilato: almeno
      8 GB di RAM, altrimenti la verifica temporale lavora a 960 px e conferma
      tre incendi su trenta in meno (19 invece di 22)
- [ ] VESTA in funzione con `invio_attivo` disattivato: analizza e registra
      senza inviare allerte, con l'archivio dei fotogrammi acceso ([#21](https://github.com/Eyx077/VESTA/issues/21))
- [ ] Verificare che la telecamera resti a colori di giorno: se all'alba, al
      tramonto o con la nebbia passa al bianco e nero, la barra di stato mostra
      BIANCO E NERO e in quelle ore VESTA non genera allerte
- [ ] Catalogare i falsi positivi del versante con l'esito dell'operatore
      ([#22](https://github.com/Eyx077/VESTA/issues/22)): nebbia, camini, foschia in controluce, polvere, ragnatele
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
- [ ] Scegliere fra le proposte che recuperano incendi (modello temporale di
      Pyronear con i pesi v8.3.0, criterio della luminosità, modello adattato al
      versante) sulle settimane del versante tenute da parte
      ([#44](https://github.com/Eyx077/VESTA/issues/44)). Una proposta si adotta
      con al più 2 falsi allarmi al giorno per telecamera se il recupero è
      provato sul banco sigillato ([#42](https://github.com/Eyx077/VESTA/issues/42)),
      altrimenti 1, come limite superiore al 95%
- [ ] Gli abbruciamenti autorizzati producono fumo reale: gestirli con una
      fascia oraria o una zona esclusa
- [ ] Inviare le allerte a **una sola** persona, che le verifica tutte
- [ ] Comunicare per iscritto alla squadra i limiti di VESTA

**Completata quando** passa una settimana con al più un falso allarme al giorno
per telecamera, ognuno con la causa scritta, e una persona ha verificato ogni
messaggio ricevuto.

### Estate 2027 (giu-set): servizio operativo

- [ ] Inviare le allerte al gruppo
- [ ] Verificare l'avvio automatico dopo un'interruzione reale di corrente
- [ ] Firmare il codice, oppure documentare la procedura per SmartScreen
      (decisione al [#34](https://github.com/Eyx077/VESTA/issues/34))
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
