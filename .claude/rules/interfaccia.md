---
paths:
  - "vesta/nativa/**"
---

# Interfaccia

- Solo PySide6. `app.py` (avvio, istanza singola, QSS), `finestra.py`,
  `pagine/`, `widget/`, `stile.py` (palette e foglio QSS generato).
- `setStyle("Fusion")` va chiamato prima del QSS, altrimenti su Windows parte
  del foglio è ignorata.
- `EsecutoreComando` va tenuto referenziato (`_in_esecuzione`): senza, il
  segnale `finito`/`fallito` si perde e il pulsante resta disabilitato.
- Al primo avvio la sorveglianza non parte finché `da_configurare()` è vero, e
  si apre `configurazione_guidata.py`.
- `prova_sorgente()` (`sorgenti.py`) non solleva eccezioni e spiega l'errore.
  Il timeout di FFmpeg non si cambia: è una variabile d'ambiente del processo,
  condivisa con i motori in esecuzione.
- `trova_gruppi()` (`notifiche.py`) legge `my_chat_member` da `getUpdates`, che
  arriva anche con la privacy del bot attiva, e segue `migrate_to_chat_id`.
- Le prove della finestra sostituiscono `_esegui` e le chiamate di rete
  sull'istanza.
