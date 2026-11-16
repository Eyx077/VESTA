---
paths:
  - "vesta/nativa/stato.py"
  - "vesta/nativa/widget/barra_stato.py"
  - "vesta/motore.py"
---

# Stato mostrato

- `stato_operativo()` (`nativa/stato.py`) non mostra NORMALE se
  `secondi_senza_ciclo` o `anteprima_ora` sono vecchi.
- `ultimo_jpeg_ora` si assegna solo dentro `_aggiorna_anteprima`, dopo una
  codifica riuscita. Ogni nuovo indicatore segue la stessa regola: si aggiorna
  dove il dato cambia davvero.
- Finché `anteprima_ora` è vuota la barra mostra IN AVVIO, e GUASTO oltre la
  soglia del ciclo fermo contata da `avviato_il`. Con FireWeb una lettura dura
  fino a 210 s.
- La barra ha altezza fissa (`RIGHE_DESCRIZIONE`): il testo in eccesso va nel
  tooltip.
