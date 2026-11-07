---
paths:
  - "vesta/nativa/stato.py"
  - "vesta/nativa/widget/barra_stato.py"
  - "vesta/motore.py"
---

# Stato mostrato

**Lo stato mostrato deve corrispondere al motore.** Se il ciclo si blocca, la
barra di stato non può restare su NORMALE: `stato_operativo()`
(`nativa/stato.py`) controlla `secondi_senza_ciclo`, e controlla anche
`anteprima_ora`, perché il ciclo può proseguire mentre l'anteprima non si
aggiorna. Per questo `ultimo_jpeg_ora` si assegna in un solo punto, dentro
`_aggiorna_anteprima`, e solo dopo una codifica riuscita: assegnarla dal
chiamante la farebbe avanzare anche quando l'immagine non cambia. Una prova lo
verifica leggendo il sorgente. La stessa regola vale per ogni nuovo indicatore.
**Prima del primo fotogramma `secondi_senza_ciclo` non esiste**, e la barra lo
leggeva come zero: un motore bloccato nel primo ciclo mostrava NORMALE per
sempre. Con FireWeb una lettura dura fino a 210 s, e il 22/09 la prima prova dal
vivo ha mostrato quattro minuti di NORMALE senza un fotogramma. Ora, finché
`anteprima_ora` è vuota, la barra mostra IN AVVIO, e GUASTO oltre la stessa soglia
del ciclo fermo contata da `avviato_il`.

**La barra di stato ha altezza fissa.** Le descrizioni occupano da una a tre
righe e l'errore della telecamera non ha lunghezza massima: senza l'altezza
fissa di `RIGHE_DESCRIZIONE` righe (`nativa/widget/barra_stato.py`) l'immagine
sottostante si sposterebbe durante la lettura. Il testo in eccesso viene
troncato e compare per intero nel tooltip.
