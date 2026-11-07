# VESTA (alpha)

VESTA guarda le immagini di una o più telecamere fisse, fino a sei, e avvisa su
Telegram quando vede il fumo di un incendio boschivo. Il messaggio contiene la
foto, la direzione e il nome della telecamera. Analizza un fotogramma al minuto e
conferma il fumo su più minuti prima di avvisare, per non mandare falsi allarmi.

Funziona su un normale PC Windows, senza scheda grafica, senza servizi cloud e
senza account.

**Cosa aspettarsi.** Su 30 incendi reali di prova VESTA ne ha riconosciuti 22,
con un ritardo medio di 13 minuti, e nessun falso allarme su quasi 20 ore di
immagini senza incendi. Non vede il fumo di notte né nelle immagini in bianco e
nero. **Non sostituisce chi sorveglia**: ogni allerta va verificata prima di
inviare una squadra. I dettagli sono in [docs/MISURE.md](docs/MISURE.md).

---

## Installare

**Serve:** Windows 10 o 11 a 64 bit, e almeno 8 GB di RAM. Con meno memoria
VESTA funziona ma riconosce meno incendi (19 su 30 invece di 22). La connessione
a internet serve solo per mandare i messaggi Telegram.

1. **Scaricare il programma di installazione** `VESTA-<versione>-setup.exe`
   (circa 200 MB) dall'ultima versione:
   <https://github.com/Eyx077/VESTA/releases/latest>.
   Il repository è privato: chi non ha accesso riceve il file da chi gestisce
   VESTA.
2. **Aprirlo.** Windows mostra "Windows ha protetto il PC", perché il programma
   non è firmato. Premere **Ulteriori informazioni**, poi **Esegui comunque**.
3. **Seguire la procedura**, in cinque passi:
   - la cartella: va bene quella proposta, e non servono i permessi di
     amministratore;
   - i collegamenti sul desktop e nel menu Start;
   - *Avvia VESTA all'accesso a Windows* e *Accedi a Windows automaticamente*,
     già spuntate: **sul PC della postazione** lasciarle, così dopo
     un'interruzione di corrente VESTA riparte da sola; su un PC personale
     toglierle. Windows chiede la password dell'utente, che viene salvata
     cifrata. Conviene un utente Windows dedicato alla postazione. Si cambiano
     anche dopo, in Impostazioni → *Avvio con Windows*.
4. Alla fine premere **Avvia VESTA**: si apre la configurazione guidata.

Per **aggiornare** si esegue il programma di installazione della nuova versione:
impostazioni, storico e immagini restano, e le scelte sull'avvio automatico
vengono riproposte. Per **disinstallare**: Impostazioni di Windows → App
installate → VESTA. Se l'accesso automatico a Windows è attivo, la
disinstallazione propone di disattivarlo: senza VESTA il PC continuerebbe a
entrare senza password. I dati restano in `%USERPROFILE%\VESTA-dati`.

---

## Configurare, la prima volta

Al primo avvio si apre la **configurazione guidata**: cinque passi, circa cinque
minuti. Si riapre quando serve da **Impostazioni → Configurazione guidata**.

Prima di cominciare servono:
- **l'indirizzo IP, l'utente e la password della telecamera**, dall'app Reolink,
  con il PC collegato alla stessa rete della telecamera;
- **un telefono con Telegram**;
- se c'è, **una bussola**, anche quella del telefono.

### 1. La telecamera

Per una Reolink (la telecamera consigliata, vedi
[docs/TELECAMERA.md](docs/TELECAMERA.md)) si scrivono indirizzo IP, utente e
password, poi si preme **Prova la telecamera**: compare l'immagine che VESTA
riceve. **Prima va attivato RTSP** nell'app Reolink: impostazioni della
telecamera, Rete, Avanzate, Impostazioni porta. La password non deve contenere
`@ : / ? # %` né spazi.

Se la prova non riesce, il messaggio dice perché: l'IP non risponde, RTSP è
spento, oppure utente o password sono sbagliati. Per un'altra marca si sceglie
*Altra telecamera* e si scrive l'indirizzo RTSP completo, che si può provare
prima nel programma VLC (*Media → Apri flusso di rete*).

La *telecamera pubblica del Montalbano* serve solo a vedere VESTA al lavoro
prima di avere una telecamera propria.

### 2. La direzione

*Campo visivo* e *direzione del centro* servono a scrivere nell'allerta da che
parte è il fumo. Ci si mette dietro la telecamera e si punta la bussola verso il
centro dell'immagine. Si può fare dopo: come si misurano è spiegato in
[docs/TECNICA.md](docs/TECNICA.md#lazimut).

### 3. Telegram

1. Su Telegram scrivere a **@BotFather**, comando `/newbot`, e scegliere un nome:
   BotFather risponde con il **token**, una riga come `123456789:AA…`. Incollarlo
   e premere **Controlla**.
2. Aggiungere il bot al gruppo della squadra e premere **Trova il gruppo**.
3. Premere **Invia messaggio di prova**: deve arrivare nel gruppo.

Il token è una password: chi lo conosce può scrivere a nome del bot. Dopo, il
token e il gruppo si cambiano in Impostazioni → *Notifiche Telegram*, dove
**Invia messaggio di prova** prova i valori scritti prima di salvarli.

Alla fine **Salva e avvia** fa partire la sorveglianza. Finché la configurazione
non è completata la barra in alto mostra FERMO.

<details>
<summary>Senza la configurazione guidata</summary>

In Impostazioni → *Telecamere*, campo *Sorgente*:
`rtsp://UTENTE:PASSWORD@INDIRIZZO-IP:554/Preview_01_main` (alcuni modelli
Reolink vogliono `h264Preview_01_main` o `h265Preview_01_main`). In *Notifiche
Telegram*: token, Chat ID (il numero negativo che segue `"chat":{"id":` nella
pagina `https://api.telegram.org/botTOKEN/getUpdates`) e la spunta *invio
attivo*. Poi **Salva**, e in *Sorveglianza* **Ferma** e **Avvia sorveglianza**.

</details>

### Impostazioni avanzate

Soglie, intervallo, filtro temporale e verifica sono già ai valori misurati su 30
incendi reali, e stanno sotto **Mostra impostazioni avanzate**, chiuse. Cambiarle
peggiora quasi sempre il rilevamento:
- da chiuse, una riga dice quante sono diverse dai valori consigliati;
- prima di salvarle VESTA chiede conferma;
- **Ripristina i valori consigliati** le riporta tutte indietro, comprese quelle
  scelte per una singola telecamera.

Ogni modifica alle impostazioni, avanzata o no, finisce nel **registro delle
modifiche** (in fondo alle avanzate) con l'utente di Windows, e nel rapporto
giornaliero su Telegram, con ⚠️ se riguarda un valore misurato, l'invio delle
allerte o la sospensione delle notifiche.

Se compare l'avviso "Analisi a tasselli attiva", togliere la spunta: dal
02/11/2026 è spenta perché fa perdere incendi.

---

## Usare VESTA

La barra in alto dice in che stato è la sorveglianza. Se ci sono più telecamere
mostra la peggiore.

| stato | cosa vuol dire | cosa fare |
|---|---|---|
| NORMALE | sorveglia, nessun fumo | niente |
| IN OSSERVAZIONE | ha visto qualcosa più volte nello stesso punto e lo sta seguendo | guardare l'immagine |
| ALLERTA | ha mandato l'allerta su Telegram | verificare con gli occhi o al telefono, poi decidere |
| IN AVVIO | aspetta la prima immagine | attendere qualche minuto |
| GUASTO | la telecamera non risponde, oppure manca il modello | controllare telecamera e rete; il messaggio spiega la causa |
| FERMO | la sorveglianza è spenta | premere **Avvia sorveglianza**; la prima volta si apre la configurazione guidata |
| BUIO / BIANCO E NERO | immagine scura o senza colori: le allerte automatiche non partono | normale di notte; di giorno controllare la telecamera |
| NOTIFICHE SOSPESE | analizza ma non manda messaggi | **Riattiva notifiche** quando serve |

Ogni giorno, all'ora scelta, VESTA manda un **rapporto giornaliero** su Telegram.
**Se il rapporto non arriva, VESTA è ferma**: controllare il PC.

**Segnalazione manuale.** Se qualcuno vede il fumo nell'immagine prima di VESTA,
il pulsante *Segnalazione manuale* manda subito l'allerta: si disegna un
rettangolo sul fumo e si preme *Invia segnalazione*.

La pagina **Storico** elenca tutto quello che VESTA ha visto, con le immagini.
La pagina **Guida** spiega ogni funzione dentro il programma.

---

## Limiti da conoscere

- **Di notte VESTA non vede il fumo**, e molti incendi iniziano di notte.
- **Con l'immagine in bianco e nero** (infrarosso notturno, alcune telecamere
  all'alba) non partono allerte automatiche: la barra mostra BIANCO E NERO.
- **Non riconosce tutti gli incendi**: 8 su 30 nella prova, soprattutto fumo
  chiaro contro la foschia.
- **Falsi allarmi possibili**: nebbia, nuvole basse, polvere di strade
  sterrate, abbruciamenti autorizzati, camini. Le *zone escluse* in Impostazioni
  servono a ignorare i punti fissi che ingannano VESTA.

---

## Per chi sviluppa

- [docs/STATO.md](docs/STATO.md): **da leggere per primo**. A che punto è il
  progetto, cosa si fa adesso e dove sta ogni cosa.
- [docs/ROADMAP.md](docs/ROADMAP.md): le priorità, in ordine.
- [docs/TECNICA.md](docs/TECNICA.md): come funziona dentro, programma compilato,
  licenze.
- [docs/MISURE.md](docs/MISURE.md): tutte le misure, con i file in `misure/`.
- [docs/TELECAMERA.md](docs/TELECAMERA.md): quale telecamera comprare.
- [docs/FIREWEB.md](docs/FIREWEB.md): prove con la telecamera pubblica di
  Montalbano.
- [CLAUDE.md](CLAUDE.md): comandi e regole per lo sviluppo con Claude Code.

Codice di VESTA: uso libero. I pesi del modello Pyronear inclusi nel programma
sono AGPL-3.0, e Qt è LGPL-3.0: prima di distribuire VESTA fuori dalla VAB sez.
C.M. leggere [docs/TECNICA.md](docs/TECNICA.md#licenze).
