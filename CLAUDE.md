# CLAUDE.md

VESTA rileva il fumo degli incendi boschivi da telecamere fisse (fino a sei per
postazione). Python + PySide6, Windows, CPU (ONNX). Il `README.md` la descrive
per chi la installa e la usa.

**Si comincia da [`docs/STATO.md`](docs/STATO.md)**: cosa funziona, cosa si fa
adesso, dove sta ogni documento. Le attività sono in
[`docs/ROADMAP.md`](docs/ROADMAP.md); l'obiettivo è una postazione operativa per
l'estate 2027.

Si lavora su rami brevi che diventano PR in bozza verso `master`, in una sessione
cloud (Linux, Python 3.11) o sul PC (Windows, Python 3.12, `docs/SVILUPPO.md`).
Il programma di installazione lo compila e lo pubblica la CI (skill `rilascio`).

I documenti sono divisi per lettore, e un numero si scrive in un posto solo:
- `README.md`: chi installa e usa VESTA, in parole semplici;
- `docs/MISURE.md`: ogni misura, con i file di `misure/`;
- `docs/TECNICA.md`: funzionamento, programma compilato, licenze.

Le regole che valgono per una parte sola del codice stanno in `.claude/rules/`,
ciascuna con i percorsi a cui si applica, e si caricano quando si legge o si
modifica uno di quei file. Una regola nuova va lì, se non vale per tutto il
progetto.

## Comandi

```
python vesta.py sviluppo                     prepara il PC: .venv, librerie del lock, pesi, prove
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
contro una telecamera FireWeb, con lo script di raccolta) e `rilascio`, che parte
solo con `/rilascio` perché pubblica una versione.

Sul PC `vesta.py` e gli script delle skill passano da soli al Python della `.venv`
creata da `sviluppo`.
`vesta.py avvia` apre una finestra Qt: va eseguito con la sandbox disattivata.

**Niente pytest, lint o typecheck.** Il decoratore `@prova` di
`prove/test_vesta.py` esegue la funzione al momento dell'import: non esiste
selezione per nome. Conta il **codice di uscita 0**, non il conteggio. Le prove
lavorano sempre in una cartella temporanea nuova.

**Un hook blocca i commit con dati o credenziali** (`.claude/hooks/`). Blocca
l'intero comando: con `git add` e `git commit` nella stessa riga non viene
eseguito nemmeno `git add`.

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

## Regole valide ovunque

**I dati non stanno nel repository.** Il programma installato li tiene in
`~/VESTA-dati`, VESTA avviata da sorgente in `~/VESTA-sviluppo`
(`percorsi.cartella_dati()`), e `VESTA_DATI` le sostituisce entrambe: lo sviluppo
non tocca mai la VESTA che sorveglia sullo stesso PC. Contengono `config.json` con
**token Telegram e password RTSP**, `vesta.db`, `immagini/`, i pesi. Non
committarle e non stamparne il contenuto: `.claude/settings.json` vieta anche di
leggere `config.json` in queste due cartelle, non in una indicata con `VESTA_DATI`.

**Credenziali nei log.** `maschera_credenziali_nel_testo()` (`vesta/config.py`)
impedisce che una password RTSP finisca nel log: il messaggio di errore di
OpenCV contiene l'URL completo. Ogni nuovo punto che stampa una sorgente o una
risposta deve passare da questa funzione. Due prove lo verificano.

**Lo stato mostrato deve corrispondere al motore.** Se il ciclo si blocca o
l'anteprima non si aggiorna, la barra di stato non può restare su NORMALE. Ogni
nuovo indicatore si aggiorna solo dove il dato cambia davvero
(`.claude/rules/stato.md`).

**Il programma compilato non ha console né l'albero del repository.** Ogni
accesso a un file accanto al sorgente passa da `vesta/percorsi.py`, ogni nuovo
comando va provato nel programma compilato, e la Guida e gli avvisi della
finestra non citano comandi (`.claude/rules/pacchetto.md`).

**Nomi di dati persistenti rinominati.** Chiavi di `config.json`
(`CHIAVI_RINOMINATE`, `CHIAVI_TELECAMERA_RINOMINATE`), colonne e stati dello
storico (`COLONNE_RINOMINATE`, `STATI_RINOMINATI` in `motore.py`) e la cartella
`evidenze/` diventata `immagini/` hanno una migrazione. Chi rinomina un altro
dato persistente deve aggiungerla, o le postazioni esistenti perdono
configurazione e storico.

## Misure

I numeri e la loro storia sono in `docs/MISURE.md`: leggerla prima di cambiare un
valore predefinito, una soglia, K, la verifica temporale, la larghezza di analisi
o i pesi, poi rimisurare con la skill `misura-benchmark`.

**K=3 è l'unico valore misurato.** K=6 perde metà degli incendi; la stima
"(K-1) minuti di ritardo" è falsa.

**Nei documenti si riportano i numeri misurati**, con il loro intervallo, non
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
