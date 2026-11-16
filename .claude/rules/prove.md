---
paths:
  - "prove/**"
---

# Prove

- Il decoratore `@prova` esegue la funzione all'import: non c'è selezione per
  nome, e una `SyntaxError` in fondo al file fa fallire tutto.
- Conta il codice di uscita, non il conteggio. Su Linux si saltano le prove
  `@solo_windows`; ovunque si salta `catena su un incendio reale` senza
  `--estese` e FIgLib.
- Le prove lavorano in una cartella temporanea nuova. La `VESTA_DATI` indicata
  si legge soltanto, per FIgLib e i pesi. Per questo `test_vesta.py` ricarica
  `vesta.config` dopo aver cambiato la variabile.
