# Piu' telecamere su una postazione

## Il problema

VESTA sorveglia una sola telecamera. `Config` porta `sorgente`, `fov_gradi`,
`azimut_centro` e `zone_ignorate` come campi piatti; `MotoreVesta` ne costruisce
una sorgente sola, una pipeline sola, un cooldown solo. Una postazione che guarda
due versanti oggi ha bisogno di due copie di VESTA, due database, due gruppi
Telegram e due finestre.

## Cosa e' stato misurato prima di decidere

**L'inferenza non e' il vincolo.** Un fotogramma 1280x720 con tiling attivo costa
~950 ms su una macchina a 12 core (tre giri: 1140, 922, 938 ms). Con un fotogramma
al minuto, tre telecamere occupano ~3 s su 60.

**La cattura sì.** `SorgenteTelecamera.leggi()` riapre lo stream a ogni lettura e
riprova 3 volte con 3 s di pausa e 20 s di timeout: una telecamera guasta puo'
costare ~66 s. Un ciclo unico che gira sulle telecamere in fila farebbe affamare
le sane dalla guasta -- e il sintomo sarebbe "VESTA non guarda piu' niente", non
"la telecamera 2 e' rotta".

Conseguenza: **ogni telecamera ha il suo thread**. Il rilevatore ONNX resta uno
solo, condiviso dietro un lucchetto, perche' la RAM non si moltiplichi.

## Decisioni

| Cosa | Scelta | Perche' |
|---|---|---|
| Soglie (K, N, A, B, scadenza, cooldown) | uniche per tutte | scelta dell'utente; la taratura K6+scadenza5 vale per qualunque inquadratura |
| Geometria (fov, azimut, zone) | per telecamera | e' geometria dell'inquadratura, non del sistema |
| Cooldown e persistenza | per telecamera | sono due incendi diversi |
| Rilevatore ONNX | uno condiviso, con lucchetto | la RAM non si moltiplica; l'inferenza e' corta |
| Numero di telecamere | massimo 6 | oltre servirebbe rivedere intervallo e risoluzione |
| Storico | un database, colonna `telecamera` | lo storico della postazione e' uno |
| Telegram | un gruppo, il messaggio dice quale | chi riceve deve sapere dove guardare |

## Forma

`config.py` -- nuovo dataclass `Telecamera` (`nome`, `sorgente`, `attiva`,
`fov_gradi`, `azimut_centro`, `zone_ignorate`) e `Config.telecamere`. I quattro
campi piatti escono da `Config`. `_da_file` migra un `config.json` esistente in
una lista di una voce: nessuno perde la telecamera gia' configurata.

`motore.py` -- `MotoreVesta` diventa il motore **di una telecamera**: riceve
storico, coda, notificatore e rilevatore invece di costruirli (li costruisce da
solo se non glieli passano, cosi' resta usabile da solo nelle prove e in
`collauda.py`). Nuovo `Supervisore`: possiede le parti condivise, la lista dei
motori e i compiti che sono della postazione e non della singola telecamera --
potatura, memoria, battito.

**Il motore non deve poter mentire, versione a piu' telecamere.** La fascia di
stato prende l'aggregato **peggiore**, non la telecamera selezionata: altrimenti
si guarda la 1 CALMA mentre la 2 e' ferma da un'ora. `Supervisore.istantanea()`
espone `telecamere` (una voce per motore) e l'aggregato; la pagina Sorveglianza
mostra quella scelta, la fascia mostra la peggiore.

`notifiche.py` -- il messaggio nomina la telecamera; il battito le riepiloga tutte.

Interfaccia -- selettore in Sorveglianza; in Impostazioni una lista con aggiungi,
rinomina, rimuovi e i campi geometrici per telecamera (l'editor delle zone esiste
gia', va legato alla telecamera scelta); colonna e filtro nello Storico.

## Verifica

`python vesta.py prove` -- riferimento prima dell'intervento: 47 superate,
0 fallite, 1 saltate. Prove nuove: la migrazione di un `config.json` vecchio, i
nomi duplicati, il lucchetto sul rilevatore condiviso, l'aggregato peggiore della
fascia di stato, la colonna `telecamera` aggiunta a un database esistente.

## Fuori scopo

Telecamere PTZ e ronde, telecamere su macchine diverse, un gruppo Telegram per
telecamera, soglie per telecamera.
