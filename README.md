# VESTA (alpha)

VESTA rileva il fumo degli incendi boschivi nelle immagini di telecamere fisse,
da una a sei per postazione. Analizza un fotogramma al minuto per telecamera,
conferma il rilevamento su più minuti e invia l'allerta su Telegram con
l'immagine, la direzione e il nome della telecamera.

È un'applicazione desktop per Windows che funziona senza GPU, senza servizi
cloud e senza account. Da sorgente si installa con `vesta.py installa`, che
scarica le dipendenze e i pesi del modello (38,5 MB). In alternativa
`vesta.py compila` produce un programma di installazione di circa 200 MB che
include Python e guida l'installazione sulla postazione.

---

## Prestazioni misurate

La misura di riferimento usa **30 incendi reali** della raccolta FIgLib
(HPWREN / UC San Diego): telecamere fisse, un fotogramma al minuto, la stessa
cadenza di VESTA. I pesi sono quelli Pyronear, eseguiti su CPU.

| | VESTA | SmokeyNet su FIgLib |
|---|---:|---:|
| incendi rilevati | 22 su 30 (73%) | n/d |
| ritardo medio | 13,1 min | 3,12 min |
| ritardo mediano | 9,5 min | n/d |
| falsi allarmi | 0 su 19,7 ore senza incendi | n/d |

**VESTA non rileva 8 dei 30 incendi.** Sui 22 rilevati il ritardo va da 2 a
36 minuti. Con 30 sequenze l'intervallo al 95% va dal 56 all'86% degli
incendi. La sezione *Limiti noti* riporta le cause: quasi sempre il fumo è chiaro
contro la foschia oppure l'immagine è in bianco e nero, e la verifica temporale
non registra variazioni. Sulle 19,7 ore di immagini senza incendi, riprese dalle
stesse telecamere prima dell'ignizione, VESTA non ha generato nessun falso
allarme.

La misura è del 02/11/2026, con i valori predefiniti (`--predefinita`) su un
computer con 16 GB di RAM, quindi con la verifica temporale a 2048 px. Con meno
memoria il risultato cambia: fra 5 e 8 GB la verifica lavora a 960 px e rileva
19 incendi, sotto i 5 GB lavora a 640 px e ne rileva 18
(`misure/larghezza_960_30.csv`, `misure/larghezza_640_30.csv`). I parametri
usati, larghezza di analisi compresa, sono in `misure/baseline_30.parametri.json`.

Fino al 02/11/2026 l'analisi a tasselli era attiva per impostazione predefinita,
e la stessa misura dava 19 incendi su 30 (`misure/tasselli_30.csv`). Senza
tasselli VESTA recupera tre incendi (`rm-n` del 2018, `bm-e` del 2019, `rm-e` del
2024), controllati sulle immagini: le allerte sono sul fumo. Inoltre accorcia
sette ritardi e ne allunga sei, i più lunghi su `pi-s` e `lp-s`, da 9-10 a 17
minuti. Non ci sono allerte premature in nessuno dei due casi. Con 30 sequenze
tre incendi in più non sono una prova (McNemar p = 0,25): indicano una
direzione, ottenuta con un tredicesimo del calcolo.

Il **criterio della luminosità**, in prova, ne rileverebbe 24 su 30, sempre
senza allerte premature. Le sue allerte non partono: VESTA le registra nello
storico con l'immagine, per giudicarle sulla telecamera reale (sezione *Limiti
noti*).

Per ripetere la misura:

```
python vesta.py benchmark --confronta misure/baseline_30.csv
```

`misure/baseline_30.csv` contiene la tabella completa, sequenza per sequenza.
È versionata in git perché ogni modifica futura si confronti con questi valori.

---

## Avvio rapido

**Aprire `VESTA.bat`.** Il menu offre:

```
  SORVEGLIANZA
    1.  Avvia VESTA
    2.  Dimostrazione

  PREPARAZIONE
    3.  Installa o aggiorna le dipendenze
    4.  Scarica i pesi del modello
    5.  Scarica gli incendi reali per la dimostrazione
    6.  Avvio automatico all'accesso a Windows

    7.  Diagnostica
```

Collaudo, benchmark, prove e cronologia dello sviluppo servono a chi modifica
il codice: si usano da terminale e non compaiono nel menu.

Al primo avvio scegliere **3**, poi **1**. VESTA apre una propria finestra. In
Impostazioni → Telecamere inserire l'indirizzo RTSP, il campo visivo e
l'azimut, poi il token del bot Telegram, e salvare. Per ogni telecamera
aggiuntiva usare *Aggiungi*: ciascuna ha sorgente, calibrazione e zone escluse
proprie, mentre le soglie valgono per tutte.

Da terminale il comando è uno, con i suoi sottocomandi:

```
python vesta.py                              avvia la sorveglianza
python vesta.py dimostra                     riproduce un incendio reale nell'interfaccia
python vesta.py installa                     installa o aggiorna le dipendenze
python vesta.py scarica --pesi               scarica i pesi Pyronear
python vesta.py scarica --figlib             scarica sequenze FIgLib di incendi reali
python vesta.py collauda ...                 misura ritardo e falsi allarmi su una sequenza
python vesta.py benchmark                    riproduce tutte le sequenze e confronta i risultati
python vesta.py avvio-automatico --installa  avvia VESTA all'accesso a Windows
python vesta.py accesso-automatico --configura  Windows entra da solo dopo un riavvio
python vesta.py cronologia --apri            genera la cronologia dello sviluppo
python vesta.py prove                        esegue le prove automatiche
python vesta.py diagnostica                  verifica dipendenze e ambiente
python vesta.py compila                      compila VESTA e il programma di installazione
```

---

## Il programma compilato

`python vesta.py compila` crea due elementi in `dist\`.

**`VESTA-2.0.11-alpha-setup.exe`**, un file unico di circa 200 MB da copiare
sulla postazione. La procedura guidata chiede la cartella di destinazione, i
collegamenti sul desktop e nel menu Start e l'avvio automatico all'accesso a
Windows. Non richiede i permessi di amministratore: installa in
`%LOCALAPPDATA%\Programs\VESTA` per l'utente corrente. VESTA compare poi fra le
App installate di Windows, da cui si disinstalla.

**Dopo un'interruzione di corrente.** L'avvio automatico fa partire VESTA
all'accesso a Windows, non all'accensione: se il PC si ferma alla richiesta
della password, la sorveglianza resta ferma. La casella "Accedi a Windows
automaticamente dopo un riavvio" (o `VESTA.exe accesso-automatico --configura`)
attiva l'accesso automatico: Windows chiede i permessi di amministratore, VESTA
chiede la password dell'utente, la verifica e la salva cifrata come segreto del
sistema, lo stesso usato da Autologon di Microsoft, mai in chiaro nel registro.
Chi ha i permessi di amministratore su quel PC può comunque recuperarla: conviene
un utente Windows dedicato alla postazione. Il rapporto giornaliero segnala se
l'accesso automatico non è pronto, e quando VESTA riparte entro 15 minuti
dall'avvio di Windows manda un messaggio con l'ora del riavvio e i minuti di
sorveglianza persi.

**Il controllo esterno.** Il rapporto giornaliero dice che VESTA era ferma solo
il giorno dopo. In Impostazioni, Notifiche Telegram, si può inserire l'indirizzo
di un controllo di [Healthchecks.io](https://healthchecks.io) (piano gratuito,
periodo 5 minuti, margine 10): VESTA lo contatta ogni 5 minuti, e il servizio
scrive al gruppo Telegram se il segnale smette di arrivare, per un PC spento o
la rete assente. VESTA contatta l'indirizzo con `/fail` quando la sorveglianza
è degradata: telecamera guasta, rilevatore simulato o invio delle allerte
spento. L'indirizzo vale come una password: chi lo conosce può far risultare
VESTA viva, quindi resta in `config.json` e non compare nel registro.

**`dist\VESTA\`**, la cartella del programma contenuta nel programma di
installazione. Si può anche copiare su una chiavetta e avviare con `VESTA.exe`
senza installare. Contiene Python, Qt, OpenCV, ONNX Runtime e i pesi del
modello.

**Perché il programma installato è una cartella.** Un eseguibile a file unico
si estrae in una cartella temporanea a ogni avvio, e gli antivirus lo mettono
in quarantena più spesso. Su un computer che sorveglia senza operatore, una
quarantena ferma la sorveglianza senza segnalarlo. Il programma di
installazione si estrae una sola volta e lascia sul disco la cartella. Dal
doppio clic alla finestra passano circa sei secondi, durante i quali compare il
logo.

Il codice è lo stesso della versione da sorgente, con tre differenze.

- **Cinque comandi disponibili**: `avvia`, `avvio-automatico`,
  `accesso-automatico`, `diagnostica` e `disinstalla`. Gli altri richiedono il codice sorgente: `installa`, per
  esempio, esegue `python -m pip`, che nel programma compilato non esiste.
- **I dati restano separati**, in `%USERPROFILE%\VESTA-dati`. Per aggiornare si
  esegue il programma di installazione della nuova versione, che sostituisce
  l'intero programma. Se VESTA è aperta da quella cartella, l'installazione si
  interrompe e chiede di chiuderla. Storico, impostazioni e immagini restano
  intatti, anche dopo la disinstallazione.
- **I pesi inclusi nel pacchetto hanno la priorità più bassa.** Se in
  `VESTA-dati\pesi` ci sono altri pesi, o se le impostazioni indicano un modello
  riaddestrato, VESTA usa quelli: aggiornare il modello non richiede di
  ricompilare.

Né il programma di installazione né il programma sono firmati. **Quando il file
arriva da internet, SmartScreen segnala un editore sconosciuto**: per procedere
scegliere *Ulteriori informazioni* e poi *Esegui comunque*. Un certificato di
firma del codice eliminerebbe l'avviso, ma è a pagamento.

Al termine della build, `compila` avvia il pacchetto con una cartella dati
vuota, come sul computer di destinazione, e verifica che risponda, che riporti
la revisione e che contenga i pesi. Poi verifica il programma di installazione:
installa senza interfaccia in una cartella temporanea, avvia la VESTA
installata, controlla i pesi e la disinstalla. Se un controllo fallisce,
`compila` termina con errore e riporta le ultime righe stampate dall'eseguibile.
La CI ripete la verifica a ogni push, perché gli eseguibili sono compilati
**senza console** e un errore all'avvio non produrrebbe nessun output visibile.

**Il pacchetto riporta la revisione del codice.** Il pacchetto non contiene la
cartella `.git`, quindi la build scrive la revisione in
`vesta/_revisione_build.py`. Storico e `diagnostica` la mostrano, e serve a
stabilire quale versione di VESTA ha prodotto un evento. Una build da un albero
con modifiche non committate riporta il suffisso `-dirty` (per esempio
`abceeb6-dirty`), così nessuno attribuisce il comportamento a un commit che non
lo contiene. Per lo stesso motivo `VESTA.spec` non funziona da solo:
`pyinstaller VESTA.spec` salterebbe i controlli sui pesi e produrrebbe un
programma che non sorveglia.

---

## Esecuzione su CPU

VESTA usa **solo la CPU**, tramite ONNX Runtime.

Con un fotogramma al minuto il tempo disponibile per l'analisi è di **60
secondi**. Tempi misurati su un i5-12400F con i pesi `rapid-raccoon`:

| | inquadratura intera | analisi a tasselli |
|---|---:|---:|
| tutti i core (12 thread) | 0,20 s | 0,61 s |
| 2 thread (computer datato) | 0,35 s | **1,05 s** |

L'analisi occupa meno del 2% del minuto. Un computer del 2014, con core circa
quattro volte più lenti, resterebbe intorno ai 4 secondi.

Le misure sono su 1280x720. Il costo dell'analisi a tasselli cresce con il
numero di tasselli: sui fotogrammi FIgLib da 3072x2048 sale a **2,6 s contro
0,20 s**, tredici volte tanto. Senza tasselli, il valore predefinito, il
rilevatore riceve l'inquadratura intera ridotta a 1024 px.

**L'analisi a tasselli è spenta per impostazione predefinita dal 02/11/2026.**
Una prima misura su 18 sequenze FIgLib, a soglia 0,05 e K=3, le dava un vantaggio:

| | incendi rilevati | ritardo medio | falsi positivi su cielo sereno |
|---|---:|---:|---:|
| analisi a tasselli | 17/18 | 3,7 min | 27 fotogrammi |
| inquadratura intera | 16/18 | 4,1 min | **10 fotogrammi** |

(`misure/tasselli_18.csv`). Alla soglia predefinita di 0,30 e sulle 30 sequenze
della baseline il vantaggio si inverte: senza tasselli gli incendi rilevati sono
22 invece di 19, sempre senza allerte premature (`misure/baseline_30.csv` contro
`misure/tasselli_30.csv`). Una spiegazione plausibile, non verificata: la
persistenza tiene un solo riquadro per fotogramma, il più sicuro, e i falsi
positivi in più dei tasselli possono prendere il posto del fumo. Chi riattiva i
tasselli dalle impostazioni vede un avviso con questi numeri.

Una versione precedente supportava PyTorch, CUDA e Ultralytics. Richiedeva 2,5
GB di dipendenze invece di 70 MB, due percorsi di codice da verificare e
imponeva al progetto la licenza **AGPL-3.0** di Ultralytics, per ridurre un
tempo di analisi che occupava già meno del 2% del minuto. È stata rimossa.

**La GPU serve all'addestramento, non alla sorveglianza.** L'addestramento si
esegue su Colab quando serve, quindi la postazione non richiede hardware
dedicato.

---

## Funzionamento

```
   attesa
     │
     ▼  all'inizio di ogni minuto
   acquisizione del fotogramma ────── watchdog se la telecamera non risponde
     │
     ▼
   rilevatore: rete neurale YOLO11s Pyronear, soglia bassa per scelta
     │
     ▼
   filtro di persistenza: K rilevamenti su N minuti nella stessa zona
     │                    (predefinito: 3 su 10)
     ▼
   verifica temporale: la regione cresce, sale, resta ancorata al suolo?
     │                 ha bordi sfumati? la variazione è locale o globale?
     ▼
   storico (sempre, anche gli scarti) → notifiche sospese? → Telegram → pausa dopo l'allerta
```

**Perché non si acquisiscono raffiche di fotogrammi.** In pochi secondi un
pennacchio non cambia. Nebbia, nuvole basse, foschia e polvere si distinguono
dal fumo per l'evoluzione su 2-10 minuti. VESTA conserva quindi un buffer degli
ultimi 12 fotogrammi, uno al minuto.

**Il filtro di persistenza.** Una telecamera produce 1440 fotogrammi al giorno.
Con l'1% di falsi positivi per fotogramma si avrebbero 14 falsi allarmi al
giorno, e dopo pochi giorni la squadra smetterebbe di considerarli. Con K=3 su
N=10 e il vincolo spaziale servono tre errori indipendenti nella stessa cella
entro dieci minuti, e la probabilità si riduce di ordini di grandezza.

**Aumentare K fa perdere incendi.** Una versione precedente del README
sosteneva che K costasse soltanto «(K−1) minuti di ritardo». La misura del
12/09/2026 su quattro sequenze FIgLib, con lo stesso codice e K diverso
(`misure/persistenza_k_4.csv`), la smentisce:

| | rilevati | ritardo |
|---|---:|---:|
| K=3 | 4 su 4 | 2, 3, 4, 38 min |
| K=6 | **2 su 4** | 5, 5 min |

A K=6 due incendi non generano nessuna allerta: un pennacchio che si sposta fra
celle vicine accumula tre rilevamenti in dieci minuti, non sei. Il valore
predefinito è 3, l'unico misurato.

**Il filtro di persistenza non protegge dagli oggetti fermi.** Il calcolo
precedente vale per errori indipendenti. Un sasso, un cespuglio o un tetto che
il rilevatore classifica come fumo generano lo stesso errore nello stesso punto
a ogni fotogramma, e la persistenza li conferma. Due regole li gestiscono:
VESTA scarta come oggetto fermo un gruppo di riquadri che dopo K minuti si
sovrappone ancora al 92%, perché il fumo cambia forma a ogni fotogramma; e
quando la verifica temporale non rileva variazioni nella zona, il suo veto non
scade.

**La verifica temporale non usa una seconda rete neurale.** Due reti addestrate
sugli stessi dati tendono a sbagliare sugli stessi casi, e la doppia conferma
aggiunge poca informazione. La verifica temporale misura l'evoluzione
geometrica della regione, una grandezza diversa, quindi i suoi errori sono poco
correlati con quelli del rilevatore.

**Il veto della verifica temporale scade.** Se la persistenza resta confermata
per cinque cicli consecutivi e la verifica temporale continua a non
confermare, VESTA invia comunque l'allerta e nel messaggio dichiara la mancata
conferma. Su un pennacchio lontano e lento la geometria può restare sotto
soglia per mezz'ora, e un veto senza scadenza farebbe perdere l'incendio senza
segnalarlo. La scadenza si imposta in Impostazioni; con valore zero il veto non
scade.

**Il veto per assenza di variazioni non distingue un cespuglio da un fumo
invisibile alla verifica.** La verifica temporale restituisce `statico` quando
la maschera di variazione resta vuota, e questo accade anche con un pennacchio
chiaro contro la foschia o con un'immagine in bianco e nero. Nella baseline
della 2.0.9 la scadenza non ha generato nessuna allerta: tutti i dodici incendi
mancati si sono fermati su questo veto, nessuno su un punteggio basso.

**Il veto si può togliere, e costa dieci falsi allarmi al giorno.**
L'impostazione *Verifica temporale* ha tre valori. Con `richiesta`, il
predefinito, vale quanto descritto sopra. Con `disattivata` l'allerta parte
appena la persistenza conferma; con `scadenza_anche_statico` la scadenza vale
anche quando la verifica non misura nessuna variazione. Servono a una telecamera
su cui la verifica non può funzionare, per esempio in bianco e nero. Misurati
sulle stesse 30 sequenze FIgLib, con 19,7 ore di immagini negative, il
02/11/2026 senza tasselli:

| Verifica temporale | incendi | ritardo medio | falsi per telecamera-giorno |
|---|---:|---:|---:|
| `richiesta` (predefinito) | 22 su 30 | 13,1 min | 0 |
| `scadenza_anche_statico` | 28 su 30 | 11,1 min | 9,8 |
| `disattivata` | 29 su 30 | 9,5 min | 11,0 |

Con i tasselli i falsi allarmi erano più del doppio: 19,5 e 24,4 al giorno
(`misure/*_tasselli_30.csv`). Sei o sette incendi mai rilevati diventano
rilevati, e l'obiettivo di meno di un falso allarme al giorno salta di dieci
volte. Il modo intermedio non è un compromesso: costa un incendio e un minuto e
mezzo di ritardo per risparmiare un falso allarme al giorno. Entrambi i modi richiedono K di almeno 3, perché sotto quel
valore la persistenza conferma prima che lo scarto degli oggetti fermi possa
intervenire, e restano da usare con le notifiche disattivate finché i falsi
allarmi di quella postazione non sono catalogati.

---

## Segnalazione manuale

La catena descritta sopra privilegia l'assenza di falsi allarmi: K rilevamenti
su N minuti, poi la verifica temporale, infine Telegram. Richiede alcuni
minuti, un ritardo accettabile quando nessuno osserva lo schermo.

Quando un operatore vede il fumo, il pulsante **Segnalazione manuale** invia
l'allerta subito:

1. una finestra di conferma avverte che l'allerta è reale, non un messaggio di
   prova;
2. l'operatore traccia un rettangolo sulla zona con il mouse, oppure con le
   frecce (Maiusc ridimensiona, Ctrl sposta con precisione);
3. **Invia segnalazione** spedisce l'allerta. Prima dell'invio l'operatore può
   ridisegnare il rettangolo o annullare, così un clic sbagliato non genera
   un'allerta irrevocabile.

**La segnalazione manuale salta rilevatore, filtro di persistenza e verifica
temporale.** Salta anche la sospensione delle notifiche e la pausa dopo
l'allerta, che servono a evitare ripetizioni del sistema automatico. Se le
notifiche sono sospese, la finestra di conferma lo segnala prima dell'invio.
Dopo l'invio VESTA avvia la pausa, così il rilevamento automatico non ripete
l'allerta.

**La segnalazione manuale si distingue da un rilevamento automatico.** Il
riquadro nell'immagine è giallo invece che arancione e riporta l'etichetta
`MANUALE`. Il messaggio Telegram si apre con *ALLERTA FUMO: SEGNALAZIONE
MANUALE*, indica `Origine: segnalazione dell'operatore` e non riporta
confidenze. Nello storico l'evento ha stato `allerta_manuale` e la sua
immagine su disco, come gli altri.

---

## I pesi del modello

I pesi provengono da [Pyronear](https://pyronear.org), associazione francese
che gestisce una rete di telecamere antincendio insieme ai vigili del fuoco
(SDIS). I pesi usati da VESTA (`yolo11s_rapid-raccoon_v8.1.0`) sono rilasciati
con licenza **AGPL-3.0**: la scheda del modello su Hugging Face lo dichiara
perché sono addestrati con Ultralytics a partire dai suoi pesi (verificato il
01/11/2026). Il dataset `pyro-sdis` resta Apache-2.0.

Il modello è addestrato su fumo ripreso da **torri di avvistamento**: telecamera
fissa, pennacchio lontano, incendio agli inizi. È lo stesso caso d'uso di VESTA.

```
python vesta.py scarica --elenco-pesi     elenca i rilasci disponibili
python vesta.py scarica --pesi            scarica i pesi ONNX
python vesta.py scarica --figlib          scarica sequenze FIgLib di incendi reali
```

Le sequenze FIgLib servono a tre comandi: `dimostra` (riproduzione accelerata
nell'interfaccia), `collauda` (una sequenza, un verdetto) e `benchmark` (tutte
le sequenze, i valori riportati sopra).

> **Non usare il dataset FLAME.** Le immagini sono riprese da drone, da vicino,
> su incendi già sviluppati. Un modello addestrato su quel dominio ottiene buoni
> risultati in validazione e non rileva il fumo dalle torri di avvistamento.

---

## Addestramento

Il fine-tuning si esegue **su Colab**: richiede una GPU e 3,3 GB di dataset, e
serve di rado, quindi la postazione non deve ospitarne le dipendenze. Si
addestra su `pyronear/pyro-sdis`, si esporta in ONNX, si copia il file e lo si
indica nel campo `pesi_personalizzati` delle Impostazioni.

Il miglioramento più grande viene dalle immagini della postazione: 200-500
fotogrammi del panorama reale, annotati in formato YOLO, metà con fumo e metà
senza ma con casi difficili (nebbia, controluce, polvere). Sul sito specifico
contano più di diecimila immagini generiche, e sono il primo intervento da
provare sugli incendi non rilevati della tabella iniziale.

---

## Misurare

L'accuratezza per fotogramma dice poco. Le domande utili sono due: dopo quanto
tempo arriva l'allerta e quanti falsi allarmi genera il sistema. Due strumenti
rispondono a scale diverse.

**Una sequenza, un verdetto:**

```
python vesta.py collauda --incendio ./sequenza --ignizione auto
python vesta.py collauda --negativo ./settimana_senza_incendi
python vesta.py collauda --incendio A --negativo B --griglia
```

**Tutte le sequenze, il risultato complessivo:**

```
python vesta.py benchmark                                    tutte le sequenze in figlib/
python vesta.py benchmark --predefinita                      ignora config.json e usa i valori predefiniti
python vesta.py benchmark --imposta persistenza_k=3          modifica un parametro solo per questa misura
python vesta.py benchmark --csv misure/nuova.csv             salva una nuova baseline
python vesta.py benchmark --confronta misure/baseline_30.csv confronta con la baseline
```

Regola del progetto: **ogni modifica richiede prove e benchmark; se il
confronto segnala un peggioramento, la modifica si annulla.** Tre sequenze non
bastano perché la media dipende da pochi valori molto dispersi; trenta sono il
minimo affidabile.

**Il benchmark usa la `config.json` del computer.** Una soglia o una K diverse
spostano i risultati quanto una modifica al codice. Per questo ogni CSV ha
accanto un `.parametri.json` con i valori usati, e `--confronta` avvisa se la
baseline è stata misurata con parametri diversi. `--predefinita` produce una
misura ripetibile su un altro computer. Una tabella senza il file dei parametri
non è confrontabile con le altre.

Le immagini negative più utili vengono dalla postazione: con VESTA in funzione
per una settimana e l'invio disattivato, la cartella `immagini` raccoglie la
nebbia, i camini e le condizioni reali del sito.

---

## L'azimut

Ogni allerta riporta la direzione del fumo. Per una squadra "fumo a 212°, SSO"
è molto più utile della sola immagine.

La direzione non è una posizione: da un solo punto di osservazione si ottiene
una **semiretta**, e l'incendio si trova a una distanza sconosciuta lungo di
essa. Il messaggio riporta quindi il **settore** fra i due bordi del riquadro
(«settore 208°-216°») e, se le Impostazioni contengono le coordinate della
telecamera, il link alla mappa del punto di osservazione. Un punto a distanza
arbitraria su una mappa verrebbe letto come la posizione dell'incendio, quindi
VESTA non lo genera.

Una posizione richiederebbe una seconda postazione a qualche chilometro di
distanza (a pochi metri le due direzioni differiscono di un decimo di grado,
meno dell'errore di calibrazione), oppure un modello del terreno e una
calibrazione verticale, che VESTA non ha.

La calibrazione si esegue una volta per telecamera: si inquadrano due
riferimenti noti sull'orizzonte, se ne misura la direzione con una bussola e si
ricavano campo visivo e azimut del centro. I valori si inseriscono in
Impostazioni → Telecamere.

Con **due** telecamere in punti diversi, l'intersezione dei due azimut fornisce
la posizione dell'incendio, ed è la conferma più affidabile disponibile perché
le telecamere non condividono ottica né artefatti. VESTA gestisce più
telecamere in parallelo, un thread ciascuna, ma non calcola l'intersezione:
la ricava l'operatore dai due messaggi.

---

## Struttura del repository

```
VESTA.bat                   menu di avvio da sorgente
vesta.py                    punto di ingresso: instrada i sottocomandi
VESTA.spec                  configurazione PyInstaller del programma
Installatore.spec           configurazione PyInstaller del programma di installazione
vesta/
  avvia.py                  avvio della sorveglianza
  config.py                 configurazione persistente e scelta dei pesi
  percorsi.py               percorsi da sorgente e da programma compilato
  rilevatori.py             inferenza ONNX su CPU e rilevatore simulato
  sorgenti.py               RTSP, USB, cartella, video, sintetica
  temporale.py              buffer, filtro di persistenza, verifica temporale
  motore.py                 ciclo di analisi, storico SQLite, immagini
  notifiche.py              Telegram
  installatore.py           installazione, aggiornamento e disinstallazione
  nativa/                   interfaccia PySide6: finestra, pagine, widget, risorse
strumenti/
  scarica.py                verifica l'ambiente, scarica pesi e sequenze FIgLib
  collauda.py               ritardo di rilevamento e falsi allarmi su una sequenza
  benchmark.py              tutte le sequenze, baseline e confronto
  avvio_automatico.py       attività pianificata di Windows per l'avvio automatico
  cronologia.py             cronologia dello sviluppo
  compila.py                compila il programma e lo verifica
prove/
  test_vesta.py             prove automatiche (python vesta.py prove)
misure/
  baseline_30.csv           risultati di riferimento, sequenza per sequenza
  baseline_30.parametri.json  parametri della misura di riferimento
  tasselli_30.csv           la stessa misura con l'analisi a tasselli
  larghezza_*_30.csv        la stessa misura con la verifica a 960 e 640 px
  tasselli_18.csv           confronto fra analisi a tasselli e inquadratura intera
  persistenza_k_4.csv       K=3 contro K=6 con lo stesso codice
docs/
  TELECAMERA.md             scelta della telecamera
  SVILUPPO.md               preparazione di un PC per lo sviluppo
```

Dati, pesi, storico e immagini si trovano in `~/VESTA-dati` (percorso
modificabile con la variabile d'ambiente `VESTA_DATI`).

## Spazio su disco

Con un fotogramma al minuto lo storico cresce di 1440 righe al giorno, più
un'immagine per ogni fotogramma che supera il filtro di persistenza. Senza
pulizia il disco della postazione si riempirebbe in alcuni mesi e VESTA si
fermerebbe senza un motivo evidente.

All'avvio e poi una volta al giorno il thread di manutenzione chiama
`Storico.elimina_scaduti()`, che elimina righe e immagini più vecchie di
`giorni_conservazione` (60 per impostazione predefinita, modificabile in
Impostazioni). Elimina anche le immagini orfane, salvate su disco senza la riga
corrispondente perché il processo si è interrotto fra le due scritture.

**Le allerte non vengono mai eliminate.** Documentano cosa ha rilevato VESTA e
quando, servono a ricostruire un intervento e occupano poco spazio. Lo spazio
lo occupano le righe dei minuti senza eventi.

Il file di log ruota: 2 MB per file, 3 copie di riserva, **8 MB al massimo**.

**Copia di sicurezza.** Una volta al giorno la manutenzione copia lo storico e
`config.json` in `VESTA-dati\copie\AAAA-MM-GG\` e conserva le ultime sette
copie. Lo storico si copia con l'API di backup di SQLite, perché copiare il file
mentre un motore scrive darebbe un database incoerente. Le immagini restano
fuori. Se la copia non riesce, il rapporto giornaliero lo segnala. La copia sta
sullo stesso disco: protegge da un file danneggiato, non da un disco guasto. Per
quello va portata fuori dal PC, per esempio con Kopia verso un servizio cloud,
**cifrata**, perché `config.json` contiene il token Telegram e le password delle
telecamere. Per ripristinare: chiudere VESTA e copiare i due file della data
scelta in `VESTA-dati`.

## Cronologia dello sviluppo

`python vesta.py cronologia --apri` genera `cronologia/cronologia.html`: le
richieste e le operazioni svolte durante lo sviluppo di VESTA, in ordine
cronologico, in una pagina che si apre **senza connessione a internet**.

Per impostazione predefinita include **la sessione in corso**. Con `--tutte`
include tutte le sessioni del progetto, con `--sessione ID` una sessione
specifica.

La pagina si apre con il **Riepilogo delle richieste**: un riquadro per ogni
richiesta, con il numero di operazioni eseguite, i comandi falliti, i file
modificati, l'esito delle prove e il commit risultante. I conteggi derivano dai
comandi registrati e dai loro esiti, non dal resoconto finale. La durata
indicata è il tempo trascorso, pause comprese. Segue la **Cronologia
completa**, con ricerca e tre filtri: azioni, ragionamenti, voci di servizio.

Serve a ricostruire le decisioni a posteriori, per esempio perché è stata
scelta una certa soglia, con la data e il contesto.

VESTA maschera le credenziali prima di scrivere: URL RTSP con password,
token Telegram e campi di nome `token`, `password`, `chiave_accesso` o
`api_key`. La cartella `cronologia/` è in `.gitignore`, come `config.json`.

---

## Accesso ai comandi

Solo chi usa il computer della postazione può comandare VESTA.

Fino alla 2.0.4 l'interfaccia era una pagina web servita da VESTA, accessibile
anche fuori da `127.0.0.1` per un monitor in sede o per il telefono del
caposquadra. Questo richiedeva una porta aperta, una chiave di accesso, la
distinzione fra lettura e comando e il codice per gestirle. Dalla 2.0.5
l'interfaccia è un'applicazione desktop e la porta non esiste più.

Chi siede davanti al computer può comunque modificare `config.json` con un
editor di testo, quindi una password nell'interfaccia non aggiungerebbe
protezione. **La rimozione dell'accesso remoto è una scelta deliberata**: ha
eliminato una superficie d'attacco utile a poche persone.

Il rischio principale è **un'interruzione silenziosa degli invii**: qualcuno
disattiva `invio_attivo` e VESTA continua a sembrare in funzione mentre le
allerte non partono. Oggi questa modifica richiede l'accesso fisico alla
postazione. Se il monitor remoto tornasse necessario, andrebbe rivalutato
questo rischio prima della porta.

## Limiti della configurazione

`config.LIMITI` (`vesta/config.py`) definisce in un solo punto gli intervalli
validi della configurazione. Tre meccanismi lo usano:

- `Config.errori()`, che `aggiorna()` consulta **prima** di modificare un
  campo: applica tutte le modifiche o nessuna, e in caso di errore solleva
  `ValueError` con un messaggio che le Impostazioni mostrano all'utente;
- `Config.correggi_fuori_scala()`, chiamata da `carica()`: un `config.json`
  modificato manualmente con `persistenza_k=1` disattivava il filtro temporale
  senza avvisi; ora il valore rientra nei limiti e VESTA stampa la correzione;
- i minimi e i massimi dei campi numerici dell'interfaccia, che arrivano dalla
  configurazione (`_applica_limiti()` in `vesta/nativa/pagine/impostazioni.py`).
  In passato erano definiti nella pagina e divergevano: una prova legge il
  sorgente e impedisce che succeda di nuovo.

`Config.avvertenze()` segnala le configurazioni valide ma probabilmente non
volute: invio disattivato, soglia fuori dall'intervallo consigliato, K basso,
pausa dopo l'allerta a zero. Non blocca il salvataggio; le avvertenze compaiono
in Impostazioni.

**Una `config.json` esistente non riceve i nuovi valori predefiniti.** `_da_file`
conserva i valori presenti, così un aggiornamento non modifica le soglie di una
postazione. Di conseguenza, cambiare un valore predefinito non ha effetto dove
VESTA è già configurata. Il pulsante **Ripristina valori predefiniti** in
Impostazioni reimposta i sei parametri dell'analisi, elenca le modifiche e
lascia all'utente il salvataggio.

---

## Limiti noti

- **VESTA non rileva tutti gli incendi.** Nella baseline (30 incendi FIgLib,
  `misure/baseline_30.csv`) 8 incendi non generano nessuna allerta. Per una
  dimostrazione conviene scegliere una sequenza fra quelle rilevate.

  **Le cause.** Il 13/09/2026 i dodici incendi non rilevati dalla 2.0.9 sono
  stati riprodotti fotogramma per fotogramma, registrando la risposta della
  verifica temporale ed esaminando le immagini:

  | causa | incendi |
  |---|---:|
  | fumo chiaro contro la foschia: la verifica temporale non rileva variazioni | 6 |
  | telecamera in bianco e nero: la verifica temporale non può rilevare il fumo | 2 |
  | il rilevatore non vede il fumo o resta sotto la soglia di 0,3 | 3 |
  | notte: è visibile solo il bagliore | 1 |

  In nessuno dei dodici casi la verifica temporale ha restituito un punteggio
  basso. Dopo l'ignizione ha sempre risposto `statico`, perché la maschera
  richiede che lo stesso pixel perda saturazione **e** cambi luminosità, mentre
  il fumo lontano produce solo uno dei due effetti. Abbassare `soglia_verifica`
  non ne recupera nessuno. Una versione precedente del README sosteneva che
  dieci incendi arrivassero alla verifica e venissero scartati: il conteggio
  includeva gli scarti precedenti all'ignizione ed era errato.

  La 2.0.10 corregge in parte il problema: la verifica temporale lavora a 2048
  px sui computer con almeno 8 GB di RAM e usa un'apertura morfologica di 3 px
  invece di 5. Recupera uno dei sei incendi con fumo chiaro (`bi-w`, a 36
  minuti), e gli undici incendi non rilevati si ripartiscono in 5, 2, 3 e 1.
  Dal 02/11/2026 l'analisi senza tasselli ne recupera altri tre e ne restano
  otto. Sotto i 5 GB la verifica lavora a 640 px e rileva 18 incendi su 30. Le
  varianti che tolgono il veto recuperano più incendi ma generano falsi
  allarmi, e le 19,7 ore di immagini negative FIgLib non bastano a sceglierne
  una: la scelta richiede le immagini della telecamera reale.

  **Il criterio della luminosità è in prova.** Dove la verifica non vede
  variazioni, VESTA controlla se la zona del rilevamento si è schiarita o
  scurita rispetto ai dintorni. Sulle 30 sequenze recupera due incendi con fumo
  chiaro contro la foschia (`pi-e` del 2020 e `bh-w` del 2023), senza allerte
  premature. Il margine è sottile: alzando la soglia da 3 a 4 non recupera
  niente, abbassandola a 2 genera allerte premature. Per questo le sue allerte
  non partono. Lo storico le registra con l'immagine, e la pagina Storico le
  conta. Si adotterà solo se sulla telecamera della postazione indicano fumo e
  non nuvole o variazioni di luce.
- **Con immagini in bianco e nero VESTA non genera allerte automatiche.**
  Infrarosso notturno e telecamere monocromatiche non hanno colore, e la
  verifica temporale riconosce il fumo da un calo di saturazione. La barra di
  stato mostra **BIANCO E NERO** invece di NORMALE. La segnalazione manuale
  resta disponibile.
- **Di notte VESTA non vede il fumo.** Senza luce il fumo non è visibile, e
  molti incendi dolosi iniziano di notte. La squadra deve saperlo.
- **VESTA non sostituisce la sorveglianza umana.** Ogni allerta va verificata
  prima di inviare una squadra, e il messaggio Telegram lo ricorda.
- **Falsi positivi prevedibili**, in ordine di frequenza: nebbia mattutina e
  nubi basse, foschia in controluce all'alba, polvere da strade sterrate e
  mezzi agricoli, abbruciamenti autorizzati (che producono fumo reale e
  richiederebbero un elenco di esclusioni), camini in inverno, ragnatele
  sull'obiettivo, variazioni di esposizione automatica. Le zone escluse
  gestiscono le sorgenti fisse; il filtro temporale gestisce le altre.

---

## Licenze

Codice di VESTA: uso libero.
Pesi Pyronear usati da VESTA: **AGPL-3.0** (scheda del modello
`pyronear/yolo11s_rapid-raccoon_v8.1.0`, verificata il 01/11/2026).
Dataset `pyro-sdis`: Apache-2.0.
OpenCV: BSD. ONNX Runtime: MIT. **PySide6/Qt: LGPL-3.0.**

La LGPL si applica dalla 2.0.5, da quando l'interfaccia usa Qt. È un copyleft
debole: chi riceve VESTA deve poter sostituire Qt con un'altra versione, ma il
codice di VESTA non diventa LGPL. Il pacchetto lo consente perché le librerie Qt
restano file separati accanto all'eseguibile.

**Ultralytics usa invece la AGPL-3.0**, un copyleft forte che si estende anche a
chi offre il programma in rete, ed è uno dei motivi per cui è stato rimosso
insieme al supporto GPU. Il codice di Ultralytics non è più in VESTA, ma i pesi
Pyronear sì, e portano la stessa AGPL-3.0: il programma di installazione li
contiene, quindi chi lo distribuisce, per esempio a un'altra sezione VAB, deve
rispettare anche quella licenza oltre alla LGPL di Qt. Quali obblighi ne derivino
in pratica va verificato prima di distribuire il pacchetto fuori dalla VAB sez. C.M.

---

## Altri documenti

- [`docs/ROADMAP.md`](docs/ROADMAP.md): attività previste fino all'estate 2027.
- [`docs/TELECAMERA.md`](docs/TELECAMERA.md): scelta della telecamera, con i prezzi.
- [`docs/SVILUPPO.md`](docs/SVILUPPO.md): preparare un PC per lavorare da
  sorgente, senza toccare la VESTA installata.
- [`CLAUDE.md`](CLAUDE.md): comandi, problemi noti e regole per chi sviluppa.
