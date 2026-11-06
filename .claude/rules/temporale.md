---
paths:
  - "vesta/temporale.py"
---

# Filtri temporali

**La persistenza conferma i falsi positivi fermi.** Il filtro K-di-N serve
contro il rumore transitorio; un sasso o un cespuglio cadono sempre nella
stessa cella. Le due difese sono in `temporale.py`: `_immobile()` scarta un
gruppo di riquadri che dopo K minuti si sovrappone ancora al 92% (il fumo
cambia forma a ogni fotogramma), e la scadenza della verifica temporale **non
interviene quando la verifica restituisce `statico`**: un punteggio nullo per
"variazione troppo piccola" è un esito negativo, non un'incertezza. Chi
modifica la scadenza deve mantenere separati i due casi, altrimenti le allerte
sui cespugli tornano. Due prove lo verificano; la prova precedente della
scadenza usava un riquadro immobile, ed era quello il difetto.

**`modo_verifica` diverso da `richiesta` richiede K>=3** (`Config.errori()`):
`_immobile()` valuta da tre riquadri in su, e a K=2 un cespuglio genera
un'allerta. Chi tocca il minimo di `_immobile()` rimisura la baseline.

**`immagine_monocromatica()`** fa mostrare BIANCO E NERO invece di NORMALE: la
verifica non rileva niente senza colore. La prova fallirà quando la verifica
rileverà qualcosa su un'immagine grigia, e allora l'avviso va tolto.

**Il criterio della luminosità registra, non decide.** Scrive
`allerta_criterio_luminosita` e `inizio_allerta_criterio_luminosita` nelle
`metriche` dello storico, salva l'immagine al primo minuto di ogni episodio, la
pagina Storico li conta, il benchmark scrive `ritardo_criterio_luminosita` e
`premature_criterio_luminosita`. Il contatore `_conferme_criterio_luminosita`
si azzera negli stessi punti di `_conferme_consecutive`, tranne quando il
criterio supera il veto: chi modifica uno dei due modifica anche l'altro. Tre
prove lo verificano.
