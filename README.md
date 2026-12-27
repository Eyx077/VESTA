<div align="center">

<img src="docs/schermate/intestazione.png" alt="VESTA, rilevamento precoce degli incendi boschivi" width="100%">

[![prove](https://github.com/Eyx077/VESTA/actions/workflows/prove.yml/badge.svg?branch=master)](https://github.com/Eyx077/VESTA/actions/workflows/prove.yml)
![stato](https://img.shields.io/badge/stato-alpha-e08a00)
![sistema](https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4)
![Python](https://img.shields.io/badge/Python-3.12-3776ab)
[![licenza](https://img.shields.io/badge/licenza-AGPL--3.0--only-blue)](LICENSE)

[Come funziona](#come-funziona) •
[Installare](#installare) •
[Configurare](#configurare-la-prima-volta) •
[Usare](#usare-vesta) •
[Limiti](#limiti-da-conoscere)

</div>

---

VESTA guarda le immagini di una o più telecamere fisse, fino a sei, e avvisa su
Telegram quando vede il fumo di un incendio boschivo. Il messaggio contiene la
foto, la direzione e il nome della telecamera. Funziona su un normale PC Windows,
senza scheda grafica, senza servizi cloud e senza account.

<p align="center">
  <img src="docs/schermate/sorveglianza.png" alt="La finestra di VESTA durante un'allerta" width="100%">
  <br>
  <sub>VESTA su immagini d'archivio di un incendio reale (Boucher Hill, California, 10 giugno 2019): allerta 10 minuti dopo la comparsa del fumo. È una prova con la riproduzione accelerata e Telegram spento, non una sorveglianza dal vivo.</sub>
  <br>
  <sub>Data courtesy of HPWREN, University of California San Diego (<a href="https://www.hpwren.ucsd.edu/">hpwren.ucsd.edu</a>), <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>. HPWREN data are not intended to be used as a decision-making tool, or as a replacement for such tools.</sub>
</p>

## In numeri

Misure su 30 incendi reali. I dettagli sono in [docs/MISURE.md](docs/MISURE.md).

<div align="center">

| 🔥 incendi riconosciuti | ⏱️ ritardo medio | ✅ falsi allarmi | 📷 telecamere |
|:---:|:---:|:---:|:---:|
| **22 su 30** | **13 minuti** | **0** in quasi 20 ore | **fino a 6** |

</div>

> [!IMPORTANT]
> VESTA **non sostituisce chi sorveglia**: ogni allerta va verificata prima di
> inviare una squadra. Non vede il fumo di notte né nelle immagini in bianco e nero.

## Come funziona

```mermaid
flowchart LR
    A["📷 Telecamera<br/>1 fotogramma al minuto"] --> B["🔎 Modello<br/>cerca il fumo"]
    B --> C["⏳ Persistenza<br/>stesso punto, più volte"]
    C --> D["📈 Verifica temporale<br/>il fumo cresce e sale?"]
    D --> E["📲 Allerta Telegram<br/>foto e direzione"]
```

| | |
|---|---|
| 🖥️ **Tutto sul PC** | nessun cloud, nessun account |
| 🧭 **Direzione del fumo** | l'allerta dice da che parte guardare |
| ✋ **Segnalazione manuale** | chi vede il fumo per primo manda subito l'allerta |
| 💓 **Rapporto giornaliero** | se non arriva, VESTA è ferma |
| 🗂️ **Storico** | tutto quello che ha visto, con le immagini |

---

## Installare

**Serve:** Windows 10 o 11 a 64 bit, e almeno 8 GB di RAM. Con meno memoria
VESTA funziona ma riconosce meno incendi (19 su 30 invece di 22). La connessione
a internet serve solo per mandare i messaggi Telegram.

1. **Procurarsi il programma di installazione** `VESTA-<versione>-setup.exe`
   (circa 200 MB). Si scarica dalla [pagina dei rilasci](https://github.com/Eyx077/VESTA/releases),
   alla voce *Assets* della versione più recente. È l'unica fonte ufficiale: le
   note del rilascio riportano l'impronta SHA-256, da confrontare con quella che
   dà PowerShell, `Get-FileHash .\VESTA-<versione>-setup.exe`.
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

**Senza internet** le allerte e i rapporti non vanno persi: VESTA li invia
appena la rete torna, anche dopo un riavvio, con scritto di quanto sono in
ritardo. Dopo un giorno smette di riprovare.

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

Si comincia da [docs/STATO.md](docs/STATO.md), che dice a che punto è il
progetto e dove sta ogni documento.

| documento | contenuto |
|---|---|
| [TECNICA](docs/TECNICA.md) | funzionamento, programma compilato, licenze |
| [MISURE](docs/MISURE.md) | prove e risultati |
| [TELECAMERA](docs/TELECAMERA.md) | quale telecamera usare |
| [SVILUPPO](docs/SVILUPPO.md) | preparare il PC di sviluppo |
| [ROADMAP](docs/ROADMAP.md) | stagioni e rischi |
| [TUTELA](docs/TUTELA.md) | licenza, attribuzione, marchio e cosa non si può impedire |

Contributi: [CONTRIBUTING.md](CONTRIBUTING.md). Vulnerabilità:
[SECURITY.md](SECURITY.md), mai nelle issue pubbliche.

## Licenza

Copyright (c) 2026 Tommaso Pieri. Il codice di VESTA è software libero sotto
[AGPL-3.0-only](LICENSE), senza alcuna garanzia, con il
[permesso e i termini aggiuntivi](ECCEZIONE_AGPL.md) della sezione 7. Chi
distribuisce VESTA, anche modificata, deve:
- dare anche il codice sorgente, con la stessa licenza;
- conservare gli avvisi di copyright e l'attribuzione **"Basato su VESTA di
  Tommaso Pieri, https://github.com/Eyx077/VESTA"**, nell'interfaccia e in
  questa documentazione;
- usare un altro nome e un altro logo, e dire che la versione è modificata
  ([Nome e logo](TRADEMARKS.md)).

[Componenti e materiali di terzi](THIRD_PARTY_NOTICES.md).

**Una richiesta, non un obbligo:** chi usa o adatta VESTA è invitato a dirlo
all'autore aprendo una [issue](https://github.com/Eyx077/VESTA/issues/new) su
GitHub. Serve a sapere dove VESTA sorveglia e a migliorarla.
