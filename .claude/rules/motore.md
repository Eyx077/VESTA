---
paths:
  - "vesta/motore.py"
  - "vesta/notifiche.py"
  - "vesta/sorgenti.py"
  - "vesta/avvia.py"
---

# Motore, sorgenti e notifiche

- `costruisci_sorgente` solleva `SorgenteSconosciuta`, mai `SystemExit`: è una
  `BaseException` e scavalcherebbe gli `except Exception` del supervisore,
  fermando tutte le telecamere. `SystemExit` sta solo in `avvia.py`.
- Il token Telegram sta nell'URL delle API: ogni errore del bot passa da
  `maschera_credenziali_nel_testo()`.
- L'allerta riporta il settore fra i bordi del riquadro e il link al punto di
  osservazione, mai una coordinata stimata dell'incendio. `latitudine` e
  `longitudine` sono `Optional`, mai 0.0.
- Il riferimento della memoria si prende a buffer pieni
  (`_controllo_memoria_se_dovuto`), o dopo mezz'ora se una telecamera è
  bloccata.
- `_controllo_esterno_se_dovuto()` usa lo stesso giudizio della barra di stato:
  GUASTO, FERMO o `invio_attivo` spento mandano a `/fail`. L'URL è un segreto
  come il token.
- La copia giornaliera usa l'API di backup di SQLite (`Storico.copia_coerente`),
  scrive in `<data>.parziale` e rinomina alla fine. Un tentativo al giorno.
- Il messaggio di ripartenza parte una volta per avvio di Windows, entro
  `RIPARTENZA_ENTRO`, mai con sorgenti simulate. `avvio_sistema` e
  `stato_accesso_automatico` sono attributi di classe, perché le prove li
  sostituiscano.
- Un messaggio da reinviare si registra nello storico con `messaggio` (il
  dizionario da ricomporre) e `consegnato = 0`; `NULL` vuol dire nessun
  messaggio dovuto. Lo decide la registrazione (invio spento, sorgente
  simulata), mai l'esito dell'invio. Registrazione e `accoda` stanno
  sotto `coda.prenotazione`, come il reinvio: senza, un'allerta appena
  registrata partirebbe due volte.
- Il ritardo nel messaggio si calcola da `creato_il`, l'ora del PC, mai da
  `istante`, che con le sorgenti a tempo simulato è l'ora del fotogramma.
