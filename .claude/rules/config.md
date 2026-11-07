---
paths:
  - "vesta/config.py"
---

# Configurazione

**`Config` è un dataclass** (`vesta/config.py`). `_da_file` scarta le chiavi
sconosciute e migra quelle rinominate (`CHIAVI_RINOMINATE`); il salvataggio è
atomico con `.bak`. `applica_config` restituisce le chiavi che richiedono il
riavvio del motore (`CHIAVI_RIAVVIO`): un nuovo campo che riguarda sorgente,
pesi o analisi va aggiunto lì.

**La telecamera non è un campo di `Config`.** `Config` contiene
`telecamere: List[Telecamera]` (nome, sorgente, attiva, campo visivo, azimut,
zone escluse); `_da_file` migra un `config.json` precedente con i campi piatti.
Il nome della telecamera finisce in un nome di file (`_nome_file_sicuro`) e in
una colonna dello storico aggiunta con `ALTER TABLE`. La barra di stato mostra
la telecamera **peggiore** (`stato_postazione`), non quella selezionata.

**Verifica temporale e intervallo si scelgono per telecamera.** `Telecamera`
ha `modo_verifica` e `intervallo_secondi` opzionali: `None` vuol dire il valore
generale di `Config`, quindi un `config.json` precedente non cambia. Chi legge
questi due valori passa da `Config.modo_verifica_di(telecamera)` e
`Config.intervallo_di(telecamera)`, mai dal campo generale: il motore, la barra di
stato, `riproduci()` e il file dei parametri del benchmark lo fanno già.
`Config.errori()` applica il vincolo K>=3 anche quando la verifica è spenta su una
sola telecamera. Una prova avvia due motori con valori diversi e controlla che
non si influenzino.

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

**`Config.carica()` modifica il file.** Se `config.json` è danneggiato ed esiste
un `.bak`, lo ripristina. Da riga di comando va bene, da una pagina
dell'interfaccia che deve solo leggere no: per questo `diagnostica(config=None)`
accetta una `Config` esistente, e la pagina Storico le passa quella del
`Supervisore`. La stessa pagina legge il **rilevatore in esecuzione**
(`motore.rilevatore`), non quello che la configurazione caricherebbe: se i pesi
vengono rimossi dopo l'avvio, il motore passa al rilevatore simulato, e un
pannello che mostrasse un `.onnx` indicherebbe una sorveglianza inesistente.

**I pesi inclusi nel pacchetto hanno la priorità più bassa.**
`percorso_pesi_configurati()` sta in `config.py` e non nel motore perché
`diagnostica()` deve indicare quale modello verrà caricato anche su un computer
senza cv2, e la chiave `pesi` serve a tutti e tre i chiamanti. L'ordine è: pesi
personalizzati, pesi in `VESTA-dati/pesi`, infine `percorsi.pesi_inclusi()`.
Invertirlo renderebbe inutile riaddestrare il modello fino alla ricompilazione.
Una prova lo verifica. Se i pesi mancano del tutto il rilevatore diventa
simulato e `stato_operativo()` mostra **GUASTO**, perché l'avviso del
rilevatore simulato è un `print` e il programma compilato non ha una console.

**I pesi si scaricano a una revisione fissata e con lo sha256 controllato**
(`PESI_DISPONIBILI` in `config.py`): un repository Hugging Face si aggiorna sul
posto, e il 27/10/2026 Pyronear ha aggiunto un commit ai pesi in uso. Chi cambia
pesi aggiorna revisione e sha256 insieme e ripete la baseline.

**Tasselli spenti per impostazione predefinita dal 02/11/2026** (22 incendi su
30 contro 19). Non c'è migrazione: un `config.json` precedente ha `true` scritto
e lo mantiene, per questo `avvertenze()` segnala i tasselli attivi, con i numeri.

**`allerte_sospese_al_buio`** è per telecamera e spenta per chi non la sceglie:
con `disattivata` di notte partono allerte sulle luci. Una prova lo verifica.
