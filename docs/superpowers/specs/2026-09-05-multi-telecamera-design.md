# Più telecamere per postazione

## Problema

VESTA sorveglia una sola telecamera. `Config` contiene `sorgente`,
`campo_visivo_gradi`, `azimut_centro` e `zone_escluse` come campi di primo
livello; `MotoreTelecamera` costruisce una sola sorgente, una sola pipeline e
una sola pausa dopo l'allerta. Una postazione che sorveglia due versanti oggi
richiede due istanze di VESTA, due database, due gruppi Telegram e due finestre.

## Misure preliminari

**L'inferenza non è il vincolo.** Un fotogramma 1280x720 con l'analisi a
tasselli richiede circa 950 ms su un computer a 12 core (tre esecuzioni: 1140,
922, 938 ms). Con un fotogramma al minuto, tre telecamere occupano circa 3 s su
60.

**L'acquisizione lo è.** `SorgenteTelecamera.leggi()` riapre il flusso a ogni
lettura e ritenta 3 volte con 3 s di pausa e 20 s di timeout: una telecamera
guasta può richiedere circa 66 s. Un ciclo unico che scorre le telecamere in
sequenza farebbe attendere quelle funzionanti a causa di quella guasta, e il
sintomo apparirebbe come "VESTA non analizza più niente" invece di "la
telecamera 2 non risponde".

Conseguenza: **ogni telecamera ha un proprio thread**. Il rilevatore ONNX resta
unico, condiviso e protetto da un lock, così la RAM non si moltiplica.

## Decisioni

| Tema | Scelta | Motivo |
|---|---|---|
| Soglie (K, N, rilevatore, verifica temporale, scadenza, pausa dopo l'allerta) | uniche per tutte | scelta dell'utente; la taratura K6 con scadenza 5 vale per qualsiasi inquadratura |
| Geometria (campo visivo, azimut, zone escluse) | per telecamera | dipende dall'inquadratura, non dal sistema |
| Pausa dopo l'allerta e persistenza | per telecamera | riguardano incendi diversi |
| Rilevatore ONNX | uno condiviso, con lock | la RAM non si moltiplica; l'inferenza è breve |
| Numero di telecamere | massimo 6 | oltre andrebbero rivisti intervallo e risoluzione |
| Storico | un database, colonna `telecamera` | lo storico appartiene alla postazione |
| Telegram | un gruppo, il messaggio indica la telecamera | chi riceve deve sapere quale inquadratura controllare |

## Struttura

`config.py`: nuovo dataclass `Telecamera` (`nome`, `sorgente`, `attiva`,
`campo_visivo_gradi`, `azimut_centro`, `zone_escluse`) e `Config.telecamere`. I
quattro campi di primo livello escono da `Config`. `_da_file` converte un
`config.json` esistente in una lista con una voce, così la telecamera già
configurata non si perde.

`motore.py`: `MotoreTelecamera` diventa il motore **di una telecamera**: riceve
storico, coda, notificatore e rilevatore invece di costruirli (li costruisce se
non vengono passati, così resta utilizzabile da solo nelle prove e in
`collauda.py`). Nuovo `Supervisore`: possiede le parti condivise, l'elenco dei
motori e le operazioni della postazione, non della singola telecamera: pulizia,
controllo della memoria, rapporto giornaliero.

**Lo stato mostrato deve corrispondere al motore, anche con più telecamere.**
La barra di stato mostra lo stato **peggiore** fra le telecamere, non quello
della telecamera selezionata: altrimenti l'operatore vedrebbe la telecamera 1
in stato NORMALE mentre la 2 è bloccata da un'ora. `Supervisore.istantanea()`
espone `telecamere` (una voce per motore) e lo stato complessivo; la pagina
Sorveglianza mostra la telecamera selezionata, la barra di stato la peggiore.

`notifiche.py`: il messaggio indica la telecamera; il rapporto giornaliero le
riepiloga tutte.

Interfaccia: selettore della telecamera in Sorveglianza; in Impostazioni un
elenco con aggiunta, rinomina e rimozione, e i campi geometrici per telecamera
(l'editor delle zone esiste già e va collegato alla telecamera selezionata);
colonna e filtro nello Storico.

## Verifica

`python vesta.py prove`. Riferimento prima dell'intervento: 47 superate,
0 fallite, 1 saltate. Nuove prove: migrazione di un `config.json` precedente,
nomi duplicati, lock sul rilevatore condiviso, stato peggiore nella barra di
stato, colonna `telecamera` aggiunta a un database esistente.

## Fuori dal perimetro

Telecamere PTZ e giri di pattugliamento, telecamere su computer diversi, un
gruppo Telegram per telecamera, soglie per telecamera.
