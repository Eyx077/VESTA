# SITREP — Project VESTA (aggiornato 30/08/2026, sessione "dimagrimento")

Incolla tutto quello che segue come primo messaggio in Claude Code, aperto
sulla cartella `C:\Users\Tommaso Pieri\Desktop\VESTA`. Rispondimi in italiano.

---

Lavoriamo su **Project VESTA**: rilevamento precoce di incendi boschivi da
telecamera fissa, per la squadra VAB di C.M.. Un fotogramma
al minuto, verifica temporale su piu' minuti, allerta su Telegram.

Leggi `LEGGIMI.md` prima di toccare qualsiasi cosa: e' aggiornato e contiene
l'architettura con le ragioni delle scelte.

## Cos'e' cambiato in questa sessione

Il progetto e' stato **drasticamente snellito**. Se trovi documentazione o
ricordi che parlano di profili hardware, GPU o modo "centrale/nodo, sono
superati.

| | prima | adesso |
|---|---:|---:|
| dipendenze | ~2,5 GB (torch+CUDA) | **~70 MB** |
| righe Python | 4.214 | **3.110** |
| file `.bat` | 7 | **3** (uno vero + 2 compatibilita') |
| CLI separate | 6 | **1** |
| profili hardware | 3 | **nessuno** |
| licenze copyleft | AGPL-3.0 (Ultralytics) | **nessuna** |

1. **Niente GPU: solo CPU/ONNX.** Deciso dopo aver **misurato**: un fotogramma
   costa 0,20 s a CPU piena e **1,05 s** con tiling e due soli thread (che
   simula un PC datato). Su 60 secondi di budget e' meno del 2%. Via torch,
   ultralytics, `RilevatoreUltralytics`, i tre profili e `strumenti/addestra.py`.
   **Effetto collaterale buono**: il tiling, che prima era solo per la GPU,
   adesso e' acceso per tutti — quindi il fumo lontano si vede *meglio* di prima.
2. **Un solo ingresso**: `VESTA.bat` (menu a numeri, doppio clic) e `vesta.py`
   (sottocomandi: `avvia`, `installa`, `dati`, `collauda`, `prove`,
   `diagnostica`). `vesta.py` e' solo un instradatore: chiama i `main()` che
   c'erano gia'.
3. **App desktop vera**: si apre in finestra Edge `--app`, senza barra
   indirizzi, con icona sua sulla taskbar. Zero MB aggiunti (WebView2 e' gia'
   in Windows). Ripiego automatico sul browser se Edge manca.
4. **Via il modo centrale/nodo** (~430 righe). Serviva solo con due telecamere.
   Ha cancellato da solo tre problemi di sicurezza (nessun tetto sugli upload,
   chiave nodo confrontata male, chiave lasciata a "cambiami").
5. **Interfaccia in identita' VAB**: arancione alta visibilita' + giallo
   segnale su navy/ardesia, tema chiaro e scuro con interruttore, glassmorphism.
   Tutto in CSS puro, nessuna CDN (la sede puo' essere senza internet).

**Prove: 9 superate, 1 FALLITA** (`python vesta.py prove`). La prova
"catena completa: sintetica -> allerta -> cooldown -> storico" fallisce in modo
deterministico (verificato su 4 esecuzioni, anche quadruplicando il tempo
concesso). Il codice e' identico al commit precedente, quindi **era gia' rotta
prima**: la riga "10 superate" qui sopra era un'affermazione sbagliata.
I 9 eventi registrati sono **tutti `in_osservazione`**: sulla scena sintetica
il filtro di persistenza non conferma mai. Ipotesi da verificare (NON ancora
verificata): il pennacchio sintetico cresce verso l'alto piu' in fretta della
tolleranza di 1 cella dell'ancoraggio spaziale, quindi le K=3 rilevazioni
cadono in celle diverse e non si sommano mai. Se e' cosi' il difetto e' nella
scena di prova, non nel filtro -- ma va dimostrato, non dato per buono.

I file rimossi non sono stati cancellati ma spostati in **`_archivio/`** (il
progetto non e' sotto git). Si possono eliminare quando vuoi.

## Regole da non violare

- **File `.bat`: fine riga CRLF e solo caratteri ASCII.** Ci siamo gia' bruciati:
  con i fine riga Unix cmd spezza i blocchi fra parentesi, e i caratteri di
  disegno (`┌ │ ─`) e i trattini lunghi vengono tagliati a meta' ed eseguiti
  come comandi. Il menu di `VESTA.bat` andava in loop infinito per questo.
- **Gli import pesanti stanno DENTRO i sottocomandi di `vesta.py`**, mai in
  cima: altrimenti `vesta.py installa` non parte su una macchina pulita, che e'
  esattamente quando serve. C'e' una prova apposta.
- **Niente risorse da internet in `vesta/web/`.** Niente Tailwind, niente
  Google Fonts, niente CDN.
- Niente burst di frame ravvicinati: la conferma e' dal buffer al minuto +
  filtro di persistenza (K=3/N=10).
- Non alzare la soglia del singolo fotogramma (conf 0.20-0.30, imgsz 1024) per
  ridurre i falsi allarmi: decide l'aggregazione temporale.
- Solo dataset/pesi Pyronear (Apache-2.0). **Non usare FLAME** (dominio
  sbagliato: riprese da drone su incendi gia' sviluppati).
- Lo storico registra sempre, anche gli scarti.
- **Mai login automatico o gestione di credenziali di terzi**, nemmeno con il
  permesso esplicito dell'utente.

## Priorita' dichiarata dall'utente

> "focalizzati su concretezza, usabilita' e funzionamento reale, arrivati a
> questi 3 pilastri passiamo ai miglioramenti, prima backend, poi frontend"

E poi, quando il lavoro si era fatto troppo grosso: *"voglio qualcosa di
leggero ma al contempo efficiente"*. Il dimagrimento di oggi risponde a questo.
**Non riproporre piani lunghi.** Piani corti, decisioni gia' prese.

## Chiesto dall'utente il 30/08/2026 — QUESTE TRE PRIMA DI TUTTO

L'utente ha chiuso la sessione dicendo: *"1. l'ui deve essere cambiata, 2. mi
devi spiegare come devo collegare una telecamera, 3. mi devi fare una sorta di
wiki su come funziona, come lo devo utilizzare e come posso risolvere problemi.
Tutto questo nei prossimi giorni."*

- **A. Rifare l'interfaccia.** Quella attuale (palette VAB arancione/navy, tema
  chiaro-scuro, glassmorphism) **non gli e' piaciuta**. Non ha ancora detto
  cosa non va: **chiediglielo prima di toccare il CSS**, e chiedi uno
  screenshot del sito VAB Toscana, che a me e' stato bloccato. Tutti i colori
  sono variabili CSS in cima a `vesta/web/stile.css`: si riscrive quel blocco,
  non la grafica.
- **B. Collegare una telecamera vera.** E' il salto piu' importante del
  progetto: oggi VESTA gira su scena sintetica o su cartelle di foto.
  `vesta/sorgenti.py` ha **una sola** classe per il vivo, `SorgenteTelecamera`
  (riga 62), che copre RTSP e USB: apre e CHIUDE lo stream a ogni ciclo, scarta
  i primi 4 fotogrammi, 3 tentativi, e rifiuta il fotogramma se e' nero.
  `costruisci_sorgente` (riga 300) le manda anche gli URL `http(s)://`.
  **Prima domanda da fare: marca e modello della telecamera** (o se non c'e'
  ancora, quale comprare). Da li' dipende tutto: URL RTSP, credenziali, se sta
  sulla stessa rete della sede o dietro un router. Serve anche sapere dove sara'
  puntata, per le zone da ignorare.
- **MATERIA PRIMA PER LA WIKI, GIA' RACCOLTA (31/08/2026).** Otto agenti hanno
  letto tutto il codice e prodotto la mappa fattuale completa -- ciclo passo per
  passo, schema del database, ogni criterio del Modello B, ogni stringa d'errore
  con causa e rimedio, 24+ scenari di guasto, critica dell'interfaccia. Sta in:
  `D:\Temp\claude\C--Users-Tommaso-Pieri-Desktop-VESTA\89667e8f-b2b8-447e-9ecb-2d818e7cfebb\tasks\w45pdczo7.output`
  (454 KB JSON, chiavi: motore, temporale, server-ui, rilevatore-telegram,
  cli-installazione, guasti-avvio, guasti-esercizio, critica-ui).
  **Leggilo a pezzi, una chiave alla volta**, non tutto insieme. Se il file di
  scratch e' stato ripulito, si rigenera con lo script in
  `.claude/projects/.../workflows/scripts/vesta-mappa-per-wiki-wf_7af8e10c-9d8.js`.
- **C. Una wiki.** Non note sparse: un documento unico che spieghi (1) come
  funziona VESTA, (2) come si usa giorno per giorno, (3) cosa fare quando
  qualcosa non va. Il pubblico sono i **volontari VAB, non tecnici**. Va scritta
  in italiano semplice, con i messaggi d'errore veri che possono vedere.
  Candidata a diventare un Artifact consultabile dal telefono.

## Prossimi passi, in ordine (dopo A, B, C)

1. **Telegram vero.** Oggi `invio_reale=False`: il codice e' completo (3
   tentativi, foto annotata, bottone "Prova Telegram" gia' cablato), serve solo
   creare il bot, mettere token e chat ID, e verificare che arrivi sul telefono.
   **Difetto da correggere prima**: `componi()` in `vesta/notifiche.py` ignora i
   campi `prova` e `avviso_tecnico`, quindi il messaggio di collaudo e l'avviso
   "telecamera muta" arrivano **identici a un'allerta incendio vera**. Su una
   squadra di volontari e' il modo per insegnare a non fidarsi delle notifiche.
2. **Dati veri per misurare.** Ricerca gia' fatta e pronta: **FIgLib (HPWREN /
   UC San Diego)**, 521 sequenze di incendi reali da torri fisse, **un
   fotogramma al minuto**, 40 minuti prima e 40 dopo l'ignizione, con il minuto
   d'ignizione **scritto nel nome del file** (`..._+00000.jpg`). Scaricabili da
   `https://cdn.hpwren.ucsd.edu/HPWREN-FIgLib-Data/<sequenza>/`, serve solo
   l'attribuzione a `https://www.hpwren.ucsd.edu/`. E' esattamente il formato
   che `strumenti/collauda.py` aspetta (lo dice il suo stesso docstring). I 40
   minuti pre-ignizione sono **negativi veri** della stessa telecamera: curano
   il campione contaminato che aveva prodotto il "96 falsi allarmi/giorno"
   inaffidabile. Da mettere dentro `strumenti/setup.py`, non in un file nuovo.
   Riferimento di paragone: SmokeyNet sullo stesso FIgLib, **3,12 minuti medi**.
3. **Confronto con Pyronear.** Le loro soglie di produzione sono
   `nb_consecutive_frames=5`, `conf_thresh=0.35` (da `pyro-engine`). VESTA usa
   K=3/N=10 con ancoraggio spaziale piu' il Modello B fisico. Sono confrontabili
   sullo stesso banco: `FiltroPersistenza` (`vesta/temporale.py:293`) ha
   un'interfaccia pulita (`valuta(buffer)`), basta affiancargli una sorella.
   **NON adottare `pyroengine` come dipendenza**: quello su PyPI e' di agosto
   2022 e trascina il client della loro API; il codice vivo non e' pubblicato ed
   e' CPU-only con `opencv-python-headless`, che collide col nostro opencv.
   I **pesi** invece li usiamo gia': `rapid-raccoon` e' il loro modello di
   produzione.
4. **Passata di usabilita'**: doppio clic su `VESTA.bat` come farebbe un
   volontario non tecnico, e annotare cosa confonde.
5. Solo dopo: miglioramenti backend (vista storico interrogabile, autenticazione
   minima sulle API quando `ascolta_lan=True`) e poi frontend.

## Difetti noti, non ancora corretti

- **`/api/comando` e `POST /api/config` non hanno autenticazione**
  (`vesta/server.py`). Con `ascolta_lan=True` chiunque sulla stessa rete puo'
  cambiare `telegram_token`/`telegram_chat_id` e dirottare le allerte, o mettere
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
- La scena sintetica (`avvia-dimostrazione.bat`) **non produce allerte** con i
  pesi veri: il modello non riconosce la macchia grigia disegnata. Non e' un
  guasto, e l'utente ha gia' rifiutato di ripararlo forzando il rilevatore
  finto. Il file lo spiega in un commento.

## Dati tecnici

```
Python        3.12.10 (C:\Users\Tommaso Pieri\AppData\Local\Programs\Python\Python312)
pesi          C:\Users\Tommaso Pieri\VESTA-dati\pesi\rapid-raccoon\onnx_cpu.tar.gz
collaudo      C:\Users\Tommaso Pieri\VESTA-dati\collaudo\ (incendio_reale/, negativo_reale/)
database      C:\Users\Tommaso Pieri\VESTA-dati\vesta.db  (ha una colonna 'nodo' orfana, innocua)
```

**Nota d'ambiente Windows**: il PATH aggiornato da winget non si propaga al
processo gia' avviato. Ogni comando PowerShell che usa `python` deve prima
ricaricarlo:
```powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
```

Comincia dalle tre richieste A, B, C qui sopra. Chiedi all'utente da quale
partire, e se sceglie A o B fagli le domande indicate: cosa non gli piace
dell'interfaccia, oppure marca e modello della telecamera.
