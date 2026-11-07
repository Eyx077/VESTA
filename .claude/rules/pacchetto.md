---
paths:
  - "*.spec"
  - "strumenti/compila.py"
  - "strumenti/installatore.py"
  - "vesta/installatore.py"
  - "vesta/nativa/installatore.py"
  - "vesta/percorsi.py"
---

# Programma compilato e installazione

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
