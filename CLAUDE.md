# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

VESTA rileva il fumo degli incendi boschivi da telecamere fisse (fino a sei per
postazione). Python + PySide6, Windows, CPU (ONNX). Il `README.md` descrive il
progetto; questo file raccoglie comandi e problemi noti.

**Le attività correnti sono in [`docs/ROADMAP.md`](docs/ROADMAP.md)**, primo
paragrafo. L'obiettivo è una postazione operativa per l'estate 2027.

## Comandi

```
python vesta.py prove                        prove automatiche: l'unica verifica del progetto
python vesta.py prove --estese               aggiunge la catena su un incendio reale (richiede --figlib)
python vesta.py diagnostica                  dipendenze presenti e mancanti sul computer
python vesta.py installa                     dipendenze e pesi
python vesta.py scarica --figlib             scarica incendi reali (per --estese, dimostra, benchmark)
python vesta.py avvia --sorgente sintetica   interfaccia senza telecamera
python vesta.py compila                      compila programma e programma di installazione, e li verifica
```

Tre procedure ricorrenti sono skill di progetto in `.claude/skills/`:
`misura-benchmark` (misura sulle 30 sequenze FIgLib), `raccolta-dal-vivo` (prova
contro una telecamera FireWeb, con lo script di raccolta) e `rilascio`.

**Il punto di partenza è [`docs/STATO.md`](docs/STATO.md)**: cosa funziona, cosa
si fa adesso, dove sta ogni documento. Dal 03/11/2026 la priorità è che VESTA si
installi e si configuri senza aiuto, prima di altre misure.

Si sviluppa in sessioni cloud (Linux, Python 3.11), su rami brevi che diventano
PR verso `master`. Il PC locale è rinviato (`docs/SVILUPPO.md`). Il programma di
installazione lo compila e lo pubblica la CI: un rilascio è `workflow_dispatch`
di `prove.yml` con `rilascio` spuntato, da `master` (skill `rilascio`).

I documenti sono divisi per lettore, e un numero si scrive in un posto solo:
- `README.md`: chi installa e usa VESTA, in parole semplici;
- `docs/MISURE.md`: ogni misura, con i file di `misure/`;
- `docs/TECNICA.md`: funzionamento, programma compilato, licenze.

**Niente pytest, lint o typecheck.** `prove/test_vesta.py` non usa framework di test: il
decoratore `@prova` **esegue la funzione al momento dell'import**, e `main()`
stampa solo il conteggio. Conseguenze:

- non esiste selezione per nome: importare il modulo esegue tutte le prove;
- una `SyntaxError` in fondo al file fa fallire anche le prove iniziali;
- riferimento attuale su Windows: `122 superate, 0 fallite, 1 saltate`; su Linux
  le tre prove decorate con `@solo_windows` risultano saltate (`119 superate,
  0 fallite, 4 saltate`).

La prova saltata è `catena su un incendio reale`, che richiede sia `--estese`
sia una sequenza FIgLib già scaricata.

**Le prove lavorano sempre in una cartella temporanea nuova.** La `VESTA_DATI`
indicata si legge soltanto, per FIgLib e i pesi della prova estesa. Prima la
usavano direttamente, con due conseguenze:
- sul desktop una cartella di sviluppo già usata dava cinque fallimenti alla
  seconda esecuzione;
- poiché `vesta.py` importa `vesta.config` prima delle prove, senza la variabile
  scrivevano storico, immagini e copie nella `~/VESTA-dati` vera.

Per questo `prove/test_vesta.py` ricarica `vesta.config` dopo aver cambiato la
variabile.

`vesta.py avvia` apre una finestra Qt: va eseguito con la sandbox disattivata.

## Architettura

`vesta.py` si limita a instradare i sottocomandi. **Gli import pesanti stanno
dentro le funzioni** perché `vesta.py installa` deve funzionare su un computer
senza dipendenze: non spostarli in cima al file.

Il percorso di una decisione, un fotogramma al minuto:

```
sorgenti.py    RTSP / USB / cartella / video / sintetica / preset FireWeb
   |
rilevatori.py  rilevatore: YOLO11s Pyronear su ONNX, soglia bassa per scelta
   |
temporale.py   FiltroPersistenza: K rilevamenti su N minuti nella STESSA cella
   |           VerificatoreTemporale: la regione cresce? sale? resta ancorata?
   |           non è una seconda rete: misura la geometria, non classifica pixel
motore.py      MotoreTelecamera._esegui_ciclo -> storico SQLite -> notifiche sospese -> pausa dopo l'allerta
notifiche.py   CodaInvio -> Telegram, su un thread dedicato
```

Ogni telecamera ha un `MotoreTelecamera` sul proprio thread: una telecamera non
raggiungibile può restare fino a 66 s in `leggi()` e bloccherebbe le altre.
Sopra i motori c'è `Supervisore` (`motore.py`), che possiede storico, coda,
rilevatore e manutenzione giornaliera (pulizia, controllo della memoria,
rapporto giornaliero). **Tutte le telecamere condividono un solo rilevatore
ONNX**, protetto da `_lock_rilevatore`, perché la sessione non è rientrante e la
RAM non va moltiplicata. L'interfaccia comunica solo con il `Supervisore`.

L'interfaccia (`vesta/nativa/`) non chiama il motore direttamente: legge
`istantanea()`, un dizionario. I comandi lenti passano da `EsecutoreComando`
(`nativa/esecutore.py`).

`vesta/nativa/` usa solo PySide6: `app.py` (avvio, mutex di istanza singola,
QSS), `finestra.py` (barra laterale e pila di pagine), `pagine/`, `widget/`,
`stile.py` (palette, tipografia, foglio QSS generato).

## Problemi noti

**I dati non stanno nel repository.** Si trovano in `~/VESTA-dati` (variabile
`VESTA_DATI`): `config.json` con **token Telegram e password RTSP**, `vesta.db`,
`immagini/`, i pesi. Non committare la cartella e non stamparne il contenuto.

**Credenziali nei log.** `maschera_credenziali_nel_testo()` (`vesta/config.py`)
impedisce che una password RTSP finisca nel log: il messaggio di errore di
OpenCV contiene l'URL completo. Ogni nuovo punto che stampa una sorgente o una
risposta deve passare da questa funzione. Due prove lo verificano.

**Lo stato mostrato deve corrispondere al motore.** Se il ciclo si blocca, la
barra di stato non può restare su NORMALE: `stato_operativo()`
(`nativa/stato.py`) controlla `secondi_senza_ciclo`, e controlla anche
`anteprima_ora`, perché il ciclo può proseguire mentre l'anteprima non si
aggiorna. Per questo `ultimo_jpeg_ora` si assegna in un solo punto, dentro
`_aggiorna_anteprima`, e solo dopo una codifica riuscita: assegnarla dal
chiamante la farebbe avanzare anche quando l'immagine non cambia. Una prova lo
verifica leggendo il sorgente. La stessa regola vale per ogni nuovo indicatore.
**Prima del primo fotogramma `secondi_senza_ciclo` non esiste**, e la barra lo
leggeva come zero: un motore bloccato nel primo ciclo mostrava NORMALE per
sempre. Con FireWeb una lettura dura fino a 210 s, e il 22/09 la prima prova dal
vivo ha mostrato quattro minuti di NORMALE senza un fotogramma. Ora, finché
`anteprima_ora` è vuota, la barra mostra IN AVVIO, e GUASTO oltre la stessa soglia
del ciclo fermo contata da `avviato_il`.

**La barra di stato ha altezza fissa.** Le descrizioni occupano da una a tre
righe e l'errore della telecamera non ha lunghezza massima: senza l'altezza
fissa di `RIGHE_DESCRIZIONE` righe (`nativa/widget/barra_stato.py`) l'immagine
sottostante si sposterebbe durante la lettura. Il testo in eccesso viene
troncato e compare per intero nel tooltip.

**`VESTA.bat` richiede CRLF e solo caratteri ASCII.** Con fine riga LF `cmd`
spezza i blocchi fra parentesi ed esegue frammenti di riga; con caratteri
accentati il parser tronca le righe. `.gitattributes` lo protegge con
`*.bat -text`.

**PySide6 6.12.0 su Linux fa terminare le prove con un crash.** Nelle sessioni
cloud (Python 3.11) tutte le prove passano, poi l'interprete esce con "Fatal
Python error: bool_dealloc" (codice 134). Misurato il 01/11/2026: tre esecuzioni
pulite con la 6.11.3, il crash a ogni esecuzione con la 6.12.0. Su Windows la
CI con la 6.12.0 era verde (93 superate, uscita 0): `requisiti.txt` resta sotto
la 6.12 per avere la stessa versione ovunque. Chi alza il limite deve ripetere
le prove su Linux fino in fondo e guardare il codice di uscita, non solo il
conteggio. Un'uscita 134 con un errore di onnxruntime (`terminate called
without an active exception`) è un'altra cosa: un'inferenza ancora in corso alla
chiusura dell'interprete, su un computer carico. Una prova che avvia un
`Supervisore` con i pesi veri deve fermarlo con un'attesa lunga. Le altre librerie hanno un limite alla versione principale successiva.

**L'avvio automatico non basta senza l'accesso automatico a Windows.**
L'attività pianificata usa `LogonTrigger`: dopo un'interruzione di corrente il
PC resta alla password e VESTA non parte. `accesso-automatico --configura`
(`vesta/accesso_automatico.py`, `strumenti/accesso_automatico.py`) lo attiva
così:
- verifica la password con `LogonUserW` **prima** di scrivere, perché una password
  sbagliata lascerebbe Windows alla schermata di accesso, cioè il guasto da
  correggere;
- salva la password come segreto LSA `DefaultPassword`, come Autologon di
  Microsoft, e cancella dal registro `DefaultPassword` in chiaro e `AutoLogonCount`;
- quando servono i permessi si rilancia con `runas` passando `--utente`, perché il
  processo elevato può appartenere all'amministratore e non all'utente della
  postazione;
- chiede la password con una finestra Qt, perché `VESTA.exe` non ha console.

La password non deve comparire in log, eccezioni o argomenti di processo: una
prova lo verifica. Dalla finestra si configura e si disattiva in Impostazioni →
Avvio con Windows, con lo stesso comando elevato. La disinstallazione propone di
disattivarlo (`domanda_accesso_automatico`), ma solo se è attivo per l'utente
della postazione: uno configurato per un altro utente non l'ha attivato VESTA.
Controlla che VESTA sia chiusa **prima** della richiesta dei permessi, altrimenti
si fermerebbe dopo aver già tolto l'accesso automatico. Il modo senza interfaccia dell'installatore (CI, `compila`) non
lo esegue, perché resterebbe fermo sulla richiesta UAC. Il rapporto giornaliero
segnala l'accesso automatico non pronto. `Supervisore.avvia()` manda una volta per
avvio di Windows il messaggio di ripartenza se VESTA parte entro
`RIPARTENZA_ENTRO` (15 minuti) dall'avvio del sistema, mai con sorgenti simulate:
le macchine della CI sono appena accese. Le due letture del sistema
(`avvio_sistema`, `stato_accesso_automatico`) sono attributi di classe del
`Supervisore`, così le prove le sostituiscono anche senza `__init__`.

**`opencv-python` e `opencv-python-headless` non possono coesistere**: forniscono
lo stesso modulo `cv2`. Il requisito è la variante headless, e
`vesta.py installa` disinstalla l'altra.

**`EsecutoreComando` va mantenuto referenziato.** `QThreadPool` possiede il
`QRunnable` e lo distrugge al termine di `run()`: senza un riferimento viene
distrutto anche l'oggetto dei segnali, e il segnale `finito`/`fallito` già in
coda verso il thread grafico si perde, lasciando il pulsante disabilitato.
`nativa/esecutore.py` registra gli esecutori in `_in_esecuzione` e li rimuove al
ciclo di eventi successivo. Una prova lo verifica.

**Qt: `setStyle("Fusion")` prima del QSS**, altrimenti su Windows parte del
foglio di stile viene ignorata (`nativa/app.py`).

**Il benchmark scrive il CSV riga per riga.** Un'esecuzione sulle 30 sequenze
dura ore, e la vecchia scrittura a fine esecuzione ha già fatto perdere due ore
di calcolo per una sessione interrotta. `ScrittoreCsvIncrementale` apre il file
all'avvio e chiama `flush()` dopo ogni sequenza. Le colonne `scartati_fermo` e
`scartati_verifica` indicano quale filtro ha causato un peggioramento,
`_immobile` o la verifica temporale, senza dover riprodurre la sequenza.

**Il file dei parametri deve corrispondere a quello che la riproduzione
applica.** `riproduci()` (`strumenti/collauda.py`) costruiva la pipeline senza
`scadenza_verifica`, mentre `<nome>.parametri.json` lo dichiarava: `--imposta
scadenza_verifica=...` non aveva effetto e la misura diceva il falso. Una prova
legge il sorgente di `riproduci()` e pretende che ogni chiave di
`PARAMETRI_MISURA` compaia, tolte quelle che riguardano il rilevatore.

**Le uscite del rilevatore si registrano una volta sola.** Un benchmark sulle 30
sequenze dura circa due ore, e quasi tutto è inferenza ONNX ripetuta sugli stessi
fotogrammi: le due misure di `modo_verifica` hanno pagato 115 minuti ciascuna per
uscite del rilevatore identiche. `benchmark --registra-rilevatore` le salva in
`VESTA-dati/cache-rilevatore`, `--da-cache` riproduce la sola pipeline. Misurato
il 17/09/2026 sulle 30 sequenze: **149,2 minuti registrando, 2,1 riproducendo**,
CSV identici colonna per colonna e coincidenti con la baseline di allora, con i
tasselli (oggi `misure/tasselli_30.csv`), 752 KB di registrazione. I due minuti che restano sono la decodifica dei JPEG più la
pipeline temporale, che la cache non tocca: chi si aspetta i venti secondi di uno
script che teneva in memoria anche i buffer sta confrontando due cose diverse.
`strumenti/cache_rilevatore.py` salva accanto alla registrazione l'impronta dei
parametri che determinano quelle uscite (risoluzione, soglie del rilevatore,
tasselli, sha256 dei pesi) e rifiuta la riproduzione se non coincide, dicendo
quale valore è cambiato. **`soglia_rilevamento` e `larghezza_analisi` restano
fuori dall'impronta di proposito**: la prima la applica `PipelineTemporale` ed è
il parametro che si prova più spesso, la seconda dipende dalla RAM del computer e
renderebbe la registrazione inutilizzabile altrove. L'impronta non è
`PARAMETRI_MISURA`: quella dice cosa rende confrontabili due CSV, questa cosa
rende riusabile una registrazione. Un fotogramma assente dalla registrazione è un
errore, non un fotogramma saltato, perché una registrazione interrotta darebbe
una misura diversa senza dirlo. `--registra-rilevatore` rilegge le sequenze già
registrate, quindi una registrazione interrotta riparte da quelle mancanti: le
due ore e mezza superano la durata di un processo nella sessione cloud. Ogni
sequenza si scrive con `os.replace`, perché un file troncato verrebbe scambiato
per una sequenza completa. Quattro prove lo verificano.

**Una misura senza i suoi parametri non è confrontabile.** Il benchmark usa la
`config.json` del computer, non i valori predefiniti: due CSV con ritardi
diversi possono venire dallo stesso codice con una K diversa. Per questo
`ScrittoreCsvIncrementale` salva accanto al CSV un `<nome>.parametri.json`, e
`--confronta` avvisa quando la baseline usava parametri diversi. Un parametro
nato dopo una misura non compare nel suo file: `PARAMETRI_AGGIUNTI`
(`strumenti/benchmark.py`) dice con quale valore va letto, cioè il comportamento
di prima, e chi aggiunge un parametro al file deve aggiungerlo lì. Chi rigenera
`misure/baseline_30.csv` deve usare `--predefinita`, altrimenti i valori in
apertura del README descrivono una configurazione diversa da quella
predefinita.

**Il riferimento della memoria si misura a buffer pieni.** Il rapporto
giornaliero segnala un problema se la memoria raddoppia e cresce di 300 MB.
Dodici fotogrammi a 2048 px occupano fino a 100 MB per telecamera: con il
riferimento preso all'avvio, sei telecamere bastavano a segnalare una crescita
su un sistema sano. `_controllo_memoria_se_dovuto` attende `FINESTRA_MINUTI`
cicli su ogni telecamera, o mezz'ora se una telecamera è bloccata.

**La persistenza conferma i falsi positivi fermi.** Il filtro K-di-N serve
contro il rumore transitorio; un sasso o un cespuglio cadono sempre nella
stessa cella. Le due difese sono in `temporale.py`: `_immobile()` scarta un
gruppo di riquadri che dopo K minuti si sovrappone ancora al 92% (il fumo
cambia forma a ogni fotogramma), e la scadenza della verifica temporale **non
interviene quando la verifica restituisce `statico`**: un punteggio nullo per
"variazione troppo piccola" è un esito negativo, non un'incertezza. Chi
modifica la scadenza deve mantenere separati i due casi, altrimenti le allerte
sui cespugli tornano. Due prove lo verificano; la prova precedente della
scadenza usava un riquadro immobile, ed era quello il difetto.

**Verifica temporale e intervallo si scelgono per telecamera.** `Telecamera`
ha `modo_verifica` e `intervallo_secondi` opzionali: `None` vuol dire il valore
generale di `Config`, quindi un `config.json` precedente non cambia. Chi legge
questi due valori passa da `Config.modo_verifica_di(telecamera)` e
`Config.intervallo_di(telecamera)`, mai dal campo generale: il motore, la barra di
stato, `riproduci()` e il file dei parametri del benchmark lo fanno già.
`Config.errori()` applica il vincolo K>=3 anche quando la verifica è spenta su una
sola telecamera. Una prova avvia due motori con valori diversi e controlla che
non si influenzino.

**Una sorgente sconosciuta non può sollevare `SystemExit`.** `SystemExit` è una
`BaseException`: sfugge agli `except Exception` del supervisore, e una sola
telecamera con una cartella rinominata impediva l'avvio delle altre e del
thread di manutenzione (niente rapporto giornaliero, niente pulizia).
`costruisci_sorgente` solleva `SorgenteSconosciuta`; il `SystemExit` sta in
`avvia.py`, dove l'esecuzione è davvero da riga di comando. Una prova lo
verifica.

**Al primo avvio la sorveglianza non parte.** La telecamera predefinita è la
webcam `"0"`: VESTA sorvegliava quella del portatile, o andava in GUASTO dove non
c'è. `da_configurare()` (`config.py`) è vero finché la prima telecamera è quella
predefinita e `configurazione_completata` è falso: servono entrambe, perché un
`config.json` di prima non ha la chiave, e chi sceglie davvero la webcam nella
configurazione guidata ha la telecamera predefinita. In quel caso `nativa/app.py`
non avvia il `Supervisore` e apre la configurazione guidata
(`nativa/configurazione_guidata.py`); la barra mostra FERMO e *Avvia
sorveglianza* la riapre. La finestra prova la telecamera con `prova_sorgente()`
(`sorgenti.py`), che non solleva eccezioni e spiega l'errore: prima di OpenCV una
connessione alla porta distingue l'IP che non risponde da RTSP spento, che OpenCV
riporta entrambi come "impossibile aprire lo stream". Il timeout resta quello
predefinito perché le opzioni di FFmpeg sono una variabile d'ambiente del
processo, condivisa con i motori in esecuzione. Telegram: `trova_gruppi()`
(`notifiche.py`) legge con `getUpdates` l'aggiunta del bot al gruppo
(`my_chat_member`), che arriva anche con la privacy del bot attiva, e segue
`migrate_to_chat_id`. Le prove della finestra sostituiscono `_esegui` e le
chiamate di rete sull'istanza.

**Il token Telegram sta nell'URL delle API.** L'errore di rete di `requests`
riporta l'URL intero, quindi `/bot<TOKEN>/sendMessage` finiva nel dettaglio della
consegna, nello storico e nel registro. `maschera_credenziali_nel_testo()`
maschera anche `bot<numero>:<token>`, e ogni errore del bot passa da lì. Una prova
lo verifica.

**La telecamera non è un campo di `Config`.** `Config` contiene
`telecamere: List[Telecamera]` (nome, sorgente, attiva, campo visivo, azimut,
zone escluse); `_da_file` migra un `config.json` precedente con i campi piatti.
Il nome della telecamera finisce in un nome di file (`_nome_file_sicuro`) e in
una colonna dello storico aggiunta con `ALTER TABLE`. La barra di stato mostra
la telecamera **peggiore** (`stato_postazione`), non quella selezionata.

**L'allerta non indica la posizione dell'incendio.** `Telecamera` ha
`latitudine`/`longitudine` (`Optional`, mai 0.0: (0, 0) è un punto reale
nell'oceano) e il messaggio Telegram ne ricava il link al punto di
osservazione, più il settore fra i bordi del riquadro. Un angolo misurato da un
solo punto non è una posizione: qualsiasi coordinata lungo la direzione
implicherebbe una distanza stimata, che su una mappa sembrerebbe la posizione
dell'incendio. Una prova lo impedisce.

**`Config.carica()` modifica il file.** Se `config.json` è danneggiato ed esiste
un `.bak`, lo ripristina. Da riga di comando va bene, da una pagina
dell'interfaccia che deve solo leggere no: per questo `diagnostica(config=None)`
accetta una `Config` esistente, e la pagina Storico le passa quella del
`Supervisore`. La stessa pagina legge il **rilevatore in esecuzione**
(`motore.rilevatore`), non quello che la configurazione caricherebbe: se i pesi
vengono rimossi dopo l'avvio, il motore passa al rilevatore simulato, e un
pannello che mostrasse un `.onnx` indicherebbe una sorveglianza inesistente.

**Le impostazioni misurate sono `CHIAVI_AVANZATE`** (`config.py`, più
`CHIAVI_AVANZATE_TELECAMERA`). La pagina Impostazioni le chiude sotto *Avanzate*,
conta quelle diverse dai valori predefiniti e chiede conferma prima di salvarle
(`_conferma`, che le prove sostituiscono). Chi aggiunge un parametro misurato lo
aggiunge lì: altrimenti cambiarlo non chiede niente e il rapporto non lo segnala.
`Config.salva(origine=...)` confronta il file su disco con la nuova
configurazione e scrive le differenze in `modifiche.jsonl`, con token, URL di
controllo e password RTSP mascherati. Lo fa `salva()` e non la pagina, così
nessun percorso di salvataggio lo salta. **Il registro non deve mai bloccare il
salvataggio**: un errore va nel log. Il rapporto giornaliero riporta le modifiche
dall'ultimo rapporto, con ⚠️ per una chiave avanzata, l'invio spento o le
notifiche sospese. Tre prove lo verificano.

**`Config` è un dataclass** (`vesta/config.py`). `_da_file` scarta le chiavi
sconosciute e migra quelle rinominate (`CHIAVI_RINOMINATE`); il salvataggio è
atomico con `.bak`. `applica_config` restituisce le chiavi che richiedono il
riavvio del motore (`CHIAVI_RIAVVIO`): un nuovo campo che riguarda sorgente,
pesi o analisi va aggiunto lì.

**Il programma compilato non ha `.git` né l'albero del repository.** Ogni
accesso a un file accanto al sorgente passa da `vesta/percorsi.py`:
`compilato()` distingue i due casi, `risorsa()` legge `sys._MEIPASS`,
`pesi_inclusi()` trova il modello nel pacchetto, `cartella_eseguibile()` tiene
conto che nel programma compilato `sys.executable` **è VESTA.exe, non
l'interprete**. La build scrive la revisione in `vesta/_revisione_build.py`
(ignorato da git), e `revisione()` la preferisce alla `.git`: senza, la
revisione di un evento prodotto dal programma compilato resterebbe
sconosciuta. Ogni nuovo percorso o comando va provato nel programma compilato,
perché l'eseguibile non ha **console** e un errore all'avvio non stampa niente.
Per lo stesso motivo la Guida e gli avvisi della finestra non citano comandi:
`rimedio_pesi_mancanti()` distingue i due casi, e una prova cerca `vesta.py`,
`VESTA.bat` e `VESTA.exe <comando>` nella Guida del programma compilato.
Per questo `diagnostica` scrive anche `VESTA-dati/diagnostica.json`, `compila`
avvia il pacchetto con una cartella dati vuota prima di terminare, e un secondo
job di CI ripete il controllo a ogni push.

**`vesta/_revisione_build.py` va eliminato al termine della build.** È in
`.gitignore` e `revisione()` lo preferisce alla `.git`: se resta nell'albero,
VESTA avviata da sorgente riporterà per sempre la revisione di quella build, e
`git status` non lo mostra. `compila` lo elimina in un `finally`, e una prova
richiede che da sorgente **non esista**: controllarne il valore non basta,
perché un file scritto da una build pulita è corretto oggi e diventa sbagliato
al commit successivo. Per lo stesso motivo la revisione riporta `-dirty` quando
l'albero ha modifiche **tracciate** non committate (`--untracked-files=no`:
altrimenti un CSV di misura temporaneo segnerebbe come modificata una build
pulita). `VESTA.spec` rifiuta di partire senza `VESTA_RADICE` e `VESTA_PESI`:
compilato manualmente produrrebbe un pacchetto senza modello e senza controlli.

**I pesi inclusi nel pacchetto hanno la priorità più bassa.**
`percorso_pesi_configurati()` sta in `config.py` e non nel motore perché
`diagnostica()` deve indicare quale modello verrà caricato anche su un computer
senza cv2, e la chiave `pesi` serve a tutti e tre i chiamanti. L'ordine è: pesi
personalizzati, pesi in `VESTA-dati/pesi`, infine `percorsi.pesi_inclusi()`.
Invertirlo renderebbe inutile riaddestrare il modello fino alla ricompilazione.
Una prova lo verifica. Se i pesi mancano del tutto il rilevatore diventa
simulato e `stato_operativo()` mostra **GUASTO**, perché l'avviso del
rilevatore simulato è un `print` e il programma compilato non ha una console.

**Il pacchetto non include `huggingface_hub`** (né pyarrow, pydantic, PIL: 110 MB
mai usati), che serve solo a *scaricare* i pesi, già inclusi nel pacchetto.
`requests` invece serve, e `diagnostica()` lo controlla: senza, le allerte
Telegram non partono. Chi aggiunge al programma compilato un comando che scarica
dati deve togliere l'esclusione da `VESTA.spec`.

**Il programma di installazione è un eseguibile a file unico che avvia un altro
programma PyInstaller.** Il suo bootloader lascia nell'ambiente le variabili
della propria cartella di estrazione, e `VESTA.exe` avviata da lì cercherebbe i
suoi file nella cartella temporanea del programma di installazione. Ogni
processo figlio passa da `ambiente_figlio()` (`vesta/installatore.py`), che
imposta `PYINSTALLER_RESET_ENVIRONMENT=1`. Per lo stesso motivo l'avvio
automatico lo registra la VESTA appena installata
(`VESTA.exe avvio-automatico --installa`), non il programma di installazione:
l'attività pianificata prende il comando da `sys.executable`, che nel programma
di installazione è un file nella cartella Download. `compila` lo verifica:
installa senza interfaccia in una cartella temporanea, fa eseguire
`diagnostica` e disinstalla. Il file unico riguarda solo il programma di
installazione: il programma installato resta una cartella, per i motivi di
quarantena antivirus descritti in `VESTA.spec`.

**Il programma di installazione elimina solo ciò che ha installato.** Un
aggiornamento sposta la cartella precedente e la elimina, la disinstallazione
elimina l'intera cartella: entrambe richiedono `installazione.json` accanto a
`VESTA.exe`, e `motivo_rifiuto_cartella()` rifiuta una cartella non vuota che ne
è priva. Chi modifica questi controlli deve considerare l'utente che sceglie
`Documenti` per errore. Se VESTA è aperta da quella cartella, l'operazione si
interrompe con un messaggio; i processi si cercano per percorso, perché il
mutex indica che VESTA è aperta ma non da quale cartella. Tre prove lo
verificano.

**La CI gira su `windows-latest` e su `ubuntu-latest`.** Il job Windows prova
quello che gira sulla postazione (`schtasks`, `pythonw`, `kernel32`,
`os.replace`) e il pacchetto compilato; il job Linux, con Python 3.11 come le
sessioni cloud, controlla il codice di uscita, che il crash di PySide6 6.12
rendeva diverso da zero dopo un conteggio tutto superato. Il job Windows esegue
anche `ruff --select E9,F63,F7,F82` e `compileall`: errori di sintassi e nomi non
definiti, non lo stile. In `setup-python` serve `cache-dependency-path`:
senza, l'azione cerca `requirements.txt` e il job fallisce.
Dependabot propone gli aggiornamenti di pip e delle azioni, PySide6 escluso dalla
6.12 in su.

**I job Windows installano il lock, quello Linux gli intervalli.**
`requisiti-windows.lock.txt` (Python 3.12, Windows, con gli hash) fissa le 37
librerie del pacchetto, PyInstaller compreso: due compilazioni dello stesso commit
non possono più contenere versioni diverse di onnxruntime o OpenCV.
`requisiti.txt` e `requisiti-compilazione.txt` restano gli intervalli scritti a
mano, con i commenti che motivano i limiti. Il job Linux installa invece le
versioni più recenti ammesse, di proposito: vede una libreria nuova prima che
entri nel lock. Lo stesso job esegue `pip-audit` sul lock, e può diventare rosso
senza modifiche al codice per una vulnerabilità appena pubblicata. Dopo una
modifica agli intervalli il lock si rigenera con il comando scritto nella sua
intestazione (`uv pip compile ... --upgrade`); una prova verifica che ogni
versione del lock rispetti gli intervalli. `vesta.py installa` e la sessione cloud
usano ancora `requisiti.txt`.

**I pesi si scaricano a una revisione fissata e con lo sha256 controllato**
(`PESI_DISPONIBILI` in `config.py`): un repository Hugging Face si aggiorna sul
posto, e il 27/10/2026 Pyronear ha aggiunto un commit ai pesi in uso. Chi cambia
pesi aggiorna revisione e sha256 insieme e ripete la baseline.

**Il controllo esterno riceve lo stesso giudizio della barra di stato.**
`Supervisore._controllo_esterno_se_dovuto()` contatta `url_controllo_esterno` ogni
`CONTROLLO_ESTERNO_SECONDI` (300) dal thread di manutenzione, con
`stato_postazione()` sull'istantanea: GUASTO, FERMO o `invio_attivo` spento
mandano a `/fail`, perché da fuori una sorveglianza che non avvisa vale quanto un
PC spento. L'URL è un segreto come il token: `dati_mascherati()` lo nasconde, e
l'errore di rete lo sostituisce con `***` prima del registro. Una prova lo
verifica.

**Un hook di Claude Code blocca i commit con dati o credenziali**
(`.claude/hooks/controlla_commit.py`, registrato in `.claude/settings.json`):
file di `VESTA-dati`, `config.json`, `.db`, `.onnx`, archivi dei pesi, e righe
nuove con un token Telegram o una password RTSP diversa dai segnaposto. Guarda
anche le modifiche non ancora aggiunte, perché scatta prima di un `git add` nella
stessa riga. `prove/` è escluso: contiene credenziali finte di proposito.
**Su Windows `python3` di solito non esiste**, e un hook che non parte non blocca
niente. Per questo lo si lancia con `controlla_commit.sh`:
- prova `python3`, `python` e `py -3`, e usa il primo che esegue davvero un
  comando (l'alias del Microsoft Store esiste ma non esegue niente);
- senza nessun interprete, blocca i soli `git commit`.

Claude Code esegue gli hook con Git Bash. I percorsi in `settings.json` sono tra
virgolette, perché la cartella utente può contenere spazi. `.gitattributes`
impone LF ai `.sh`, perché con CRLF bash si ferma alla prima riga. Una prova
esegue il lanciatore con bash, e su Windows con Git Bash.

**La copia di sicurezza giornaliera usa l'API di backup di SQLite**
(`Storico.copia_coerente`), non una copia del file: i motori scrivono mentre la
manutenzione copia. Si scrive in `<data>.parziale` e si rinomina alla fine, perché
una cartella datata senza lo storico sembrerebbe riuscita; la rotazione elimina
solo cartelle con il nome di una data. Un tentativo al giorno: un errore non
riempie il registro e lo segnala il rapporto giornaliero. Una prova lo verifica.

**Nomi di dati persistenti rinominati.** Chiavi di `config.json`
(`CHIAVI_RINOMINATE`, `CHIAVI_TELECAMERA_RINOMINATE`), colonne e stati dello
storico (`COLONNE_RINOMINATE`, `STATI_RINOMINATI` in `motore.py`) e la cartella
`evidenze/` diventata `immagini/` hanno una migrazione. Chi rinomina un altro
dato persistente deve aggiungerla, o le postazioni esistenti perdono
configurazione e storico.

## Regole sulle misure

I numeri e la loro storia sono in `docs/MISURE.md`: leggerla prima di cambiare un
valore predefinito, una soglia, K, la verifica temporale, la larghezza di analisi
o i pesi, poi rimisurare con la skill `misura-benchmark`. Le regole che il codice
deve rispettare:

- **K=3 è l'unico valore misurato.** K=6 perde metà degli incendi; la stima
  "(K-1) minuti di ritardo" è falsa.
- **Tasselli spenti per impostazione predefinita dal 02/11/2026** (22 incendi su
  30 contro 19). Non c'è migrazione: un `config.json` precedente ha `true` scritto
  e lo mantiene, per questo `avvertenze()` segnala i tasselli attivi, con i numeri.
- **`modo_verifica` diverso da `richiesta` richiede K>=3** (`Config.errori()`):
  `_immobile()` valuta da tre riquadri in su, e a K=2 un cespuglio genera
  un'allerta. Chi tocca il minimo di `_immobile()` rimisura la baseline.
- **`allerte_sospese_al_buio`** è per telecamera e spenta per chi non la sceglie:
  con `disattivata` di notte partono allerte sulle luci. Una prova lo verifica.
- **`immagine_monocromatica()`** fa mostrare BIANCO E NERO invece di NORMALE: la
  verifica non rileva niente senza colore. La prova fallirà quando la verifica
  rileverà qualcosa su un'immagine grigia, e allora l'avviso va tolto.
- **Il criterio della luminosità registra, non decide.** Scrive
  `allerta_criterio_luminosita` e `inizio_allerta_criterio_luminosita` nelle
  `metriche` dello storico, salva l'immagine al primo minuto di ogni episodio, la
  pagina Storico li conta, il benchmark scrive `ritardo_criterio_luminosita` e
  `premature_criterio_luminosita`. Il contatore `_conferme_criterio_luminosita`
  si azzera negli stessi punti di `_conferme_consecutive`, tranne quando il
  criterio supera il veto: chi modifica uno dei due modifica anche l'altro. Tre
  prove lo verificano.
- **`larghezza_analisi_consigliata()` dipende dalla RAM**, quindi `--predefinita`
  misura diversamente su computer diversi: `parametri()` del benchmark registra la
  larghezza effettiva. `APERTURA_MASCHERA` a 5 costa tre incendi a 640 px.
- **Le colonne `scartati_*` del CSV contano anche i minuti prima
  dell'ignizione**: per capire dove si ferma un incendio si riproduce la
  sequenza.
- **Nei documenti si riportano i numeri misurati**, con il loro intervallo, non
  frasi qualitative: 30 sequenze non distinguono differenze di 1-3 incendi.

## Stile

Tutto in italiano, identificatori compresi, con terminologia tecnica standard:
niente metafore o nomi colloquiali in identificatori, opzioni e testi.

**Commenti solo dove c'è un problema non evidente.** Niente docstring di modulo,
niente blocchi descrittivi, niente commenti che ripetono il codice: è una
decisione applicata a tutto il repository (commit `efd8424`). Un commento va
scritto solo se avverte di qualcosa che si scopre rompendo il codice.

Messaggi di commit: una riga, in italiano, che descrive cosa cambia per chi usa
VESTA, non l'elenco dei file modificati.

**Il nome della sezione si scrive solo come "VAB sez. C.M."** In codice,
documenti, commit e rilasci: mai per esteso, mai con la sigla della provincia.
