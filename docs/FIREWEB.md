# Telecamera pubblica del Montalbano (FireWeb)

> **In pausa (03/11/2026)** finché VESTA non si installa e configura senza aiuto
> ([ROADMAP](ROADMAP.md)). I risultati delle raccolte dal vivo sono in
> [MISURE.md](MISURE.md#montalbano-dal-vivo-settembre-2026), la procedura nella
> skill `raccolta-dal-vivo`. Il diario delle prove di settembre è nella storia
> di git di questo file.

La telecamera **CSN 3 - Montalbano (PO)** è gestita dai Volontari del CSN e
pubblicata su `https://fireweb.cvt-aib.org/`. In attesa della telecamera della
sezione serve a due cose: raccogliere immagini negative di un versante reale e
far girare la catena su un panorama vero invece che su FIgLib. Nella
configurazione guidata è la scelta *Telecamera pubblica del Montalbano*
(`fireweb://29@-109.6`).

I valori qui sotto sono misurati interrogando il sito il 16/09/2026: FireWeb non
pubblica una documentazione.

## Cosa espone il sito

| cosa | valore misurato |
|---|---|
| fotogramma | `https://fireweb.cvt-aib.org/webcam/C29_1920x1080.jpg` |
| autenticazione | nessuna: il file è pubblico, servito da Apache |
| formato | JPEG 1920x1080, da 150 a 220 KB |
| aggiornamento | `Last-Modified` avanza di 15 secondi, a volte 30 |
| angolo corrente | `lib/GetCamPan.php?cam=29&Link=<link>&Grade=1`, risposta di 14 byte: prima riga il pan in gradi |
| pagina del visore | `EXT.php?id=29` |
| elenco telecamere | nella home, array JavaScript `Webcam[]`, 264 voci, 23 con JPEG diretto |
| `robots.txt` | assente (404) |
| indice di `/webcam/` | negato (403) |

Il record della telecamera nella home contiene id `29`, nome interno `Cam34`,
provincia `PO`, coordinate `43.80020000, 10.97499000`, correzione d'angolo
`-134.00`, modo angolo `2` (Axis, da 0 a ±180), dimensione `1920x1080` e un
tempo di aggiornamento di `15` secondi. L'EXIF del JPEG dice **AXIS Q8685-E**,
firmware 8.40.4.6, e riporta l'ora locale della ripresa.

Il login serve al comando della telecamera, non alla lettura: `lib/PutCamPan.php`
la sposta su un angolo. **VESTA non la chiama mai**: la telecamera è condivisa con
chi fa sorveglianza vera.

## Come si muove la telecamera

Chi decide come si muove la telecamera non è VAB sez. C.M. In dieci giorni di
settembre si sono visti tre comportamenti:

- **il giro di sette preset** (16/09). Ogni posizione resta pubblicata circa 15
  secondi, il giro completo dura **105 secondi**, e lo stesso preset torna
  allineato entro 3,3 pixel (misurato di notte su 28 fotogrammi, da ripetere di
  giorno). Per VESTA ogni preset è una telecamera fissa che consegna un fotogramma
  ogni 105 secondi;
- **ferma su una posizione** (−153,21° il 22-23/09, +147,07° il 27/09). È il caso
  per cui VESTA è progettata: un fotogramma al minuto e nessuna attesa;
- **la rotazione continua** (26/09), circa 11° ogni 6 secondi. Nessun pan resta
  uguale fra due interrogazioni, `SorgenteFireWeb` non consegna fotogrammi e la
  barra passa a GUASTO: è l'indicazione giusta, perché nessun settore è
  sorvegliato.

| preset | pan | azimut stimato (pan − 134°) |
|---|---:|---:|
| 1 | −170,8° | 55° |
| 2 | −109,6° | 116° |
| 3 | −50,8° | 175° |
| 4 | −0,1° | 226° |
| 5 | +50,0° | 276° |
| 6 | +87,1° | 313° |
| 7 | +141,5° | 8° |

L'azimut è una stima: deriva dalla correzione `-134.00` che FireWeb applica agli
angoli, e va verificato su un fotogramma diurno con due riferimenti noti
sull'orizzonte, come per qualsiasi telecamera di VESTA. I riferimenti di
calibrazione nel record di FireWeb sono valori segnaposto, quindi il sito non ha
una calibrazione da riusare.

Anche durante il giro qualcuno con un account può spostare la telecamera fuori
dai preset. La sorgente tratta come normale un preset che non compare per
qualche minuto.

## Perché serve una sorgente dedicata

L'URL del JPEG funziona già come sorgente `https://`, ma con il giro dei preset
la catena non può confermare niente:

- **un fotogramma al minuto prende un preset diverso ogni volta.** Chi interroga
  ogni 60 secondi salta quattro posizioni su sette, e ogni preset riceve un
  fotogramma ogni sette minuti: il filtro di persistenza, che ne vuole tre in
  dieci minuti nella stessa cella, non conferma mai;
- **la verifica temporale confronterebbe scene diverse**: il buffer mescolerebbe
  sette panorami;
- **le sovrimpressioni cambiano a ogni fotogramma.** Pan, tilt, orologio e logo
  CSN stanno nelle prime 135 righe (misurato sui pixel identici in 37
  fotogrammi). Il rilevatore li vede, e la verifica temporale li conta come
  variazione.

Inoltre con tilt −17,4° l'orizzonte sta in alto, attorno al 30% dell'altezza
(misurato di notte sulle luci dei paesi): il ritaglio va scelto su un fotogramma
diurno. Di notte, come per qualsiasi telecamera di VESTA, si vedono solo le luci.

## `SorgenteFireWeb`

`vesta/sorgenti.py`, con specifica `fireweb://29@-109.6`: identificativo della
telecamera su FireWeb e pan del preset.

- `leggi()` interroga `GetCamPan.php` e scarica il JPEG quando il pan dista meno
  di 0,5° dal preset. Attesa massima due giri, 210 secondi, poi
  `FrameNonDisponibile` con il motivo.
- **Non interroga di continuo.** La prima interrogazione parte subito, così una
  telecamera ferma sul preset consegna il fotogramma senza attese. Se il preset
  non c'è, la sorgente sa che tornerà 105 secondi dopo l'ultima volta che l'ha
  visto, e fino a 20 secondi prima non chiede niente al sito. Simulato su 200
  cicli: con il giro e 120 secondi di intervallo, 6,0 interrogazioni per
  fotogramma invece di 11; con la telecamera ferma e 60 secondi, 2,0. Nessun
  fotogramma perso.
- Consegna un fotogramma solo se il suo `Last-Modified` è diverso dall'ultimo:
  lo stesso scatto resta pubblicato quindici secondi, e due fotogrammi identici
  per la pipeline sono un oggetto fermo.
- **Ricontrolla il pan dopo lo scaricamento**, perché nel frattempo il giro può
  essere passato al preset successivo. Durante la rotazione continua il pan della
  sovrimpressione restava indietro di 5-20° rispetto a `GetCamPan.php`: se il
  giro dei preset riprende, va controllato anche sulla sovrimpressione.
- Ritaglia le prime 140 righe e restituisce 1920x940.
- Scarta un JPEG senza il marcatore di fine (il 26/09 il sito ne ha servito uno
  scritto a metà, che OpenCV decodifica lo stesso) e riprova fino a tre volte uno
  scaricamento interrotto (il 27/09, 6 cicli su 124).
- Usa `requests` con timeout separati per connessione e lettura e un `User-Agent`
  che nomina VESTA e VAB sez. C.M.; ogni errore passa da
  `maschera_credenziali_nel_testo()`.
- `costruisci_sorgente` riconosce `fireweb://` prima del ramo `https://`, e una
  specifica malformata solleva `SorgenteSconosciuta`, mai `SystemExit`.

Sei prove senza rete coprono l'instradamento, il ritaglio con il giro degli
angoli attorno a ±180°, la previsione del giro, l'immagine scritta a metà, lo
scaricamento interrotto e il mascheramento delle credenziali.

**Su Montalbano la verifica temporale è disattivata** (scelta del 22/09/2026):
presuppone una telecamera rigida a un fotogramma al minuto, e il giro può
riprendere in qualsiasi momento. Di conseguenza di notte partono allerte sulle
luci piccole, che `_immobile()` non riconosce come ferme. Dal 01/11/2026 su
Montalbano sono **sospese col buio** (`allerte_sospese_al_buio`): i numeri sono in
[MISURE.md](MISURE.md#due-correzioni-misurate-adottata-la-sospensione-col-buio).

## Una prova di un'ora dalla finestra

Va eseguita da chi ha la postazione, con un'ora di luce.

1. Impostazioni, una telecamera: sorgente `fireweb://29@<pan>` con il pan su cui
   la telecamera è ferma o il preset scelto, intervallo 60 secondi, verifica
   temporale `disattivata`, sospensione col buio attiva, invio delle notifiche
   spento.
2. Dopo un'ora la prova è superata se:
   - la barra di stato non è mai passata a GUASTO;
   - lo storico ha una sessantina di righe con la telecamera ferma, una trentina
     se gira, senza silenzi di dieci minuti;
   - l'anteprima cambia fra una riga e l'altra: due fotogrammi identici di
     seguito vogliono dire che il controllo su `Last-Modified` non funziona;
   - su un'immagine dello storico non resta traccia della banda `Pan/Tilt`, del
     logo CSN o dell'orologio.

Questa prova non dice quanti falsi allarmi genera il versante: per quello
servono giorni di immagini, con la skill `raccolta-dal-vivo`.

## Cosa resta da fare

- **Archivio.** Sette giorni di immagini, per sapere quante ore al giorno la
  telecamera resta a colori, quanta nebbia produce il versante e quali preset
  inquadrano bosco.
- **Taratura.** Con l'archivio, `collauda --negativo` misura i falsi allarmi del
  versante invece di quelli di FIgLib, e si sceglie `modo_verifica` per questa
  postazione. Fatto quando esiste una misura su almeno una settimana.
- **Al CSN non si chiede niente** (decisione del 22/09/2026). Il carico di VESTA,
  con la telecamera ferma e 60 secondi, è un'immagine e due interrogazioni del
  pan al minuto. Se un giorno si chiedesse, la domanda che conta è se esiste un
  accesso diretto: la Q8685-E espone uno snapshot HTTP e un flusso RTSP, senza
  sovrimpressioni e senza carico sul sito.

## Parametri per Montalbano

| parametro | valore predefinito | per Montalbano | perché |
|---|---:|---:|---|
| `intervallo_secondi` | 60 | 60 | da ferma un fotogramma al minuto; se gira ne arriva comunque uno ogni 105 s |
| `persistenza_n` | 10 | 10, 14 se gira | con il giro dieci minuti contengono 5-6 fotogrammi, e K=3 lascia poco margine |
| `giorni_conservazione` | 60 | 180 | l'archivio serve alla taratura |
| `modo_verifica` | `richiesta` | `disattivata` | scelta del 22/09; i falsi allarmi su FIgLib sono in MISURE.md |
| `allerte_sospese_al_buio` | spenta | attiva | decisione del 01/11 |
| `invio_attivo` | falso | falso | nessuna allerta finché i falsi positivi del versante non sono catalogati |
| zone escluse | nessuna | da tracciare | un palo o il traliccio tagliano la scena, secondo la posizione |

Se la telecamera gira il ritardo di rilevamento cresce, perché la baseline è
misurata a un fotogramma al minuto e il giro ne consegna uno ogni 105 secondi.

## Credenziali

**L'accesso non serve.** Il fotogramma, l'angolo e l'elenco delle telecamere
sono pubblici; l'account serve solo a spostare le telecamere, cosa che VESTA non
deve fare. L'integrazione non conserva nessuna credenziale di FireWeb.

Le credenziali del sito, se un giorno serviranno, vanno in `config.json` come
quelle RTSP, mai nel repository.
