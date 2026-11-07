---
paths:
  - "prove/**"
---

# Prove

**Niente pytest, lint o typecheck.** `prove/test_vesta.py` non usa framework di test: il
decoratore `@prova` **esegue la funzione al momento dell'import**, e `main()`
stampa solo il conteggio. Conseguenze:

- non esiste selezione per nome: importare il modulo esegue tutte le prove;
- una `SyntaxError` in fondo al file fa fallire anche le prove iniziali;
- conta il codice di uscita, non il conteggio, che cambia a ogni PR: su Linux
  risultano saltate in più le tre prove decorate con `@solo_windows`.

Su Windows l'unica prova saltata è `catena su un incendio reale`, che richiede sia `--estese`
sia una sequenza FIgLib già scaricata.

**Le prove lavorano sempre in una cartella temporanea nuova.** La `VESTA_DATI`
indicata si legge soltanto, per FIgLib e i pesi della prova estesa. Prima la
usavano direttamente, con due conseguenze:
- sul desktop una cartella di sviluppo già usata dava cinque fallimenti alla
  seconda esecuzione;
- poiché `vesta.py` importa `vesta.config` prima delle prove, senza la variabile
  scrivevano storico, immagini e copie nella `~/VESTA-dati` vera.

Per questo `prove/test_vesta.py` ricarica `vesta.config` dopo aver cambiato la
variabile.
