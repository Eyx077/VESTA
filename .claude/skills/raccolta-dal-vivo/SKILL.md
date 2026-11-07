---
name: raccolta-dal-vivo
description: Far girare VESTA per ore contro una telecamera reale pubblica (FireWeb, Montalbano) dal PC locale o dalla sessione cloud, archiviare i fotogrammi e misurare poi allerte e falsi allarmi. Da usare quando si chiede una prova dal vivo, una raccolta notturna o diurna, o di misurare i falsi allarmi su una telecamera vera.
---

# Raccolta dal vivo da una telecamera FireWeb

Il contesto è in `docs/FIREWEB.md`, i risultati delle raccolte precedenti in
`docs/MISURE.md` (*Montalbano dal vivo*).

## Regole che non si discutono

- **Mai chiamare `lib/PutCamPan.php`**: muove una telecamera condivisa con chi fa
  sorveglianza vera. VESTA usa solo `GetCamPan.php` e il JPEG pubblicato.
- Non servono credenziali FireWeb, e non vanno salvate da nessuna parte. Se
  l'utente ne incolla, ricordargli di cambiarle.
- Al CSN non si chiede niente.
- Le immagini restano fuori dal repository. La cartella dati va fuori dal clone:
  `/root/raccolta-<nome>` sul cloud, una cartella sotto `%USERPROFILE%\raccolte`
  sul PC, mai la `VESTA-dati` della VESTA installata. Nel repository entrano solo
  CSV di misura, con il loro `.parametri.json`, e testo.
- Invio Telegram spento (`invio_attivo=False`): una raccolta non deve mandare
  allerte a nessuno.

## Avvio

Lo script `raccogli.py` in questa cartella avvia un `Supervisore` vero e salva ogni
fotogramma letto in `$DATI/fotogrammi/AAAAMMGG_HHMMSS.jpg`. Storico e immagini
degli eventi vanno in `$DATI`, come su una postazione. Si ferma dopo `ORE` ore o
con un SIGTERM.

```
mkdir -p <cartella>/raccolta-<nome>
DATI=<cartella>/raccolta-<nome> PRESET=-153.21 ORE=6 \
    python .claude/skills/raccolta-dal-vivo/raccogli.py >> <cartella>/raccolta-<nome>/raccolta.log 2>&1
```

Variabili: `TELECAMERA` (29, Montalbano), `PRESET` (pan in gradi), `MODO`
(`disattivata` come deciso il 22/09, oppure `richiesta`: solo con `richiesta` la
pagina Storico conta le allerte del criterio della luminosità in prova), `BUIO`
(1 = allerte sospese al buio, decisione del 01/11), `PESI` (se i pesi non sono
nella cartella `pesi` della cartella dati di sviluppo), `SORGENTE` (per provare
con `sintetica`). Lo script rifiuta di partire con il rilevatore simulato.

## Sul PC locale

- Nessun limite di durata: `ORE=72` in un'attività Bash in sottofondo o in un
  terminale. Il computer non deve andare in sospensione (Impostazioni di Windows,
  Alimentazione), e lo schermo può spegnersi.
- La VESTA installata può restare aperta: la raccolta usa la propria cartella
  dati e non apre finestre.

## Sul cloud

- Lanciarlo come **attività Bash in sottofondo** (`run_in_background`, timeout
  7200000 ms): un processo con `nohup` o `setsid` muore quando la sessione resta
  inattiva, mentre un'attività in sottofondo tiene acceso il contenitore. Con
  `ORE=6` e il timeout di due ore servono tre attività di seguito; meglio
  `ORE=1.9` e rilanciare.
- **Programmare il controllo successivo come prima azione** di ogni controllo
  (`send_later`), non come ultima: il 22/09 un controllo interrotto prima di
  riprogrammarsi ha lasciato la raccolta ferma tre giorni.
- Una finestra del contenitore dura circa sei ore; i file in `/root` e nello
  scratchpad si perdono quando il contenitore viene riciclato. Prima della fine,
  le misure vanno nel repository come CSV.

## Analisi

1. Registrare le uscite del rilevatore sui fotogrammi archiviati. Il benchmark
   tratta le cartelle senza ignizione nel nome come negative:
   ```
   mkdir -p <cartella>/analisi && ln -s <cartella>/raccolta-<nome>/fotogrammi <cartella>/analisi/<AAAAMMGG>_<nome>
   python vesta.py benchmark --cartella <cartella>/analisi --registra-rilevatore \
       --cache <cartella>/analisi-cache --imposta modo_verifica=disattivata \
       --csv misure/<nome>.csv
   ```
   Su Windows `ln -s` di Git Bash copia la cartella invece di collegarla: usare
   `cmd //c mklink /J <analisi>\<AAAAMMGG>_<nome> <raccolta>\fotogrammi`, che non
   richiede i permessi di amministratore.
   Questo comando usa la `config.json` del computer per i parametri non impostati:
   controllare il `.parametri.json` prodotto.
2. `riproduci()` legge l'orario dal nome dei file: un riavvio della raccolta non
   unisce nella persistenza minuti lontani.
3. Le varianti (tolleranza, buio, K) si misurano con `--da-cache --cache
   <cartella>/analisi-cache`, in pochi secondi.
4. Riportare in `docs/MISURE.md`, sezione *Montalbano dal vivo*: ore raccolte, quante di luce, allerte con ora e
   descrizione dell'oggetto, cicli persi e perché. Un'allerta notturna su una luce
   va descritta con la dimensione del riquadro e l'IoU fra minuti consecutivi,
   perché è quello che decide se `_immobile()` la riconosce.
