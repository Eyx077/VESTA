---
paths:
  - "vesta/nativa/**"
---

# Interfaccia

`vesta/nativa/` usa solo PySide6: `app.py` (avvio, mutex di istanza singola,
QSS), `finestra.py` (barra laterale e pila di pagine), `pagine/`, `widget/`,
`stile.py` (palette, tipografia, foglio QSS generato).

**`EsecutoreComando` va mantenuto referenziato.** `QThreadPool` possiede il
`QRunnable` e lo distrugge al termine di `run()`: senza un riferimento viene
distrutto anche l'oggetto dei segnali, e il segnale `finito`/`fallito` già in
coda verso il thread grafico si perde, lasciando il pulsante disabilitato.
`nativa/esecutore.py` registra gli esecutori in `_in_esecuzione` e li rimuove al
ciclo di eventi successivo. Una prova lo verifica.

**Qt: `setStyle("Fusion")` prima del QSS**, altrimenti su Windows parte del
foglio di stile viene ignorata (`nativa/app.py`).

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
