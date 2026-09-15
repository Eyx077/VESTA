# Scadenza del veto della verifica temporale

## Problema

Su 30 sequenze FIgLib VESTA rileva oggi **18 incendi**. Negli altri 12 il
rilevatore trova il fumo e la persistenza lo conferma; l'incendio si perde
all'ultimo passaggio, quando il `VerificatoreTemporale` lo scarta.

Il difetto è nel riferimento. `verifica()` confronta il fotogramma corrente con
`storia[0]`, il campione di `RITARDO_RIFERIMENTO` (4) minuti prima. Quando la
persistenza conferma, quel fotogramma **contiene già il fumo**: la maschera di
variazione risulta vuota, `frazione < AREA_MINIMA_FRAZIONE`, e la funzione
restituisce subito punteggio `0.000`. Non si tratta di un punteggio basso ma di
una misura mancante, trattata come esito negativo.

Il veto è assoluto e non scade. Misura: `20180813_FIRE_mg-w-mobo-c` raggiunge
**7 rilevamenti sui 3 richiesti** e non genera **nessuna** allerta.

Inoltre la forza della persistenza si perde appena la soglia è superata: `3/3`
e `11/3` hanno lo stesso peso.

## Misure

Benchmark su 30 sequenze FIgLib, con le uscite del rilevatore salvate in cache e
riprodotte (il rilevatore non ha stato fra un fotogramma e l'altro).

| configurazione | incendi | ritardo medio | allerte premature |
|---|---|---|---|
| attuale | 18/30 | 14.8 | 0 |
| riferimento corretto (campione senza fumo) | 16/30 | 13.9 | 0 |
| K3, verifica temporale con scadenza 5 min | 28/30 | 12.5 | 19 |
| K5, verifica temporale con scadenza 5 min | 27/30 | 15.1 | 9 |
| **K6, verifica temporale con scadenza 5 min** | **24/30** | **15.3** | **6** |
| K6, senza verifica temporale | 27/30 | 14.3 | 9 |
| K6, soglia del rilevatore 0.40, scadenza 5 | 17/30 | 15.2 | 2 |

Due risultati controintuitivi, entrambi verificati:

1. **Correggere il riferimento peggiora i risultati.** Con un riferimento senza
   fumo la maschera è ampia ma *stabile*, e `crescita` confronta la prima metà
   delle aree con la seconda: una regione già completa non cresce, e la
   verifica fallisce comunque. Il riferimento resta invariato.
2. **La verifica temporale non aggiunge informazione rispetto a un K più alto.**
   "K6 senza verifica" e "K5 con verifica a scadenza" producono lo stesso
   risultato (27/30, 9 premature). In ogni punto della curva, aumentare K
   ottiene lo stesso effetto della verifica con meno complessità.

Le 6 allerte premature della configurazione scelta sono state **esaminate una
per una**. Due (`20190715_MLOSouth3`, minuti 9 e 24) inquadrano un pennacchio di
fumo reale all'orizzonte: sono rilevamenti corretti, e l'etichetta FIgLib si
riferisce a un altro incendio. Le altre quattro sono cirri sottili, nuvole al
tramonto, controluce e foschia di valle: falsi allarmi reali, circa **3 al
giorno**.

## Decisioni

| | scelta | motivo |
|---|---|---|
| veto della verifica temporale | diventa un ritardo con scadenza | l'allerta sul fumo non deve dipendere dalla conferma della verifica |
| filtro del rumore | passa alla persistenza, K da 3 a 6 | il rumore si filtra dove si origina |
| riferimento della verifica | **invariato** | correggerlo peggiora i risultati, misurato |
| pesi delle metriche della verifica | **invariati** | fuori perimetro: la verifica non decide più da sola |
| punto di funzionamento | 24/30, circa 3 falsi allarmi al giorno | scelta dell'utente fra più incendi rilevati e meno allarmi |

## Progetto

**`vesta/temporale.py`.** Nuova costante `SCADENZA_VERIFICA = 5` e
`PERSISTENZA_K` da 3 a 6. `PipelineTemporale` riceve `scadenza_verifica` e
mantiene un contatore `_conferme_consecutive` dei cicli consecutivi con
persistenza confermata; il contatore si azzera quando la persistenza viene meno
o quando il riquadro cade in una zona esclusa. In `elabora()`, se la verifica è
sotto soglia ma `_conferme_consecutive >= scadenza_verifica`, l'allerta parte
comunque con stato **`allerta_per_scadenza`**. Con `scadenza_verifica = 0` il
veto torna assoluto, come alternativa se sul campo la scadenza si rivelasse
sbagliata.

Ogni esito contiene `verifica_concorde: bool`. Il campo è separato dallo stato
perché il motore sovrascrive `stato` (`in_pausa`, `notifica_sospesa`), e
l'informazione sull'origine dell'allerta non deve andare persa.

**`vesta/config.py`.** `persistenza_k` da 3 a 6; nuovo campo
`scadenza_verifica: int = 5` con limiti `(0, 60)` ed etichetta. Non richiede il
riavvio del motore: si applica subito come le altre soglie.

**`vesta/motore.py`.** La costruzione della pipeline e `applica_config`
propagano `scadenza_verifica`. `allerta_per_scadenza` entra fra gli stati che
salvano un'immagine.

**`vesta/notifiche.py`.** Un'allerta con `verifica_concorde` falso riporta una
riga aggiuntiva: la verifica temporale non ha confermato e l'allerta deriva
dalla sola persistenza. Chi riceve il messaggio deve sapere che l'allerta ha una
conferma più debole.

**`vesta/nativa/stato.py`.** `allerta_per_scadenza` conta come allerta nella
barra di stato e ha una propria etichetta nello storico.

## Installazioni esistenti

`config.json` conserva `persistenza_k = 3`: il nuovo valore predefinito **non si
applica a chi ha già salvato la configurazione**. Le note di rilascio devono
indicarlo, insieme al fatto che entrambi i valori si modificano dalle
impostazioni.

## Verifica

`python vesta.py prove`. Nuove prove:

- una pipeline con `scadenza_verifica = 2` e una verifica sempre negativa
  produce `allerta_per_scadenza` al secondo ciclo consecutivo confermato;
- con `scadenza_verifica = 0` lo stesso caso resta `scartato_verifica`;
- il contatore si azzera quando la persistenza viene meno;
- `verifica_concorde` è falso in quell'allerta e il messaggio Telegram lo
  riporta.

## Fuori dal perimetro

Revisione delle metriche della verifica temporale, modifiche al rilevatore o
alle sue soglie, telecamere multiple, e la misura dei falsi allarmi su immagini
negative reali. Quest'ultima è l'attività più utile successiva, perché i circa
3 falsi allarmi al giorno derivano da FIgLib, non dalla telecamera della
postazione.
