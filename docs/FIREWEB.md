# Telecamera pubblica del Montalbano (FireWeb)

In pausa dal 03/11/2026. Le misure delle raccolte sono in
[MISURE.md](MISURE.md#montalbano-dal-vivo-settembre-2026), la procedura nella
skill `raccolta-dal-vivo`.

La telecamera *CSN 3 - Montalbano (PO)* è dei Volontari del CSN, pubblicata su
`https://fireweb.cvt-aib.org/`. Serve a vedere VESTA su un versante vero prima di
avere una telecamera propria. Nella configurazione guidata è *Telecamera
pubblica del Montalbano* (`fireweb://29@-109.6`: identificativo e pan del
preset).

## Regole

- **Mai chiamare `lib/PutCamPan.php`**: sposta una telecamera usata da chi fa
  sorveglianza vera. VESTA legge solo il JPEG e `GetCamPan.php`, entrambi
  pubblici.
- Al CSN non si chiede niente (decisione del 22/09/2026).
- Nessuna credenziale FireWeb serve, né va salvata.
- Invio delle allerte spento finché i falsi allarmi del versante non sono
  catalogati.

## Cosa espone il sito

Valori misurati il 16/09/2026: FireWeb non ha documentazione.

| cosa | valore |
|---|---|
| fotogramma | `webcam/C29_1920x1080.jpg`, JPEG 1920x1080, pubblico |
| aggiornamento | `Last-Modified` avanza ogni 15 secondi, a volte 30 |
| angolo corrente | `lib/GetCamPan.php?cam=29&Link=<link>&Grade=1`, prima riga il pan in gradi |
| telecamera | AXIS Q8685-E, coordinate `43.80020, 10.97499`, correzione d'angolo `-134.00` |

## Come si muove

Chi la muove non è VAB sez. C.M. A settembre si sono visti tre comportamenti:

- **giro di sette preset**, 15 secondi ciascuno, 105 secondi il giro. Ogni preset
  è una telecamera fissa con un fotogramma ogni 105 secondi;
- **ferma su una posizione**: il caso per cui VESTA è progettata;
- **rotazione continua**: nessun fotogramma viene consegnato e la barra va in
  GUASTO, che è l'indicazione giusta.

| preset | pan | azimut stimato (pan − 134°) |
|---|---:|---:|
| 1 | −170,8° | 55° |
| 2 | −109,6° | 116° |
| 3 | −50,8° | 175° |
| 4 | −0,1° | 226° |
| 5 | +50,0° | 276° |
| 6 | +87,1° | 313° |
| 7 | +141,5° | 8° |

L'azimut va verificato su un fotogramma diurno con due riferimenti noti, come
per ogni telecamera.

## `SorgenteFireWeb` (`vesta/sorgenti.py`)

Un URL `https://` del JPEG non basta: con il giro ogni fotogramma sarebbe un
preset diverso e la persistenza non confermerebbe mai. La sorgente:

- scarica il JPEG quando il pan è entro 0,5° dal preset, e prevede il ritorno
  del preset per non interrogare di continuo il sito. Dopo due giri (210 s)
  rinuncia con `FrameNonDisponibile`;
- consegna un fotogramma solo se `Last-Modified` è cambiato, e ricontrolla il
  pan dopo lo scaricamento;
- toglie le prime 140 righe (pan, tilt, orologio e logo in sovrimpressione);
- scarta un JPEG senza marcatore di fine e riprova uno scaricamento interrotto
  fino a tre volte.

## Parametri per Montalbano

| parametro | predefinito | Montalbano | perché |
|---|---:|---:|---|
| `persistenza_n` | 10 | 10, 14 se gira | col giro dieci minuti hanno 5-6 fotogrammi |
| `giorni_conservazione` | 60 | 180 | l'archivio serve alla taratura |
| `modo_verifica` | `richiesta` | `disattivata` | la verifica presuppone una telecamera rigida (22/09) |
| `allerte_sospese_al_buio` | spenta | attiva | di notte le luci piccole danno allerte (01/11) |
| `invio_attivo` | falso | falso | falsi allarmi non ancora catalogati |
