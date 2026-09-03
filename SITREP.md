# SITREP -- Project VESTA (aggiornato 03/09/2026)

Incolla tutto quello che segue come primo messaggio in Claude Code, aperto
sulla cartella `C:\Users\Tommaso Pieri\Desktop\VESTA`. Rispondimi in italiano.

---

Lavoriamo su **Project VESTA**: rilevamento precoce di incendi boschivi da
telecamera fissa, per la squadra VAB di C.M.. Un fotogramma
al minuto, verifica temporale su piu' minuti, allerta su Telegram.

Leggi `README.md` prima di toccare qualsiasi cosa: contiene l'architettura con
le ragioni delle scelte. Il progetto **e' sotto git** (`master`).

## Dove siamo

VESTA ha **visto incendi veri e ha misurato quanto ci mette a riconoscerli**, e
dalla versione 3 **e' un programma con una finestra sua**, non piu' una pagina
web servita da se stessa.

### Il numero, che e' la diapositiva per il consiglio

Su **30 sequenze FIgLib** (incendi veri, telecamera fissa, un fotogramma al
minuto -- la nostra identica cadenza), con i pesi Pyronear veri su CPU. La
tabella completa e' in `misure/baseline_30.csv`, i numeri e le riserve stanno
nel README, sezione *Limiti dichiarati*: **12 sequenze su 30 non fanno scattare
nessuna allerta**, e questo va detto per primo.

Si rimisura con:

```
python vesta.py collauda --incendio <sequenza> --ignizione auto
python vesta.py benchmark                       # tutte, contro la baseline
```

### Le prove

`python vesta.py prove`: **35 superate, 0 fallite, 1 saltata**. La saltata e' la
catena completa su un incendio vero -- costa minuti perche' fa inferenza vera --
e si lancia con `python vesta.py prove --lento`. Sono l'unica verifica che
conta: non dichiarare fatto niente senza il loro output vero.

### L'interfaccia e' cambiata: nessuna rete, nessuna porta

Fino alla versione 2 l'interfaccia era HTML servito da FastAPI su `127.0.0.1`,
con l'opzione di uscire in LAN e una chiave d'accesso per proteggere i comandi.
**Adesso e' PySide6** (`vesta/nativa/`): una finestra vera, quattro pagine
-- Sorveglianza, Storico, Guida, Impostazioni -- e nessun socket in ascolto.

Con la porta sono spariti `ascolta_lan`, `chiave_accesso`, `X-Vesta-Chiave` e
tutti gli endpoint `/api/...`. **Nelle sezioni piu' in basso quei nomi compaiono
ancora: sono il resoconto di come ci si e' arrivati, non lo stato di oggi.**

## Regole da non violare

- **File `.bat`: fine riga CRLF e solo caratteri ASCII.** Ci siamo gia'
  bruciati: con i fine riga Unix cmd spezza i blocchi fra parentesi, e i
  caratteri di disegno e i trattini lunghi vengono tagliati a meta' ed eseguiti
  come comandi.
- **Gli import pesanti stanno DENTRO i sottocomandi di `vesta.py`**, mai in
  cima: altrimenti `vesta.py installa` non parte su una macchina pulita, che e'
  esattamente quando serve. C'e' una prova apposta.
- **Niente risorse da internet a tempo di esecuzione.** Con l'interfaccia web i
  font arrivavano da Google Fonts, e si era accettato perche' la sede ha
  connessione; con la finestra Qt non ha piu' senso. `carica_tipografia()`
  (`vesta/nativa/stile.py`) legge i file in `vesta/nativa/risorse/font/` e, se
  non ci sono, ripiega sui font di sistema: VESTA parte lo stesso, con un
  aspetto meno curato e nessun errore.
- **Qt va lanciato con la sandbox disattivata** (`anteprima_ui.py`,
  `vesta.py avvia`), altrimenti il processo grafico viene ucciso senza
  spiegazioni.
- Niente burst di frame ravvicinati: la conferma e' dal buffer al minuto +
  filtro di persistenza (K=3/N=10) con ancoraggio spaziale.
- Non alzare la soglia del singolo fotogramma (conf 0.20-0.30, imgsz 1024) per
  ridurre i falsi allarmi: decide l'aggregazione temporale.
- Solo dataset/pesi Pyronear (Apache-2.0). **Non usare FLAME** (dominio
  sbagliato: riprese da drone su incendi gia' sviluppati).
- Lo storico registra sempre, anche gli scarti.
- **Mai login automatico o gestione di credenziali di terzi**, nemmeno con il
  permesso esplicito dell'utente. Vale anche per FireWeb.
- Il token del bot Telegram **lo crea l'utente con @BotFather e lo incolla nelle
  Impostazioni**: non si chiede e non si maneggia.

## Priorita' dichiarata dall'utente

> "focalizzati su concretezza, usabilita' e funzionamento reale"

> "voglio qualcosa di leggero ma al contempo efficiente"

> "noi bisogna implementare questa cosa sul serio... non possiamo fallire da
> questo punto di vista"

**Piani corti, decisioni gia' prese.** L'utente vuole decisioni, non ventagli
di opzioni.

## Prossimi passi, in ordine

1. **Accendere Telegram sul serio.** Il codice e' completo e le tre
   intestazioni distinte adesso ci sono. Servono tre campi in Impostazioni:
   `telegram_token`, `telegram_chat_id`, `invio_reale`. **Il token lo crea
   l'utente.** Da fare prima della riunione: e' il momento che convince.
2. **La telecamera vera.** `TELECAMERA.md` ha il modello e il prezzo. Il test a
   costo zero -- un vecchio telefono Android con IP Webcam puntato dalla
   finestra -- serve a provare la catena RTSP prima di spendere.
   `vesta/sorgenti.py` ha una sola classe per il vivo, `SorgenteTelecamera`:
   apre e chiude lo stream a ogni ciclo, scarta i primi 4 fotogrammi, 3
   tentativi, rifiuta il fotogramma nero.
   **Non prendere una PTZ**: VESTA ancora le rilevazioni a una griglia 16x9 sul
   fotogramma, quindi se la telecamera si muove il filtro di persistenza non
   conferma piu' niente.
3. **Il fascicolo per il consiglio: fatto**, pubblicato come pagina web
   (`dossier.html` nella cartella di lavoro della sessione). Contiene il numero
   misurato, come decide VESTA, il costo, il Piano AIB, cinque limiti dichiarati
   e quattro richieste. I riferimenti al Piano sono **verificati sul testo
   pubblicato da Regione Toscana**, non a memoria: A08 (convenzioni col
   volontariato per l'avvistamento) e C03/C07 (manutenzione e realizzazione
   delle **torrette** di avvistamento) alle pagine 98-99; la citazione
   "dotazione di telecamera da collegare su rete internet" alle pagine 140-141;
   il 40% alla prevenzione e l'82% degli eventi entro l'ettaro a pagina 3.
   Validita' del Piano **prorogata al 31/12/2026** (DGR 1702 del 15/12/2025).
   Resta da fare la dimostrazione dal vivo in sala.
4. **Piu' sequenze FIgLib: fatto.** La baseline e' passata da 3 a 30 incendi
   (`misure/baseline_30.csv`), e con i numeri e' arrivata la riserva onesta:
   12 su 30 non fanno scattare niente. Il passo successivo non e' misurare di
   piu', e' capire quali 12 e perche'.
5. **L'impacchettamento.** Oggi VESTA si avvia da un repository con Python
   installato. Perche' resti accesa in sede per mesi serve un eseguibile
   `onedir` con dentro i pesi e una sequenza dimostrativa, che parta su una
   macchina senza Python e senza rete. E' il pezzo che manca fra "funziona" e
   "e' installata".

## Come ci si e' arrivati

> **Da qui in giu' e' resoconto, non stato.** Sono i commit dell'epoca
> dell'interfaccia web: `/api/...`, la chiave d'accesso, `ascolta_lan`, uvicorn
> e la porta 8321 non esistono piu' dalla versione 3. Le decisioni raccontate
> qui restano vere, il posto dove vivono no.

### Cosa e' stato fatto (commit `6cf3e82` e `b0bca85`)

1. **La catena era rotta davvero, non solo nella prova.** Il messaggio Telegram
   comincia con l'emoji fiamma; con `invio_reale=False` viene stampato; con
   l'output rediretto su file Windows usa cp1252 e `print` esplodeva.
   `self._registra(esito)` stava **dopo** quella chiamata: **ogni allerta
   spariva dallo storico e il cooldown non veniva mai impostato** ogni volta che
   VESTA girava come servizio o con un log. Corretto alla radice
   (`sys.stdout.reconfigure(encoding="utf-8")` in `vesta.py`) e per robustezza
   (la notifica non puo' piu' far perdere il record).
   *Nota: l'ipotesi scritta nella versione precedente di questo SITREP -- il
   pennacchio sintetico che scivola fuori dalla cella di ancoraggio -- era
   sbagliata. Verificata e scartata.*
2. **Tre intestazioni Telegram distinte** (allerta / prova / avviso tecnico).
   Prima il bottone "Prova Telegram" e il watchdog "telecamera muta" arrivavano
   ai volontari **identici a un incendio vero**.
3. **Password della telecamera mascherata** in `/api/config` e `/api/stato`
   (`rtsp://utente:password@...` usciva in chiaro), senza distruggere il valore
   vero quando si risalva la configurazione.
4. **Scaricatore FIgLib**: `python vesta.py dati --figlib`. Attribuzione
   obbligatoria a `https://www.hpwren.ucsd.edu/`, scritta in
   `VESTA-dati\figlib\FONTE.txt`.
5. **`--ignizione auto`**: `collauda.py` adesso legge `_+00000` dal nome del
   file (e' uno scarto **in secondi**, non in minuti).
6. **Modalita' dimostrazione**: `python vesta.py dimostra --elenco` /
   `--sequenza <nome>`, e la voce 2 nel menu di `VESTA.bat`. Il motore rigioca
   un incendio vero a **0,35 s per minuto simulato**: ottanta fotogrammi in poco
   piu' di un minuto reale, sta dentro una riunione. Le notifiche **non** sono
   bloccate: il telefono squilla davvero in sala.
7. **Interfaccia rifatta** (la richiesta A). Una fascia di stato a piena
   larghezza che dice una cosa sola -- CALMO / IN OSSERVAZIONE / ALLERTA /
   GUASTO / FERMO -- l'immagine grande col riquadro sul fumo, tre numeri a lato,
   una striscia sottile di diagnostica. Storico, Guida e Impostazioni sono
   diventate viste separate. Tema chiaro istituzionale, scuro se il sistema lo
   chiede.
8. **La wiki e' dentro l'applicazione** (la richiesta C): vista "Guida",
   funziona **offline**, con dentro la scelta della telecamera e i numeri
   misurati qui sopra. I capitoli oggi sono tredici.
9. **`TELECAMERA.md`** (la richiesta B): cosa comprare e quanto costa.

**Prove a quel commit: 18 superate, 0 fallite, 1 saltata** (il numero di oggi e'
piu' in basso). La saltata e' la catena end-to-end su un incendio vero: costa minuti perche' fa inferenza vera, si lancia con
`python vesta.py prove --lento`.

### Robustezza per la lunga durata (commit `2da7011`, `0f3c7b6`, `5dd30dd`)

I quattro difetti che erano elencati qui sotto come "non ancora corretti" sono
stati fatti. Nessuno serviva alla riunione; servono tutti al giorno in cui VESTA
resta accesa da sola per mesi.

1. **`/api/evidenza/{id}` funziona a qualsiasi eta' dello storico.** Cercava una
   riga per chiave primaria caricando 1000 righe e filtrandole in Python: a 1440
   eventi al giorno, dopo ~17 ore le foto delle allerte diventavano
   irraggiungibili pur essendo li' sul disco. Adesso c'e' `Storico.per_id()`,
   una `SELECT ... WHERE id = ?`. Prova: 1100 eventi, poi si chiede il primo.
2. **`/api/comando` e `POST /api/config` chiedono una chiave.** Con
   `ascolta_lan=True` chiunque sulla rete poteva mettere `invio_reale=False` e
   far tacere VESTA lasciandola all'apparenza sana. Ora le `GET` restano aperte
   (il monitor in parete deve funzionare) e le due POST passano da
   `_autorizza()`: da `127.0.0.1` niente, da fuori serve `X-Vesta-Chiave`. Senza
   chiave impostata, dalla rete si guarda e basta. Capitolo 7 della Guida.
3. **`Config` valida, ripara e avverte.** `LIMITI` e' la sola tabella dei valori
   ammessi; `aggiorna()` rifiuta in blocco (`ValueError` -> 400 con la frase
   leggibile) invece di applicare a meta'; `carica()` ripara un `config.json`
   scritto a mano e lo dice. **`persistenza_k=1` non puo' piu' disarmare il
   filtro temporale in silenzio.** `avvertenze()` elenca quello che e' legale ma
   probabilmente non voluto, e si legge nelle Impostazioni e all'avvio.
4. **Il riepilogo ha una cache di 60 s.** Quattro `SELECT COUNT(*)`, uno su
   tutta la tabella, venti volte per ogni ciclo del motore. Si invalida da sola
   quando entra una riga: una allerta appena registrata si vede subito.

In piu', trovati provando (non erano nell'elenco):

- **I `min`/`max` dei campi erano scritti due volte** e avevano gia' preso
  strade diverse: il modulo lasciava mettere K=1 e vietava cooldown=0, che e'
  legale. Un campo bloccato dal browser non arriva mai al motore, quindi il
  messaggio scritto per essere capito non si legge mai. Adesso i limiti arrivano
  da `/api/config` e c'e' una prova che impedisce di riscriverli nell'HTML.
- **`word-break:break-all` nella Guida** spezzava `http://INDIRIZZO:8321` dopo
  la "h".

### Riparte da sola dopo un blackout

`strumenti/avvio_automatico.py` registra un compito nell'Utilita' di
pianificazione (`VESTA.bat` &rarr; 6, oppure `vesta.py avvio --installa`).

Non e' un collegamento in Esecuzione automatica: quello avvia il programma e poi
se ne disinteressa, e un blocco alle tre di notte resterebbe tale fino a quando
qualcuno non passa dalla sede. Il compito ha **RestartOnFailure ogni minuto** e
**nessun limite di durata** -- le due cose che dalla riga di comando di
`schtasks` non si possono impostare, ed e' per questo che si passa da un XML.

Verificato per davvero, non solo scritto:

- il compito e' stato registrato con un nome temporaneo, interrogato e
  cancellato: `schtasks /create /xml` accetta il file (serve UTF-16 con BOM, e
  l'ordine degli elementi dentro `<Settings>` e' quello dello schema, non a
  piacere);
- VESTA gira sotto `pythonw.exe` senza finestra nera: `motore pronto`, `/api/stato`
  HTTP 200, 14 cicli;
- lanciata **senza alcun handle ereditato** -- il caso dell'Utilita' di
  pianificazione -- `sys.stderr` e `sys.stdout` sono `None`. Il logger ora se ne
  accorge e non aggiunge lo `StreamHandler`; prima il primo `log.info` sarebbe
  esploso.

Requisito operativo, scritto anche nella Guida: **il PC della sede deve fare
l'accesso a Windows da solo.** Il compito parte all'accesso dell'utente, non
all'accensione; un compito "all'avvio del sistema" girerebbe come SYSTEM, senza
sessione grafica, e l'interfaccia non si vedrebbe su nessun monitor.

### La porta occupata si scopre prima, non dopo

Trovato provando l'avvio automatico, non ipotizzato. Se la porta era gia' presa,
VESTA caricava il modello, apriva il flusso RTSP e stampava la schermata con
`interfaccia http://127.0.0.1:8321` e `Ctrl+C per chiudere` -- **poi** moriva su
uvicorn. Chi guardava lo schermo leggeva che era partita.

Con l'avvio automatico, che riprova ogni minuto, quella sequenza si ripeteva
all'infinito contro una telecamera che di flussi contemporanei ne regge pochi.

Ora la porta si prova per prima, e il messaggio distingue i due casi: se
all'altro capo risponde VESTA dice che e' gia' aperta e ne stampa l'indirizzo;
se risponde altro suggerisce una porta **verificata libera**, non `porta + 1`.

### Il disco non cresce piu' per sempre

Tre cose crescevano senza limite, e nessuna si sarebbe vista finche' il disco
del PC in sede non fosse pieno -- cioe' dopo mesi, in silenzio, e per come vanno
queste cose nella stagione sbagliata:

- il file di log, che non ruotava mai. Ora `RotatingFileHandler`, 2 MB per file
  e 3 di scorta: **8 MB e non uno di piu'**;
- le foto delle evidenze, mai cancellate;
- le righe dello storico, 1440 al giorno anche quando non succede niente.

`Storico.pota(giorni)` toglie **solo la diagnostica**. Le allerte non si
cancellano mai: sono il verbale di cosa ha visto VESTA e quando, ed e' l'unica
cosa che si va a rileggere se qualcuno chiede conto di un intervento. Sono anche
poche. La finestra e' un campo nelle Impostazioni (`giorni_diagnostica`, 60 di
fabbrica). La potatura raccoglie anche le foto **orfane** -- scritte sul disco e
mai arrivate a una riga, perche' il processo e' morto in mezzo -- ma guarda solo
quelle piu' vecchie della finestra, cosi' non puo' prendere una foto appena
scritta mentre la sua riga e' ancora in volo.

Gira **sullo stesso filo del ciclo**, una volta al giorno e una all'avvio; non
in un thread suo, dove potrebbe cancellare una foto mentre il ciclo la scrive.
All'avvio conta piu' di quanto sembri: se VESTA e' rimasta ferma tutto l'inverno,
e' la potatura della primavera successiva che le ridà il disco.

Un difetto trovato solo alla prova end-to-end, e che la prova unitaria non
poteva vedere: l'avevo esclusa quando l'orologio e' simulato. Ma la sorgente
sintetica **e' simulata**, ed e' esattamente quella su cui VESTA gira per giorni
finche' non arriva la telecamera: la potatura non sarebbe mai scattata proprio
nel periodo in cui serve. Verificato dopo la correzione, a motore acceso:
**504 righe -> 8, 509 foto -> 4, le 3 allerte vecchie intatte.**

### Scatola nera

`vesta.py scatola` (`VESTA.bat` &rarr; 10) genera `scatola-nera/scatola-nera.html`:
tutto quello che e' stato **detto** e tutto quello che e' stato **fatto** per
costruire VESTA, in ordine di tempo, in una pagina sola che si apre senza
internet. Di serie registra **la conversazione in corso**; `--tutte` prende tutto
il progetto, `--sessione ID` una precisa.

In cima c'e' **Come e' andata**: la sessione tagliata in capitoli, uno per ogni
cosa chiesta da una persona, con quante azioni ne sono seguite, quanti comandi
sono falliti, quali file sono stati toccati, che numero hanno dato le prove e
che commit ne e' uscito. Sono conti presi dai comandi registrati e dai loro
esiti, non dal resoconto di fine lavoro: e' l'unica parte che non si puo'
addolcire. Distinguere la voce di una persona da quella del programma non si fa
sul testo ma sul campo `origin.kind == "human"`, altrimenti fra notifiche,
riassunti automatici e comandi barra le richieste vere sono una minoranza
irriconoscibile: in questa sessione, 22 su 91.

Serve a una cosa precisa: se fra due anni qualcuno -- me compreso -- chiede
perche' una soglia e' quella e non un'altra, la risposta non e' un ricordo, e'
una riga con la data. Le password non ci finiscono dentro: gli URL RTSP con
credenziali, i token Telegram e i campi che si chiamano `token`/`password`/
`chiave_accesso` vengono mascherati prima di scrivere (verificato: 43 credenziali
RTSP, 1 token, 71 campi mascherati, zero rimasti in chiaro). La cartella e' in
`.gitignore` per la stessa ragione per cui c'e' `config.json`.

Il materiale grezzo vive in `~/.claude/projects/`, **fuori dal progetto**: non
viene copiato, e sparisce se si azzera lo stato di Claude Code. La scatola nera
e' la copia che resta.

**Prove: 22 superate, 0 fallite, 1 saltata** (`python vesta.py prove`, 10
secondi, anche con l'output rediretto su file).

### Sei difetti visibili solo a macchina accesa da sola (commit `4150709`)

Trovati da un'analisi esterna (`MANDATO.md`, poi verificata riga per riga in
`VERIFICA_MANDATO.md` -- entrambi cancellati ora che il loro contenuto e'
stato agito): il tempo di analisi mostrato era quello di un tile su quindici
(`RilevatoreATile.analizza()` sommava male); il watchdog della telecamera
muta avvisava una volta sola per guasto (`== WATCHDOG_SOGLIA` invece di
`>=`); spegnere `ascolta_lan` a caldo credeva di chiudere la porta ma il
socket restava legato a `0.0.0.0` (`applica_config` non lo trattava come
parametro pesante); un fotogramma della telecamera che si blocca a meta'
lettura non aveva timeout (`OPENCV_FFMPEG_CAPTURE_OPTIONS` non era
impostato); una zona da ignorare disegnata male esplodeva a ogni fotogramma
invece che al salvataggio; la password della telecamera finiva in chiaro nel
log. Tutti e sei corretti, verificato leggendo il codice attuale (non i nomi
delle prove).

### Riordino di cartella (2/09/2026)

Troppi entry point in radice confondevano chi doveva solo avviare VESTA:
`avvia.bat` e `avvia-dimostrazione.bat` aprivano il menu di `VESTA.bat` e
buttavano via il proprio argomento (nessuno dei due legge `%1`). Cancellati.
`avvia.py` si e' spostato dentro `vesta/` con import relativi. Documentazione
consolidata: `LEGGIMI.md` e' diventato `README.md` (corretto il menu, che era
fermo a 6 voci contro le 10 attuali), `MANDATO.md` e `VERIFICA_MANDATO.md`
cancellati a contenuto agito.

## Difetti noti, non ancora corretti

- La scena sintetica non produce allerte con i pesi veri: il modello non
  riconosce la macchia grigia disegnata. **Non e' un guasto** ed e' la ragione
  per cui la prova della catena forza il rilevatore finto. Per una
  dimostrazione si usa `vesta.py dimostra`, che gira su un incendio vero.
- `Storico.registra()` apre una connessione SQLite per evento: ~70 ms l'una.
  Irrilevante a un fotogramma al minuto, misurato solo perche' rendeva lenta una
  prova.

## Dati tecnici

```
Python        3.12.10 (C:\Users\Tommaso Pieri\AppData\Local\Programs\Python\Python312)
pesi          C:\Users\Tommaso Pieri\VESTA-dati\pesi\rapid-raccoon\onnx_cpu.tar.gz
FIgLib        C:\Users\Tommaso Pieri\VESTA-dati\figlib\  (30 sequenze + FONTE.txt)
collaudo      C:\Users\Tommaso Pieri\VESTA-dati\collaudo\
database      C:\Users\Tommaso Pieri\VESTA-dati\vesta.db
costo CPU     a 1280x720: 0,20 s senza tiling, 0,61 s con tiling
              a 3840x2160 (4K): 24 tasselli, 5,0 s -- ~8,6 s su un PC datato
              budget: 60 s. Vedi il blocco di commento in vesta/config.py
```

**Nota d'ambiente Windows**: il PATH aggiornato da winget non si propaga al
processo gia' avviato. Ogni comando PowerShell che usa `python` deve prima
ricaricarlo:

```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
```
