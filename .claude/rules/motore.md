---
paths:
  - "vesta/motore.py"
  - "vesta/notifiche.py"
  - "vesta/sorgenti.py"
  - "vesta/avvia.py"
---

# Motore, sorgenti e notifiche

**Il riferimento della memoria si misura a buffer pieni.** Il rapporto
giornaliero segnala un problema se la memoria raddoppia e cresce di 300 MB.
Dodici fotogrammi a 2048 px occupano fino a 100 MB per telecamera: con il
riferimento preso all'avvio, sei telecamere bastavano a segnalare una crescita
su un sistema sano. `_controllo_memoria_se_dovuto` attende `FINESTRA_MINUTI`
cicli su ogni telecamera, o mezz'ora se una telecamera è bloccata.

**Una sorgente sconosciuta non può sollevare `SystemExit`.** `SystemExit` è una
`BaseException`: sfugge agli `except Exception` del supervisore, e una sola
telecamera con una cartella rinominata impediva l'avvio delle altre e del
thread di manutenzione (niente rapporto giornaliero, niente pulizia).
`costruisci_sorgente` solleva `SorgenteSconosciuta`; il `SystemExit` sta in
`avvia.py`, dove l'esecuzione è davvero da riga di comando. Una prova lo
verifica.

**Il token Telegram sta nell'URL delle API.** L'errore di rete di `requests`
riporta l'URL intero, quindi `/bot<TOKEN>/sendMessage` finiva nel dettaglio della
consegna, nello storico e nel registro. `maschera_credenziali_nel_testo()`
maschera anche `bot<numero>:<token>`, e ogni errore del bot passa da lì. Una prova
lo verifica.

**L'allerta non indica la posizione dell'incendio.** `Telecamera` ha
`latitudine`/`longitudine` (`Optional`, mai 0.0: (0, 0) è un punto reale
nell'oceano) e il messaggio Telegram ne ricava il link al punto di
osservazione, più il settore fra i bordi del riquadro. Un angolo misurato da un
solo punto non è una posizione: qualsiasi coordinata lungo la direzione
implicherebbe una distanza stimata, che su una mappa sembrerebbe la posizione
dell'incendio. Una prova lo impedisce.

**Il controllo esterno riceve lo stesso giudizio della barra di stato.**
`Supervisore._controllo_esterno_se_dovuto()` contatta `url_controllo_esterno` ogni
`CONTROLLO_ESTERNO_SECONDI` (300) dal thread di manutenzione, con
`stato_postazione()` sull'istantanea: GUASTO, FERMO o `invio_attivo` spento
mandano a `/fail`, perché da fuori una sorveglianza che non avvisa vale quanto un
PC spento. L'URL è un segreto come il token: `dati_mascherati()` lo nasconde, e
l'errore di rete lo sostituisce con `***` prima del registro. Una prova lo
verifica.

**La copia di sicurezza giornaliera usa l'API di backup di SQLite**
(`Storico.copia_coerente`), non una copia del file: i motori scrivono mentre la
manutenzione copia. Si scrive in `<data>.parziale` e si rinomina alla fine, perché
una cartella datata senza lo storico sembrerebbe riuscita; la rotazione elimina
solo cartelle con il nome di una data. Un tentativo al giorno: un errore non
riempie il registro e lo segnala il rapporto giornaliero. Una prova lo verifica.

**Il messaggio di ripartenza.** `Supervisore.avvia()` manda una volta per avvio
di Windows il messaggio di ripartenza se VESTA parte entro `RIPARTENZA_ENTRO`
(15 minuti) dall'avvio del sistema, mai con sorgenti simulate: le macchine della
CI sono appena accese. Le due letture del sistema (`avvio_sistema`,
`stato_accesso_automatico`) sono attributi di classe del `Supervisore`, così le
prove le sostituiscono anche senza `__init__`.
