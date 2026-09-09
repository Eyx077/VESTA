# La verifica fisica non puo' piu' vietare, puo' solo ritardare

## Il problema

Su 30 sequenze FIgLib, VESTA oggi rileva **18 incendi**. Gli altri 12 li vede:
il Modello A li trova e la persistenza li conferma. Li perde all'ultimo passo,
dove il `VerificatoreTemporale` (Modello B) li scarta.

Il difetto e' nel riferimento. `verifica()` prende come termine di paragone
`storia[0]`, il campione di `RITARDO_RIFERIMENTO` (4) minuti fa. Quando la
persistenza conferma, quel fotogramma **contiene gia' il fumo**: la maschera di
variazione esce vuota, `frazione < AREA_MINIMA_FRAZIONE`, e la funzione esce
subito con punteggio `0.000`. Non e' un punteggio basso: e' l'assenza di
misura, trattata come bocciatura.

Il veto e' assoluto e non scade. Misurato: `20180813_FIRE_mg-w-mobo-c` arriva a
**7 rilevazioni su 3 richieste** e non produce **nessuna** allerta.

Peggiora il fatto che la forza della persistenza viene buttata via appena il
cancello e' superato: `3/3` e `11/3` contano uguale.

## Cosa dicono le misure

Banco su 30 sequenze FIgLib, con le uscite del Modello A messe in cache e
rigiocate (`strumenti/` non tocca la rete: A e' senza stato per fotogramma).

| configurazione | incendi | ritardo medio | allarmi prematuri |
|---|---|---|---|
| oggi | 18/30 | 14.8 | 0 |
| riferimento "riparato" (campione pulito) | 16/30 | 13.9 | 0 |
| K3, B con scadenza 5 min | 28/30 | 12.5 | 19 |
| K5, B con scadenza 5 min | 27/30 | 15.1 | 9 |
| **K6, B con scadenza 5 min** | **24/30** | **15.3** | **6** |
| K6, B rimosso | 27/30 | 14.3 | 9 |
| K6, soglia A 0.40, B con scadenza 5 | 17/30 | 15.2 | 2 |

Due risultati contro-intuitivi, entrambi verificati:

1. **Riparare il riferimento peggiora.** Con un riferimento pulito la maschera
   e' grande ma *stabile*, e `crescita` confronta la prima meta' delle aree con
   la seconda: una macchia gia' completa non cresce. B fallisce lo stesso.
   Il riferimento non va toccato.
2. **B non aggiunge niente che K non faccia meglio.** "K6 senza B" e "K5 con B
   a scadenza" danno lo stesso identico punto (27/30, 9 prematuri). A ogni
   punto della curva, alzare K arriva dove arriva B con meno macchinario.

I 6 allarmi prematuri della riga scelta sono stati **guardati uno per uno**:
due (`20190715_MLOSouth3`, minuti 9 e 24) inquadrano un pennacchio di fumo vero
all'orizzonte -- sono rilevazioni corrette, e' l'etichetta FIgLib che parla di
un altro incendio. Gli altri quattro sono cirri sottili, nuvole al tramonto,
controluce e foschia di valle: falsi allarmi veri, circa **3 al giorno**.

## Le decisioni

| | scelta | perche' |
|---|---|---|
| il veto di B | diventa un ritardo con scadenza | il fumo non deve aspettare che B si convinca |
| il filtro del rumore | si sposta sulla persistenza, K da 3 a 6 | il rumore si toglie dove nasce |
| il riferimento di B | **non si tocca** | ripararlo peggiora, misurato |
| i pesi delle metriche di B | **non si toccano** | fuori scopo: B non decide piu' da solo |
| punto di funzionamento | 24/30, ~3 falsi al giorno | scelta dell'utente fra piu' incendi e meno disturbo |

## Il progetto

**`vesta/temporale.py`.** Nuova costante `SCADENZA_VERIFICA_B = 5` e
`PERSISTENZA_K` da 3 a 6. `PipelineTemporale` prende `scadenza_verifica` e
tiene un contatore `_consecutivi` dei cicli con persistenza confermata di
fila; si azzera quando la persistenza cade o quando la cella e' mascherata.
In `passo()`, se B e' sotto soglia ma `_consecutivi >= scadenza_verifica`,
l'allerta parte lo stesso con stato **`allerta_per_scadenza`**. Con
`scadenza_verifica = 0` il veto torna assoluto: e' la via d'uscita se sul
campo la scadenza si rivelasse sbagliata.

Ogni esito porta `b_daccordo: bool`. E' un campo separato dallo stato perche'
il motore riscrive `stato` (`in_cooldown`, `sospeso_admin`) e l'informazione
"chi ha portato questa allerta" non deve poter sparire per strada.

**`vesta/config.py`.** `persistenza_k` da 3 a 6; nuovo `scadenza_verifica_b:
int = 5` con limiti `(0, 60)` ed etichetta. Non e' una chiave pesante: si
applica a caldo come le altre soglie.

**`vesta/motore.py`.** Costruzione della pipeline e `applica_config`
propagano `scadenza_verifica_b`. `allerta_per_scadenza` entra nell'insieme
degli stati che salvano un'evidenza.

**`vesta/notifiche.py`.** Un'allerta con `b_daccordo` falso porta una riga in
piu': la verifica fisica non ha confermato, ha deciso la persistenza. Chi
riceve il messaggio deve sapere che e' un'allerta piu' debole.

**`vesta/nativa/stato.py`.** `allerta_per_scadenza` conta come allerta nella
fascia e ha la sua etichetta nello storico.

## Le installazioni gia' esistenti

`config.json` conserva `persistenza_k = 3`: il nuovo valore predefinito **non
raggiunge chi ha gia' salvato la configurazione**. Va detto nelle note di
rilascio, insieme al fatto che entrambi i valori si cambiano dalle
impostazioni.

## Verifica

`python vesta.py prove`. Prove nuove:

- una pipeline con `scadenza_verifica = 2` e un verificatore che boccia sempre
  produce `allerta_per_scadenza` al secondo ciclo confermato di fila;
- con `scadenza_verifica = 0` lo stesso caso resta `scartato_da_B` per sempre;
- il contatore si azzera quando la persistenza cade;
- `b_daccordo` e' falso in quell'allerta e il messaggio Telegram lo dice.

## Fuori scopo

Rifare le metriche di B, toccare il Modello A o le sue soglie, le telecamere
multiple, e la misura dei falsi allarmi su materiale negativo vero -- che
resta la cosa piu' utile da fare dopo, perche' i "~3 al giorno" vengono da
FIgLib, non dalla telecamera della postazione.
