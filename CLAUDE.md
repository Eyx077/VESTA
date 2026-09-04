# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

VESTA rileva fumo da incendio boschivo da una telecamera fissa. Python + PySide6,
Windows, CPU (ONNX). Il `README.md` spiega il progetto; qui ci sono i comandi e
le trappole.

## Comandi

```
python vesta.py prove              le prove automatiche -- l'unica verifica che conta
python vesta.py prove --lento      aggiunge la catena su un incendio VERO (serve --figlib)
python vesta.py diagnostica        cosa c'e' sulla macchina e cosa manca
python vesta.py installa           dipendenze + pesi
python vesta.py dati --figlib      scarica incendi veri (per --lento, dimostra, benchmark)
python vesta.py avvia --sorgente sintetica    l'interfaccia senza telecamera
```

**Niente pytest, niente lint, niente typecheck.** `prove/test_vesta.py` e' scritto
a mano: il decoratore `@prova` **esegue la funzione al momento dell'import**, e
`main()` si limita a stampare il conteggio. Conseguenze pratiche:

- non esiste selezione per nome: importare il modulo fa partire tutte le prove;
- una `SyntaxError` in coda al file fa fallire anche le prove all'inizio;
- riferimento attuale: `42 superate, 0 fallite, 1 saltate`.

La saltata e' `catena su incendio VERO`, che chiede sia `--lento` sia una sequenza
FIgLib gia' scaricata.

`vesta.py avvia` apre una finestra Qt: va lanciato con la sandbox disattivata.

## Architettura

`vesta.py` e' un instradatore e basta. **Gli import pesanti stanno dentro le
funzioni**, perche' `vesta.py installa` deve partire su una macchina dove non c'e'
ancora niente: non spostarli in cima.

Il percorso di una decisione, un fotogramma al minuto:

```
sorgenti.py    RTSP / USB / cartella / video / sintetica
   |
rilevatori.py  Modello A: YOLO11s Pyronear su ONNX, soglia BASSA di proposito
   |
temporale.py   FiltroPersistenza: K rilevazioni su N minuti nella STESSA cella
   |           VerificatoreTemporale (Modello B): cresce? sale? resta ancorata?
   |           -- non e' una seconda rete: guarda la geometria, non i pixel
motore.py      MotoreVesta._un_ciclo -> storico SQLite -> pausa admin -> cooldown
notifiche.py   CodaInvio -> Telegram, su un thread suo
```

Il motore gira in un thread proprio; l'interfaccia (`vesta/nativa/`) non lo chiama
mai direttamente ma legge `motore.istantanea()`, un dizionario. I comandi lenti
dell'interfaccia passano da `ComandoWorker` (`nativa/lavoro.py`).

`vesta/nativa/` e' PySide6 puro: `app.py` (avvio, mutex di istanza singola, QSS),
`finestra.py` (sidebar + pila di pagine), `pagine/`, `widget/`, `stile.py` (palette,
tipografia, foglio QSS generato).

## Trappole

**I dati non stanno nel repository.** Tutto sta in `~/VESTA-dati` (variabile
`VESTA_DATI`): `config.json` con **token Telegram e password RTSP**, `vesta.db`,
`evidenze/`, i pesi. Non committarla e non stamparne il contenuto.

**Segreti nei log.** `maschera_credenziali_ovunque()` (`vesta/config.py`) esiste
perche' una password RTSP non finisca in una riga di log -- l'errore di OpenCV
contiene l'URL intero. Ogni percorso nuovo che stampa una sorgente o una risposta
deve passare di li'. Due prove lo verificano.

**Il motore non deve poter mentire.** Se il ciclo si pianta, la fascia di stato
non puo' continuare a dire CALMO: `stato_operativo()` (`nativa/stato.py`) controlla
`fermo_da` apposta, e allo stesso modo controlla `anteprima_ora` -- il ciclo puo'
girare mentre l'anteprima resta congelata. Per questo `ultimo_jpeg_ora` si scrive
in un posto solo, dentro `_aggiorna_anteprima`, e solo dopo una codifica riuscita:
timbrarla dal chiamante la fa avanzare anche quando l'immagine non cambia. Una prova
lo verifica leggendo il sorgente. Vale per qualunque indicatore nuovo.

**La fascia di stato non cambia altezza.** Le spiegazioni vanno da una riga a tre e
l'errore della telecamera non ha lunghezza massima: senza l'altezza fissa di
`RIGHE_SPIEGA` righe (`nativa/widget/fascia_stato.py`) la foto si sposta proprio
mentre la si legge. Il testo che sfonda viene tagliato e finisce nel tooltip.

**`VESTA.bat` vuole CRLF e solo ASCII.** Con fine riga LF `cmd` spezza i blocchi
fra parentesi ed esegue frammenti di riga; con caratteri accentati il parser li
taglia a meta'. `.gitattributes` lo protegge con `*.bat -text`.

**`opencv-python` e `opencv-python-headless` non convivono**: stesso modulo `cv2`.
Il requisito e' la variante headless; `vesta.py installa` disinstalla l'altra.

**`ComandoWorker` va tenuto vivo.** `QThreadPool` possiede il `QRunnable` e lo
distrugge appena `run()` ritorna: se nessuno lo tiene, muore con lui l'oggetto
che porta i segnali e la `finito`/`fallito` gia' in coda verso il thread grafico
sparisce -- il pulsante resta spento per sempre. `nativa/lavoro.py` li registra
in `_in_volo` e li congeda solo al giro d'evento successivo. Una prova lo verifica.

**Qt: `setStyle("Fusion")` prima del QSS**, altrimenti su Windows meta' foglio di
stile viene ignorato (`nativa/app.py`).

**`Config` e' un dataclass** (`vesta/config.py`). `_da_file` scarta le chiavi
sconosciute, il salvataggio e' atomico con `.bak`. `MotoreVesta.applica_config`
restituisce le chiavi "pesanti", quelle che impongono un riavvio del motore: se
aggiungi un campo che tocca sorgente, pesi o analisi, va aggiunto li'.

**La CI gira solo su `windows-latest`** (`schtasks`, `pythonw`, `kernel32`,
`os.replace`). In `setup-python` serve `cache-dependency-path: requisiti.txt`:
senza, cerca `requirements.txt` e il job fallisce.

## Stile

Tutto in italiano, identificatori compresi.

**Commenti solo dove c'e' una trappola.** Niente docstring di modulo, niente
blocchi descrittivi, niente commenti che ripetono il codice: e' una decisione
presa e applicata a tutto il repository (commit `efd8424`). Se un commento non
avverte di qualcosa che si scopre solo rompendolo, non va scritto.

Messaggi di commit: una riga, in italiano, che dice cosa cambia per chi usa VESTA
-- non l'elenco dei file toccati.

**Il nome della sezione si scrive solo come "VAB sez. C.M."** In codice, documenti,
commit, rilasci: mai per esteso, mai con la sigla della provincia.
