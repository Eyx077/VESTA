# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

VESTA rileva fumo da incendio boschivo da telecamere fisse (fino a sei sulla
stessa postazione). Python + PySide6,
Windows, CPU (ONNX). Il `README.md` spiega il progetto; qui ci sono i comandi e
le trappole.

**Cosa fare adesso sta in [`docs/ROADMAP.md`](docs/ROADMAP.md)**, primo
paragrafo. Il traguardo e' una postazione che sorveglia all'estate 2027.

## Comandi

```
python vesta.py prove              le prove automatiche -- l'unica verifica che conta
python vesta.py prove --lento      aggiunge la catena su un incendio VERO (serve --figlib)
python vesta.py diagnostica        cosa c'e' sulla macchina e cosa manca
python vesta.py installa           dipendenze + pesi
python vesta.py dati --figlib      scarica incendi veri (per --lento, dimostra, benchmark)
python vesta.py avvia --sorgente sintetica    l'interfaccia senza telecamera
python vesta.py impacchetta        compila l'exe e lo lancia per controllarlo
```

**Niente pytest, niente lint, niente typecheck.** `prove/test_vesta.py` e' scritto
a mano: il decoratore `@prova` **esegue la funzione al momento dell'import**, e
`main()` si limita a stampare il conteggio. Conseguenze pratiche:

- non esiste selezione per nome: importare il modulo fa partire tutte le prove;
- una `SyntaxError` in coda al file fa fallire anche le prove all'inizio;
- riferimento attuale: `73 superate, 0 fallite, 1 saltate`.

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

Un `MotoreVesta` per telecamera, ognuno nel suo thread -- una telecamera morta
costa fino a 66 s in `leggi()` e bloccherebbe le altre. Sopra c'e' `Supervisore`
(`motore.py`), che possiede storico, coda, rilevatore e le incombenze quotidiane
(potatura, memoria, battito): **un solo rilevatore ONNX per tutti**, dietro
`_lucchetto_rilevatore`, perche' la sessione non e' rientrante e la RAM non va
moltiplicata. L'interfaccia parla solo col `Supervisore`.

L'interfaccia (`vesta/nativa/`) non chiama mai il motore
direttamente ma legge `istantanea()`, un dizionario. I comandi lenti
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

**Il banco scrive il CSV riga per riga, non alla fine.** Un giro sulle 30
sequenze dura ore: la vecchia `scrivi_csv` in coda al `main` ha gia' buttato via
due ore di calcolo quando la sessione e' caduta. `ScrittoreProgressivo` apre il
file subito e fa `flush()` a ogni sequenza. Le colonne `scartati_fermo` e
`scartati_da_B` ci sono perche' senza di loro un peggioramento si vede ma non si
sa di chi sia la colpa -- `_immobile` o la verifica B -- e tocca rigiocare a mano.

**Una misura senza i suoi parametri non e' confrontabile.** Il benchmark
rigioca le sequenze con la `config.json` della macchina, non con i valori di
fabbrica: due CSV con ritardi diversi possono essere lo stesso codice con una K
diversa. Per questo `scrivi_csv` salva accanto un `<nome>.parametri.json` e
`--confronta` avverte quando la baseline ne aveva altri. Chi rigenera
`misure/baseline_30.csv` la misuri con `--predefinita`, o il numero in prima
pagina del README torna a descrivere una configurazione che non esiste.

**Alzare K non costa ritardo: costa incendi.** Misurato il 12/09/2026 a
parita' di codice su quattro sequenze (`misure/persistenza_k_4.csv`): K=3 le
rileva tutte e quattro (2, 3, 4, 38 min), K=6 ne rileva **due**. Un pennacchio
che deriva fra le celle mette insieme tre colpi su dieci minuti, non sei. Il
valore di serie e' 3 ed e' l'unico misurato; chi lo alza rimisuri, e non si
fidi del conto "(K-1) minuti di ritardo" che il README ha sostenuto per un anno.
Lo stesso giro dimostra che `_immobile` e la scadenza di B non fanno regredire
niente: a K=3 i quattro ritardi coincidevano con la baseline della 2.0.9 (quella
della 2.0.10 lavora a 2048 px e ne accorcia due).

**Il tiling non e' una vittoria netta, e' un compromesso misurato.** Su 18
sequenze FIgLib: +1 incendio su 18 e -0,4 min di ritardo, contro 2,7 volte i
falsi positivi su cielo pulito e 13 volte il costo (2,6 s contro 0,20 s su
3072x2048). Il default resta acceso, ma chi cita il tiling nei documenti citi
questi numeri, non la vecchia frase "vede molto meglio il fumo lontano", che
non era stata misurata.

**Le colonne `scartati_*` del CSV contano anche i minuti prima dell'ignizione.**
Lette da sole hanno fatto scrivere per un giorno che "dieci incendi arrivano a
B e B li scarta tutti", ed era falso: `20240908 rm-e` non ha nessuno scarto da B
dopo il fuoco, `20200202 hp-w` muore su `_immobile`. Chi vuole sapere dove muore
un incendio rigioca la sequenza e guarda gli esiti dal minuto dell'ignizione.

**I dodici incendi mancati dalla 2.0.9 non sono morti sul punteggio di B.**
Rigiocati fotogramma per fotogramma il 13/09/2026: dopo l'ignizione B ha sempre
risposto `statico` (maschera di variazione vuota), in nessuno ha dato un
punteggio. Cause guardando le immagini: fumo pallido contro la foschia che non
desatura (6), telecamera in bianco e nero (2), la rete che non lo vede o resta
sotto 0,3 (3), notte (1). **Abbassare `soglia_verifica_b` non ne recupera
nessuno**, e la scadenza di B nella baseline non ha mai fatto partire
un'allerta: `statico` e' il veto che protegge dai cespugli, e per costruzione
la scadenza non lo scavalca. Il veto non distingue un cespuglio da un fumo che
B non vede: e' li' la leva che resta, non nella soglia.

**Il lato di analisi decide quanti incendi B conferma, non solo la RAM.** B
lavora sul buffer ridotto e un pennacchio all'orizzonte e' largo pochi pixel:
17 incendi su 30 a 640 px, 18 a 960, 19 a 2048 (con apertura 3x3, stesse 30
sequenze). `lato_analisi_consigliato()` sceglie in base alla RAM, quindi
`--predefinita` misura cose diverse su macchine diverse: `parametri()` del banco
scrive il lato effettivo apposta, e una prova lo verifica. Chi riporta
`APERTURA_MASCHERA` a 5 rimisuri: a 640 px costa tre incendi. Le varianti che
recuperano di piu' (soglie a meta', "o" invece di "e") portano 5-7 falsi
allarmi sulle 19,7 ore di negativo: non sono state fatte di proposito, si
decidono coi dati della telecamera.

**Su un'immagine senza colore B non vede niente.** La maschera pretende un
calo di saturazione, che in bianco e nero non esiste (infrarosso, telecamere
monocromatiche). `senza_colore()` (`temporale.py`) lo riconosce e la fascia
dice SENZA COLORE invece di CALMO. La prova fallisce il giorno in cui B vedra'
una variazione su un'immagine grigia: allora l'avviso va tolto. Guardare solo
la luce sulle immagini grigie recupera `om-n` ma su `rm-s` (notte, luci di
citta') porta due falsi allarmi: non fatto apposta.

**Il riferimento della memoria si prende a buffer pieni.** Il battito avvisa
se la memoria raddoppia e cresce di 300 MB. Dodici fotogrammi a 2048 px sono
fino a 100 MB per telecamera: presi a VESTA appena accesa, sei telecamere
bastavano a fargli dire "la memoria sale" su una macchina sana.
`_memoria_se_e_ora` aspetta `FINESTRA_MINUTI` cicli su ogni telecamera, o
mezz'ora se una e' piantata.

**La persistenza non protegge da un falso positivo FERMO: lo premia.** Il filtro
K-di-N esiste contro il rumore transitorio; un sasso o un cespuglio centrano la
stessa cella tutte le volte. Le due difese sono in `temporale.py`: `_immobile()`
scarta un gruppo di riquadri che dopo K minuti si sovrappongono ancora al 92%
(il fumo cambia forma a ogni fotogramma, sempre), e la scadenza della verifica B
**non scatta quando B e' `statico`** -- B a zero per "variazione troppo piccola"
non e' indecisione, e' un no. Chi tocca la scadenza deve tenere separate le due
cose, o l'allerta riparte sui cespugli. Due prove lo verificano, e la prova
vecchia della scadenza girava su un riquadro immobile: era quello il difetto.

**Una sorgente sconosciuta non puo' alzare `SystemExit`.** E' una
`BaseException`: scavalca gli `except Exception` del supervisore, e una sola
telecamera con una cartella rinominata spegneva l'avvio di tutte le altre e del
guardiano (niente battito, niente potatura). `costruisci_sorgente` alza
`SorgenteSconosciuta`; il `SystemExit` sta in `avvia.py`, dove siamo davvero
sulla riga di comando. Una prova lo verifica.

**La telecamera non e' piu' un campo di `Config`.** C'e' `telecamere: List[Telecamera]`
(nome, sorgente, attiva, fov, azimut, zone); `_da_file` migra un `config.json`
vecchio coi campi piatti, e il nome della telecamera finisce in un nome di file
(`_nome_file`) e in una colonna dello storico aggiunta con `ALTER TABLE`. La
fascia di stato mostra la telecamera **peggiore** (`stato_postazione`), non quella
selezionata.

**L'allerta non puo' dire dov'e' il fuoco.** `Telecamera` porta
`latitudine`/`longitudine` (`Optional`, mai 0.0: (0, 0) e' un punto vero
nell'oceano) e il messaggio Telegram ne fa il link al punto di vista, piu' il
settore fra i bordi del riquadro. Un angolo da un punto solo non e' una
posizione: qualunque coordinata *sulla* direzione sarebbe una distanza
inventata, e su una mappa si legge come il fuoco. Una prova lo vieta.

**`Config.carica()` non e' in sola lettura.** Se il `config.json` e' rotto e
c'e' un `.bak`, lo riscrive. Va bene da riga di comando, non da una pagina
dell'interfaccia che voleva solo guardare: per questo `diagnostica(config=None)`
accetta una Config gia' in mano, e la pagina Storico le passa quella del
`Supervisore`. Sempre da li' la pagina legge il **rilevatore vero**
(`motore.rilevatore`), non quello che la config farebbe caricare: se i pesi
spariscono dopo l'avvio il motore ripiega sul finto, e un pannello che intanto
nomina un `.onnx` direbbe che VESTA sorveglia.

**`Config` e' un dataclass** (`vesta/config.py`). `_da_file` scarta le chiavi
sconosciute, il salvataggio e' atomico con `.bak`. `MotoreVesta.applica_config`
restituisce le chiavi "pesanti", quelle che impongono un riavvio del motore: se
aggiungi un campo che tocca sorgente, pesi o analisi, va aggiunto li'.

**Congelata, VESTA non ha ne' `.git` ne' l'albero del repository.** Tutto
quello che cerca un file accanto al sorgente passa da `vesta/percorsi.py`:
`risorsa()` legge `sys._MEIPASS`, `pesi_inclusi()` trova la rete dentro il
pacchetto, `cartella_eseguibile()` sa che congelata `sys.executable` **e'
VESTA.exe, non l'interprete**. La revisione la incide la build in
`vesta/_inciso.py` (ignorato da git), e `revisione()` la preferisce alla `.git`:
senza, la scatola nera non saprebbe dire quale VESTA ha prodotto un evento.
Chi aggiunge un percorso o un comando nuovo lo provi congelato, perche' l'exe e'
compilato **senza console**: se muore non stampa niente. Per questo
`diagnostica` scrive anche `VESTA-dati/diagnostica.json`, `impacchetta` lancia
il pacchetto finito con una cartella dati vuota prima di dire che ha finito, e
un secondo job di CI fa la stessa cosa a ogni push.

**`vesta/_inciso.py` va cancellato appena la build e' finita.** E' in
`.gitignore`, e `revisione()` lo preferisce alla `.git`: lasciarlo nell'albero
vuol dire che da li' in poi VESTA lanciata da sorgente dichiara per sempre la
revisione di quella compilazione, e `git status` non lo mostra. `impacchetta` lo
toglie in un `finally` e una prova pretende che da sorgente **non esista
affatto**: confrontarne solo il valore non basta, perche' un file inciso da una
build pulita dice la cosa giusta oggi e comincia a mentire al commit dopo.
Per lo stesso motivo la revisione incisa porta `-sporco` quando l'albero ha
modifiche **tracciate** non committate -- `--untracked-files=no`, altrimenti un
CSV di misura di passaggio marchia sporca una build pulita e il suffisso smette
di voler dire qualcosa. E `VESTA.spec` si rifiuta di girare senza
`VESTA_RADICE` e `VESTA_PESI`: compilato a mano produrrebbe un pacchetto senza
rete, saltando tutti i controlli.

**I pesi dentro il pacchetto vengono per ultimi.** `percorso_pesi_configurati()`
sta in `config.py` e non nel motore apposta -- `diagnostica()` deve poter dire
quale rete verra' caricata su una macchina a cui manca cv2, e la chiave `pesi`
serve a tutti e tre i chiamanti, non solo alla riga di comando. Prova
nell'ordine i pesi personali, quelli in `VESTA-dati/pesi`, e solo alla fine
`percorsi.pesi_inclusi()`: invertire l'ordine vuol dire che riallenare la
rete non serve a niente finche' non si ricompila. Una prova lo verifica. E se i
pesi non ci sono affatto il rilevatore diventa finto: `stato_operativo()` allora
dice **GUASTO**, perche' l'avviso del modello finto e' un `print` e congelata
non c'e' nessuna console che lo legga.

**Nel pacchetto non c'e' `huggingface_hub`** (ne' pyarrow, pydantic, PIL: 110 MB
che non girano mai), perche' serve a *scaricare* i pesi e nel pacchetto i pesi
ci sono gia'. `requests` invece serve, ed e' in `diagnostica()` apposta: senza,
l'allerta Telegram non parte. Chi congela un comando nuovo che scarica qualcosa
tolga l'esclusione da `VESTA.spec`.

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
