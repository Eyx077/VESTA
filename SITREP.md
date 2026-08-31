# SITREP -- Project VESTA (aggiornato 31/08/2026)

Incolla tutto quello che segue come primo messaggio in Claude Code, aperto
sulla cartella `C:\Users\Tommaso Pieri\Desktop\VESTA`. Rispondimi in italiano.

---

Lavoriamo su **Project VESTA**: rilevamento precoce di incendi boschivi da
telecamera fissa, per la squadra VAB di C.M.. Un fotogramma
al minuto, verifica temporale su piu' minuti, allerta su Telegram.

Leggi `LEGGIMI.md` prima di toccare qualsiasi cosa: contiene l'architettura con
le ragioni delle scelte. Il progetto **e' sotto git** (`master`).

## Dove siamo

VESTA ha **visto incendi veri e ha misurato quanto ci mette a riconoscerli.**
Fino al 30/08 non era mai successo: girava su scena sintetica, l'invio Telegram
era a vuoto e la prova della catena completa era rossa.

### Il numero, che e' la diapositiva per il consiglio

Su **3 sequenze FIgLib** (incendi veri, telecamera fissa, un fotogramma al
minuto -- la nostra identica cadenza), con i pesi Pyronear veri su CPU:

| sequenza | ritardo | allerte premature |
|---|---:|---:|
| `20160604_FIRE_rm-n-mobo-c` | 2 min | 0 |
| `20170520_FIRE_lp-s-iqeye`  | 4 min | 0 |
| `20190610_FIRE_bh-w-mobo-c` | 11 min | 0 |
| **media** | **5,7 min** | **0 su 120 min pre-ignizione** |

Riferimento: **SmokeyNet, 3,12 minuti** sullo stesso banco. **VESTA e' piu'
lenta, e va detto.** In cambio, zero falsi allarmi su due ore di cielo pulito
ripreso dalle stesse telecamere -- che e' la cosa che decide se un sistema del
genere resta acceso o viene spento dopo una settimana.

Si rimisura con:

```
python vesta.py collauda --incendio <sequenza> --ignizione auto
```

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
8. **La wiki e' dentro l'applicazione** (la richiesta C): vista "Guida", nove
   capitoli, funziona **offline**, con dentro la scelta della telecamera e i
   numeri misurati qui sopra.
9. **`TELECAMERA.md`** (la richiesta B): cosa comprare e quanto costa.

**Prove: 10 superate, 0 fallite, 1 saltata** (`python vesta.py prove`, anche con
l'output rediretto su file). La saltata e' la catena end-to-end su un incendio
vero: costa minuti perche' fa inferenza vera, si lancia con
`python vesta.py prove --lento` e passa (11/11).

## Regole da non violare

- **File `.bat`: fine riga CRLF e solo caratteri ASCII.** Ci siamo gia'
  bruciati: con i fine riga Unix cmd spezza i blocchi fra parentesi, e i
  caratteri di disegno e i trattini lunghi vengono tagliati a meta' ed eseguiti
  come comandi.
- **Gli import pesanti stanno DENTRO i sottocomandi di `vesta.py`**, mai in
  cima: altrimenti `vesta.py installa` non parte su una macchina pulita, che e'
  esattamente quando serve. C'e' una prova apposta.
- **Niente risorse da internet in `vesta/web/`.** Niente Tailwind, niente
  Google Fonts, niente CDN: la sede puo' essere senza internet. Verificato dal
  pannello di rete del browser: ogni richiesta va su `127.0.0.1`.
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
4. **Piu' sequenze FIgLib** per stringere la media: 3 incendi sono pochi e il
   caso a 11 minuti pesa troppo. Il modo di misurare c'e' gia' ed e'
   automatico.

## Difetti noti, non ancora corretti

Nessuno di questi serve alla riunione, ma vanno fatti.

- **`/api/comando` e `POST /api/config` non hanno autenticazione**
  (`vesta/server.py`). Con `ascolta_lan=True` chiunque sulla stessa rete puo'
  cambiare `telegram_chat_id` e dirottare le allerte, o mettere
  `invio_reale=False` e far tacere VESTA lasciandola all'apparenza sana.
- **`/api/evidenza/{id}` e' rotto oltre i 1000 eventi**: cerca una riga per
  chiave primaria caricando 1000 righe e filtrandole in Python. A 1440 eventi al
  giorno, **dopo ~17 ore le foto delle allerte diventano irraggiungibili** pur
  esistendo su disco. Va diventata una `SELECT ... WHERE id = ?`.
- **`/api/stato` e' caro**: l'interfaccia lo interroga ogni 3 secondi e ogni
  chiamata esegue quattro `SELECT COUNT(*)`, uno su tutta la tabella. Serve una
  cache di 60 secondi sul riepilogo.
- `Config.aggiorna()` non valida nulla: `persistenza_k=1` disattiva il filtro,
  `soglia_modello_a=5.0` acceca il rilevatore, e nessuno se ne accorge.
- Avvio automatico al boot di Windows: non c'e'.
- La scena sintetica non produce allerte con i pesi veri: il modello non
  riconosce la macchia grigia disegnata. **Non e' un guasto** ed e' la ragione
  per cui la prova della catena forza il rilevatore finto. Per una
  dimostrazione si usa `vesta.py dimostra`, che gira su un incendio vero.

## Dati tecnici

```
Python        3.12.10 (C:\Users\Tommaso Pieri\AppData\Local\Programs\Python\Python312)
pesi          C:\Users\Tommaso Pieri\VESTA-dati\pesi\rapid-raccoon\onnx_cpu.tar.gz
FIgLib        C:\Users\Tommaso Pieri\VESTA-dati\figlib\  (3 sequenze + FONTE.txt)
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
