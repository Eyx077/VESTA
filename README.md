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
   - **sul PC della postazione** spuntare *Avvia VESTA all'accesso a Windows* e
     *Accedi a Windows automaticamente*: così dopo un'interruzione di corrente
     VESTA riparte da sola. Windows chiede la password dell'utente, che viene
     salvata cifrata. Conviene un utente Windows dedicato alla postazione.
4. Alla fine premere **Avvia VESTA**.

Per **aggiornare** si esegue il programma di installazione della nuova versione:
impostazioni, storico e immagini restano. Per **disinstallare**: Impostazioni di
Windows → App installate → VESTA. I dati restano in `%USERPROFILE%\VESTA-dati`.

---

## Configurare, la prima volta

Tutto si fa nella pagina **Impostazioni** di VESTA, poi **Salva**.

### 1. La telecamera

In *Telecamere*, nel campo *Sorgente*, scrivere l'indirizzo della telecamera.
Per una Reolink (la telecamera consigliata, vedi
[docs/TELECAMERA.md](docs/TELECAMERA.md)):

```
rtsp://UTENTE:PASSWORD@INDIRIZZO-IP:554/h264Preview_01_main
```

L'indirizzo IP si trova nell'app Reolink o nel router. Dopo **Salva**, nella
pagina *Sorveglianza* premere **Ferma sorveglianza** e poi **Avvia
sorveglianza**: deve comparire l'immagine della telecamera. Se compare GUASTO,
l'indirizzo, l'utente o la password sono sbagliati: provarli nel programma VLC
(*Media → Apri flusso di rete*).

*Campo visivo* e *Azimut del centro* servono a scrivere nell'allerta in che
direzione è il fumo. Si possono inserire dopo: come si misurano è spiegato in
[docs/TECNICA.md](docs/TECNICA.md#lazimut).

### 2. Telegram

1. Su Telegram scrivere a **@BotFather**, comando `/newbot`, e scegliere un nome:
   BotFather risponde con il **token**, una riga come `123456789:AA…`.
2. Creare un gruppo, aggiungere il bot e scrivere un messaggio qualsiasi nel
   gruppo.
3. Aprire nel browser `https://api.telegram.org/botTOKEN/getUpdates`, mettendo
   il token al posto di `TOKEN`. Nella pagina cercare `"chat":{"id":` seguito da
   un numero negativo, per esempio `-1001234567890`: è il **Chat ID**, segno
   meno compreso.
4. In Impostazioni → *Notifiche Telegram* inserire token e Chat ID, **spuntare
   "invio attivo"** (senza, le allerte vengono solo registrate) e premere
   **Salva**.
5. In *Sorveglianza* premere **Messaggio di prova**: deve arrivare nel gruppo.

Il token è una password: chi lo conosce può scrivere a nome del bot.

### 3. Il resto può restare com'è

Le altre impostazioni (soglie, filtro temporale, verifica) sono già ai valori
misurati. Cambiarle peggiora quasi sempre il rilevamento: il pulsante
**Ripristina valori predefiniti** le riporta indietro. Se compare l'avviso
"Analisi a tasselli attiva", togliere la spunta: dal 02/11/2026 è spenta perché
fa perdere incendi.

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
| FERMO | la sorveglianza è spenta | premere **Avvia sorveglianza** |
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
