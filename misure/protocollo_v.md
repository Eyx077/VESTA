# Regole per le proposte sugli incendi mancati

Scritte prima di qualunque misura sul banco V
([#42](https://github.com/Eyx077/VESTA/issues/42)). Si cambiano solo prima di
misurare, mai dopo aver visto un risultato.

## Proposte in gara, in quest'ordine

1. Modello temporale di Pyronear v0.6.1 con i pesi `tenacious-tiger` v8.3.0
   ([#25](https://github.com/Eyx077/VESTA/issues/25)), in OR con la pipeline di
   oggi: vota su ogni minuto confermato dalla persistenza, soglia di fabbrica
   0,7207, mai di notte o in bianco e nero.
2. Criterio della luminosità (≥ 3, a colori, non al buio), oggi in prova.
3. Modello temporale con la testa riaddestrata sul versante
   ([#43](https://github.com/Eyx077/VESTA/issues/43)), solo se pronto prima
   della misura su V.

Riferimento: VESTA di oggi, con i valori predefiniti (`--predefinita`).

## Insiemi

| insieme | file | uso |
|---|---|---|
| S | `baseline_30.csv` | solo non regressione |
| V | `banco_v.csv` | recupero, una sola misura il 28/02/2027 |
| N | i minuti prima dell'ignizione di S e V | solo per scartare |
| T | archivio del versante, settimane dispari e pari | falsi allarmi; le pari si guardano solo il 15/05/2027 |
| A | FIgLib 2016-2021 escluse le 30 di S | solo per addestrare la proposta 3, mai per misurare |

## Regole di decisione

- **Non regressione su S (31/01/2027):** nessuno dei 22 incendi perso, nessuna
  allerta prematura in più, ritardo mediano peggiore al più di 1 minuto, zero
  falsi allarmi sulle 19,7 ore negative.
- **Recupero su V (28/02/2027):** le proposte si provano nell'ordine sopra; la
  prima che non passa ferma le successive. Passa chi recupera almeno 8 incendi
  mancati dal riferimento perdendone al più 1 (McNemar esatto, p = 0,039). Un
  incendio conta come recuperato solo se l'allerta cade sulla zona del fumo,
  controllata a vista sull'immagine. Il guadagno deve restare con la soglia
  della proposta spostata del 25% nei due versi.
- **Falsi allarmi sul versante (decisione di Tommaso del 27/11/2026):** al più 2
  al giorno per telecamera se il recupero è provato su V, altrimenti 1, come
  limite superiore al 95%. Un giorno-telecamera conta se l'archivio di giorno è
  completo almeno all'80%.
- **Scelta finale (15/05/2027):** fra le proposte rimaste vince chi rispetta la
  regola dei falsi sulle settimane pari; a parità vince chi allerta prima.
  Entra nel programma spenta, e a giugno parte in prova.

## Costo

Per entrare nel programma il ciclo da un minuto non deve slittare, il giudice
non deve aggiungere più di 250 MB e la larghezza di analisi non deve scendere a
960 px ([#41](https://github.com/Eyx077/VESTA/issues/41), `docs/MISURE.md`).
