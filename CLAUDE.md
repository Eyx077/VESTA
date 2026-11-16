# CLAUDE.md

VESTA rileva il fumo degli incendi boschivi da telecamere fisse (fino a sei per
postazione). Python + PySide6, Windows, CPU (ONNX).

**Si comincia da [`docs/STATO.md`](docs/STATO.md)**. Le cose da fare sono le
issue del repository (`gh issue list`), con l'etichetta di chi le fa (`Tommaso`,
`Claude`, `misura`) e il traguardo con la scadenza, raccolte nella
[bacheca](https://github.com/users/Eyx077/projects/1) (colonne Da fare, In
corso, Fatto); `docs/ROADMAP.md` ha le stagioni e i rischi. L'obiettivo è una postazione operativa per l'estate 2027.

Si lavora su rami brevi che diventano PR in bozza verso `master`, in cloud
(Linux, Python 3.11) o sul PC (Windows, Python 3.12, `docs/SVILUPPO.md`). La PR
che completa un'issue scrive `Chiude #N` nella descrizione: all'unione l'issue
si chiude da sola.

## GitHub per Tommaso

Tommaso non usa GitHub: le operazioni le fa Claude, quando lui le chiede a
parole ("unisci", "pubblica", "cosa c'è da approvare?").
- Prima di unire una PR si controlla che le prove siano verdi; prima di
  pubblicare una versione si usa `/rilascio`.
- Un lavoro nuovo emerso in sessione diventa un'issue, con etichetta e
  traguardo, e va aggiunto alla bacheca (`gh project item-add 1 --owner Eyx077
  --url <issue>`): non ci entra da solo. Quando si comincia un'issue la si
  sposta in *In corso*; chiusa, va in *Fatto* da sola.
- Si risponde in due righe, senza gergo: cosa è cambiato e cosa resta da fare a
  lui, con il link da aprire se serve.

Un numero si scrive in un posto solo: `README.md` per chi usa VESTA,
`docs/MISURE.md` per le misure, `docs/TECNICA.md` per il funzionamento. Le regole
di una sola parte del codice stanno in `.claude/rules/`, con i percorsi a cui si
applicano.

## Comandi

```
python vesta.py sviluppo                     prepara il PC: .venv, librerie del lock, pesi, prove
python vesta.py prove                        prove automatiche: l'unica verifica del progetto
python vesta.py prove --estese               aggiunge la catena su un incendio reale (richiede --figlib)
python vesta.py diagnostica                  dipendenze presenti e mancanti
python vesta.py scarica --figlib             scarica incendi reali (per --estese, dimostra, benchmark)
python vesta.py avvia --sorgente sintetica   interfaccia senza telecamera
python vesta.py compila                      compila programma e installatore, e li verifica
```

Skill di progetto: `misura-benchmark`, `raccolta-dal-vivo` e `rilascio` (parte
solo con `/rilascio`, perché pubblica una versione).

Sul PC `vesta.py` e gli script delle skill passano da soli al Python della
`.venv`. `vesta.py avvia` apre una finestra Qt: va eseguito con la sandbox
disattivata.

**Niente pytest, lint o typecheck.** `@prova` in `prove/test_vesta.py` esegue la
funzione all'import, senza selezione per nome. Conta il codice di uscita 0.

**Un hook blocca i commit con dati o credenziali** (`.claude/hooks/`), e blocca
l'intero comando: con `git add` e `git commit` nella stessa riga non parte
nemmeno `git add`.

## Architettura

`vesta.py` instrada i sottocomandi. **Gli import pesanti stanno dentro le
funzioni**, perché `vesta.py installa` deve partire senza dipendenze.

```
sorgenti.py    RTSP / USB / cartella / video / sintetica / preset FireWeb
   |
rilevatori.py  YOLO11s Pyronear su ONNX, soglia bassa per scelta
   |
temporale.py   FiltroPersistenza: K rilevamenti su N minuti nella stessa cella
   |           VerificatoreTemporale: la regione cresce, sale, resta ancorata?
   |           (misura la geometria, non è una seconda rete)
motore.py      MotoreTelecamera._esegui_ciclo -> storico SQLite -> notifiche sospese -> pausa dopo l'allerta
notifiche.py   CodaInvio -> Telegram, su un thread dedicato
```

Ogni telecamera ha un `MotoreTelecamera` sul proprio thread, perché una lettura
bloccata può durare 66 s. Il `Supervisore` (`motore.py`) possiede storico, coda,
rilevatore e manutenzione giornaliera. **Un solo rilevatore ONNX per tutte le
telecamere**, protetto da `_lock_rilevatore`: la sessione non è rientrante.

L'interfaccia (`vesta/nativa/`) legge solo `istantanea()` del `Supervisore`; i
comandi lenti passano da `EsecutoreComando`.

## Regole valide ovunque

- **I dati non stanno nel repository.** Installata VESTA usa `~/VESTA-dati`, da
  sorgente `~/VESTA-sviluppo` (`percorsi.cartella_dati()`); `VESTA_DATI` le
  sostituisce. Contengono `config.json` con **token Telegram e password RTSP**:
  non committarle e non stamparne il contenuto.
- **Credenziali nei log.** Ogni punto che stampa una sorgente o una risposta
  passa da `maschera_credenziali_nel_testo()` (`vesta/config.py`).
- **Lo stato mostrato corrisponde al motore**: un ciclo bloccato non può
  lasciare la barra su NORMALE (`.claude/rules/stato.md`).
- **Il programma compilato non ha console né il repository**: i file passano da
  `vesta/percorsi.py`, ogni comando nuovo si prova compilato, e la Guida non
  cita comandi (`.claude/rules/pacchetto.md`).
- **Un dato persistente rinominato vuole una migrazione**: chiavi di
  `config.json` (`CHIAVI_RINOMINATE`, `CHIAVI_TELECAMERA_RINOMINATE`), colonne e
  stati dello storico (`COLONNE_RINOMINATE`, `STATI_RINOMINATI`), cartelle.

## Misure

Prima di cambiare un valore predefinito, una soglia, K, la verifica temporale,
la larghezza di analisi o i pesi si legge `docs/MISURE.md`, e dopo si rimisura
con `misura-benchmark`. K=3 è l'unico valore misurato. Nei documenti vanno i
numeri misurati con il loro intervallo: 30 sequenze non distinguono differenze
di 1-3 incendi.

## Stile

- Tutto in italiano, identificatori compresi, con terminologia tecnica standard:
  niente metafore o nomi colloquiali.
- **Commenti solo dove avvertono di un problema non evidente**, in una o due
  righe: niente docstring di modulo, niente storia del codice, niente date o
  numeri che stanno in `docs/MISURE.md`, niente maiuscole per enfasi.
- Documenti: frasi brevi, niente doppioni fra file, niente racconto di come ci
  si è arrivati (quello sta nella storia di git).
- Messaggi di commit: una riga, in italiano, su cosa cambia per chi usa VESTA.
- Il nome della sezione si scrive solo "VAB sez. C.M.": mai per esteso, mai con
  la sigla della provincia.
