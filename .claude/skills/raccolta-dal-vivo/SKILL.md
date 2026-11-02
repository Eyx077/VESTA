---
name: raccolta-dal-vivo
description: Far girare VESTA per ore contro una telecamera reale pubblica (FireWeb, Montalbano) dalla sessione cloud, archiviare i fotogrammi e misurare poi allerte e falsi allarmi. Da usare quando si chiede una prova dal vivo, una raccolta notturna o diurna, o di misurare i falsi allarmi su una telecamera vera.
---

# Raccolta dal vivo da una telecamera FireWeb

Il contesto e i risultati delle raccolte precedenti sono in `docs/FIREWEB.md`.

## Regole che non si discutono

- **Mai chiamare `lib/PutCamPan.php`**: muove una telecamera condivisa con chi fa
  sorveglianza vera. VESTA usa solo `GetCamPan.php` e il JPEG pubblicato.
- Non servono credenziali FireWeb, e non vanno salvate da nessuna parte. Se
  l'utente ne incolla, ricordargli di cambiarle.
- Al CSN non si chiede niente.
- Le immagini restano fuori dal repository. La cartella dati va in `/root/...`,
  mai sotto `/home/user/VESTA`. Nel repository entrano solo CSV di misura, con il
  loro `.parametri.json`, e testo.
- Invio Telegram spento (`invio_attivo=False`): una raccolta non deve mandare
  allerte a nessuno.

## Avvio

Lo script `raccogli.py` in questa cartella avvia un `Supervisore` vero e salva ogni
fotogramma letto in `$DATI/fotogrammi/AAAAMMGG_HHMMSS.jpg`. Storico e immagini
degli eventi vanno in `$DATI`, come su una postazione. Si ferma dopo `ORE` ore o
con un SIGTERM.

```
mkdir -p /root/raccolta-<nome>
DATI=/root/raccolta-<nome> PRESET=-153.21 ORE=6 \
    python3 .claude/skills/raccolta-dal-vivo/raccogli.py >> /root/raccolta-<nome>/raccolta.log 2>&1
```

Variabili: `TELECAMERA` (29, Montalbano), `PRESET` (pan in gradi), `MODO`
(`disattivata` come deciso il 22/09, oppure `richiesta`), `BUIO` (1 = allerte
sospese al buio, decisione del 01/11), `PESI` (se i pesi non sono in
`~/VESTA-dati/pesi`), `SORGENTE` (per provare con `sintetica`). Lo script rifiuta
di partire con il rilevatore simulato.

## Il contenitore cloud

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
   mkdir -p /root/analisi && ln -s /root/raccolta-<nome>/fotogrammi /root/analisi/<AAAAMMGG>_<nome>
   python3 vesta.py benchmark --cartella /root/analisi --registra-rilevatore \
       --cache /root/analisi-cache --imposta modo_verifica=disattivata \
       --csv misure/<nome>.csv
   ```
   Questo comando usa la `config.json` del computer per i parametri non impostati:
   controllare il `.parametri.json` prodotto.
2. `riproduci()` legge l'orario dal nome dei file: un riavvio della raccolta non
   unisce nella persistenza minuti lontani.
3. Le varianti (tolleranza, buio, K) si misurano con `--da-cache --cache
   /root/analisi-cache`, in pochi secondi.
4. Riportare in `docs/FIREWEB.md`: ore raccolte, quante di luce, allerte con ora e
   descrizione dell'oggetto, cicli persi e perché. Un'allerta notturna su una luce
   va descritta con la dimensione del riquadro e l'IoU fra minuti consecutivi,
   perché è quello che decide se `_immobile()` la riconosce.
