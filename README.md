# Project VESTA (Alpha)

Rilevamento precoce di incendi boschivi da telecamere fisse -- da una fino a
sei sulla stessa postazione. Un fotogramma al minuto per telecamera, verifica
temporale su piu' minuti, allerta su Telegram con la foto, la direzione e il
nome della telecamera che l'ha vista.

Applicazione desktop, una versione sola: niente GPU, niente cloud, niente
account da creare. Si installa dal codice sorgente con `vesta.py installa`, che
scarica le dipendenze e i 38,5 MB dei pesi della rete; oppure si compila una
volta con `vesta.py impacchetta` e sulle postazioni si copia la cartella che ne
esce (351 MB, dentro c'e' anche Python), che si apre e basta.

---

## Il numero

VESTA non ha mai avuto un numero di comodo. Quello vero, misurato su **30
incendi reali** della raccolta FIgLib (HPWREN / UC San Diego — telecamere
fisse, un fotogramma al minuto, esattamente la nostra cadenza), con i pesi
Pyronear veri su CPU:

| | VESTA | SmokeyNet su FIgLib |
|---|---:|---:|
| incendi rilevati | 19 su 30 (63%) | — |
| ritardo medio | 12,8 min | 3,12 min |
| ritardo mediano | 9 min | — |
| falsi allarmi | 0 su 19,7 ore di negativo | — |

**Va detto senza addolcirlo: su questa baseline VESTA perde 11 incendi su
30.** Quando li rileva, i ritardi vanno da 2 a 36 minuti. Dove si fermano gli
altri undici e' scritto piu' sotto in *Limiti dichiarati*: sette sono fumo
pallido contro la foschia o immagini in bianco e nero, dove la verifica fisica
non vede nessuna variazione. In cambio, zero falsi allarmi
su quasi venti ore di cielo pulito ripreso dalle stesse telecamere prima
dell'ignizione: se VESTA parla, ha ragione di parlare.

Misurato il 14/09/2026 con i valori di fabbrica (`--predefinita`) su una
macchina da 16 GB, quindi con la verifica fisica a 2048 px. Su un PC con meno
memoria il numero cambia: fra 5 e 8 GB B lavora a 960 px e rileva 18 incendi,
sotto i 5 GB a 640 px e ne rileva 17. I parametri, lato compreso, sono accanto
alla tabella in `misure/baseline_30.parametri.json`.

Rispetto alla 2.0.9: un incendio in piu' (`bi-w` del 2025, a 36 minuti), undici
ritardi piu' corti, fino a 18 minuti in meno (`lp-s` del 2024, da 28 a 10), e
uno piu' lungo. Su `dwpgm-s` l'allerta arriva a 26 minuti invece di 24: al
ventiquattresimo minuto la verifica fisica dava 0,56 a 960 px e 0,49 a 2048,
appena sotto la soglia di 0,55, e conferma due minuti dopo con 0,72. Il banco lo
segna come peggioramento; e' stato tenuto, contro un incendio in piu' e i
ritardi accorciati sugli altri.

Si rimisura con:

```
python vesta.py benchmark --confronta misure/baseline_30.csv
```

`misure/baseline_30.csv` e' la tabella completa, sequenza per sequenza, ed
e' in git apposta: ogni modifica futura si confronta con questa, non con un
ricordo.

---

## In due minuti

**Doppio clic su `VESTA.bat`.** Si apre un menu:

```
  SORVEGLIANZA
    1.  Avvia VESTA
    2.  Dimostrazione

  PREPARAZIONE
    3.  Installa o aggiorna
    4.  Scarica i pesi del modello
    5.  Scarica gli incendi veri per la dimostrazione
    6.  Avvio automatico: che riparta da sola dopo un blackout

    7.  Diagnostica: cosa c'e' e cosa manca
```

Collauda, benchmark, prove e scatola nera sono comandi da terminale: servono a
chi tocca il codice, non a chi apre il menu in sede, e quindi non ci sono
dentro.

La prima volta si sceglie **3**, poi **1**. Si apre una finestra sua — non una
scheda del browser. Impostazioni → Telecamere: indirizzo RTSP, campo visivo e
azimut; poi il token del bot Telegram, salva. Se la postazione ha piu' di una
telecamera, *Aggiungi* e si ripete: ognuna ha la sua sorgente, la sua
calibrazione e le sue zone da ignorare, le soglie valgono per tutte.

Da terminale c'e' un comando solo, con i suoi sottocomandi:

```
python vesta.py                    avvia la sorveglianza
python vesta.py dimostra           rigioca un incendio vero nell'interfaccia (senza telecamera)
python vesta.py installa           installa o aggiorna le dipendenze
python vesta.py dati --scarica     scarica i pesi Pyronear
python vesta.py dati --figlib      scarica incendi veri per prove e dimostrazioni
python vesta.py collauda ...       misura ritardo e falsi allarmi su una sequenza
python vesta.py benchmark          rigioca tutte le sequenze, confronta con la baseline
python vesta.py avvio --installa   VESTA riparte da sola dopo un blackout
python vesta.py scatola --apri     registratore di bordo: cosa e' stato detto e fatto
python vesta.py prove              esegue le prove automatiche
python vesta.py diagnostica        cosa c'e' sulla macchina e cosa manca
python vesta.py impacchetta        compila VESTA in un programma Windows
```

---

## Il programma, senza installare Python

`python vesta.py impacchetta` produce `dist\VESTA\`: una cartella da **351 MB**
che si copia sulla postazione e si apre con un doppio clic su `VESTA.exe`.
Dentro ci sono Python, Qt, OpenCV, ONNX Runtime e **i pesi della rete**, cioe'
tutto quello che senza il pacchetto va installato a mano.

Non e' una versione ridotta: e' lo stesso codice. Cambiano tre cose.

- **I comandi sono tre**, `avvia`, `avvio` e `diagnostica`. Gli altri otto
  servono a chi sviluppa e dentro il pacchetto non funzionerebbero:
  `installa` chiamerebbe `python -m pip`, che congelato non esiste.
- **I dati restano fuori**, in `%USERPROFILE%\VESTA-dati` come sempre.
  Aggiornare VESTA vuol dire sostituire la cartella del programma: storico,
  impostazioni ed evidenze non si toccano.
- **I pesi dentro il pacchetto si usano per ultimi.** Se sulla macchina c'e'
  gia' una rete in `VESTA-dati\pesi`, o una riallenata nelle impostazioni,
  vince quella: chi si riallena il modello non deve ricompilare niente.

Il pacchetto non e' firmato. **Al primo avvio su una macchina nuova SmartScreen
avvisa** che l'editore e' sconosciuto: e' normale per un programma senza
certificato, e il certificato si compra.

`impacchetta` non si fida della build: quando ha finito lancia il pacchetto con
una cartella dati vuota -- la macchina di chi lo riceve -- e controlla che
risponda, che sappia dire da quale revisione viene e che i pesi li abbia dentro.
Se una di queste cose non torna, non dice che ha finito, e riporta le ultime
righe di quello che l'exe ha detto morendo. La stessa cosa la fa la CI a ogni
push, perche' l'exe e' compilato **senza console**: se muore, lanciarlo non
stampa niente e non apre niente.

**La revisione nel pacchetto non e' un'etichetta di cortesia.** Dentro non c'e'
nessuna `.git`, quindi la build la incide in `vesta/_inciso.py`: e' quella che
Storico e `diagnostica` mostrano, ed e' l'unico modo di sapere quale VESTA ha
prodotto un certo evento. Per questo dice `abceeb6-sporco` quando si compila da
un albero con modifiche non committate -- un pacchetto che dichiarasse un commit
pulito manderebbe chi indaga a leggere righe che non sono quelle che hanno
deciso. E per lo stesso motivo `VESTA.spec` si rifiuta di girare da solo:
`pyinstaller VESTA.spec` a mano salterebbe i controlli sui pesi e produrrebbe un
programma che sembra sorvegliare e non sorveglia.

---

## Niente GPU, e non e' una rinuncia

VESTA gira **solo su CPU**, con ONNX Runtime. Non e' una versione ridotta:
e' l'unica versione.

A un fotogramma al minuto hai **60 secondi di budget**. Misurato su un i5-12400F
con i pesi `rapid-raccoon`:

| | senza tiling | con tiling |
|---|---:|---:|
| CPU piena (12 thread) | 0,20 s | 0,61 s |
| 2 thread (simula un PC datato) | 0,35 s | **1,05 s** |

Meno del 2% del minuto. Un PC del 2014 ha core piu' lenti — diciamo quattro
volte — e siamo comunque a ~4 secondi su 60.

Quei numeri sono su 1280x720. Il costo del tiling cresce col numero di tasselli:
sui fotogrammi FIgLib da 3072x2048 sono **2,6 s contro 0,20 s**, tredici volte.

**E il tiling non e' gratis nemmeno in precisione.** Misurato su 18 sequenze
FIgLib (`strumenti/`, soglia 0,05, K=3):

| | rileva | ritardo medio | falsi su cielo pulito |
|---|---:|---:|---:|
| con tiling | 17/18 | 3,7 min | 27 fotogrammi |
| a inquadratura intera | 16/18 | 4,1 min | **10 fotogrammi** |

Un incendio in piu' e mezzo minuto prima, pagati con quasi il triplo dei falsi
positivi su cielo pulito e tredici volte il calcolo. Non e' la vittoria netta
che questo README ha dichiarato per un anno senza misurarla: e' un compromesso,
e su una postazione che deve restare credibile i falsi positivi pesano di piu'.
Chi lo tiene acceso sappia che sta comprando quel mezzo minuto a quel prezzo.

La tabella riga per riga e' in `misure/tiling_18.csv`. **Attenzione a una cosa
che quella misura non dice:** e' stata fatta a soglia 0,05, che era il valore
di quella postazione in quel momento e non quello di fabbrica. I conteggi di
falsi positivi qui sopra sono percio' piu' alti di quelli che vedi a 0,30; il
rapporto fra le due colonne regge, i valori assoluti no.

C'era anche un profilo con PyTorch + CUDA + Ultralytics. Costava 2,5 GB di
dipendenze invece di 70 MB, due percorsi di codice da provare invece di uno, e
la licenza **AGPL-3.0** di Ultralytics addosso al progetto — per guadagnare
tempo su un budget gia' vuoto al 98%. E' stato tolto.

**La GPU serve per addestrare, non per sorvegliare**, e si addestra su Colab
una volta ogni tanto. E' la ragione per cui in sede non serve comprare niente.

---

## Come decide

```
   dorme
     │
     ▼  allo scoccare del minuto
   cattura un fotogramma ─────────── watchdog se la telecamera tace
     │
     ▼
   Modello A — rete neurale (YOLO11s Pyronear), soglia BASSA di proposito
     │
     ▼
   FILTRO DI PERSISTENZA — K rilevazioni su N minuti NELLA STESSA ZONA
     │                     (predefinito: 3 su 10)
     ▼
   Modello B — verifica temporale: cresce? sale? resta ancorata a terra?
     │          bordi morbidi? la variazione e' locale o e' tutto il frame?
     ▼
   storico (SEMPRE, anche gli scarti) → pausa admin → Telegram → cooldown
```

**Perche' niente burst a 2 secondi.** In sei secondi un pennacchio e' identico a
se stesso. Cio' che lo distingue da nebbia, nuvole basse, foschia e polvere e'
la dinamica su 2-10 minuti. Al posto del burst c'e' un buffer degli ultimi 12
fotogrammi al minuto.

**Perche' il filtro di persistenza e' il pezzo piu' importante.** Una telecamera
produce 1440 fotogrammi al giorno. Con l'1% di falsi positivi per fotogramma
sono 14 allarmi falsi al giorno, e la squadra smette di guardare il telefono in
una settimana. Con K=3 su N=10 e ancoraggio spaziale servono tre errori
indipendenti nella stessa cella entro dieci minuti: la probabilita' crolla di
ordini di grandezza.

**Alzare K non e' gratis, e per un po' questo README ha scritto che lo era.**
La frase diceva che costa «(K−1) minuti di ritardo, che su un incendio boschivo
non cambiano niente». Misurato il 12/09/2026 su quattro sequenze FIgLib, stesso
codice, solo K diverso (`misure/persistenza_k_4.csv`):

| | rilevati | ritardo |
|---|---:|---:|
| K=3 | 4 su 4 | 2, 3, 4, 38 min |
| K=6 | **2 su 4** | 5, 5 min |

Non costa (K−1) minuti: **perde incendi interi.** Un pennacchio che deriva fra
le celle mette insieme tre colpi su dieci minuti e non sei, e a K=6 l'allerta
non parte mai. Per questo il valore di serie e' 3, ed e' l'unico misurato.

**E dove il filtro di persistenza non protegge affatto.** Quel calcolo vale per
errori *indipendenti*. Un sasso, un cespuglio, un tetto che la rete sbaglia a
classificare non sono indipendenti: sono lo stesso errore, nello stesso punto,
tutte le volte. La persistenza non li scarta — li conferma. Contro quelli
servono due regole diverse, e ci sono: un gruppo di riquadri che dopo K minuti
si sovrappongono ancora al 92% viene scartato come oggetto fermo (il fumo cambia
forma a ogni fotogramma, sempre), e la verifica fisica quando dice "nella zona
non si muove niente" ha diritto di veto che nessuna scadenza scavalca.

**Perche' il Modello B non e' una seconda rete.** Due reti addestrate sugli
stessi dati sbagliano insieme: la "doppia conferma" vale molto meno di quanto
sembri. Il Modello B guarda una grandezza diversa — l'evoluzione geometrica
della regione — quindi i suoi errori sono davvero scorrelati.

**Perche' il Modello B non puo' vietare per sempre.** Se la persistenza ha gia'
confermato per cinque minuti di fila e B continua a non essere d'accordo,
l'allerta parte lo stesso, dichiarando che la verifica fisica non ha confermato:
su un pennacchio lontano e lento la geometria puo' restare sotto soglia per
mezz'ora, e un veto senza scadenza vuol dire un incendio perso in silenzio. La
scadenza si regola in Impostazioni, e a zero B torna a poter vietare per sempre.

**Il veto di "nella zona non si muove niente" non distingue un cespuglio da un
fumo che B non riesce a vedere.** B risponde cosi' quando la sua maschera di
variazione resta vuota, e resta vuota anche su un pennacchio pallido contro la
foschia o su un'immagine in bianco e nero. Nella baseline della 2.0.9 la
scadenza non ha fatto partire nessuna allerta: tutti i dodici incendi mancati
si sono fermati su quel veto, nessuno su un punteggio basso.

---

## Quando decide una persona

La catena qui sopra e' tarata per **non** gridare al lupo: K rilevazioni su N
minuti, poi il Modello B, e solo allora Telegram. Costa qualche minuto, ed e'
un prezzo giusto quando a guardare non c'e' nessuno.

Ma se davanti allo schermo c'e' qualcuno che il fumo lo **vede**, aspettare che
la macchina si convinca e' assurdo. Il pulsante **Segnala a mano** manda
l'allerta subito:

1. si conferma in una finestrella -- parte un'allerta vera, non una prova;
2. si marca la zona trascinando un rettangolo sull'immagine, oppure con le
   frecce da tastiera (Maiusc per allargarlo, Ctrl per muoverlo piu' piano);
3. si preme Invia. Prima di allora si puo' rifare il rettangolo o annullare
   tutto: senza quel passaggio un rilascio di mouse sbagliato manderebbe
   un'allerta a cui non si puo' piu' rimediare.

**Salta tutto:** Modello A, filtro di persistenza, Modello B. Salta anche la
**pausa admin** e il **cooldown**, ed e' voluto: quei due esistono perche' il
sistema automatico non si ripeta da solo, e qui a premere e' una persona. Se le
notifiche sono sospese la finestrella lo dice prima di far partire l'invio. Il
cooldown viene impostato *dopo*, cosi' la macchina non ricomincia sopra una
segnalazione appena fatta.

**Nessuno la puo' scambiare per una rilevazione della rete.** Il riquadro nella
foto e' giallo invece che azzurro e porta scritto `A MANO`; il messaggio
Telegram si apre con *ALLERTA FUMO -- SEGNALATA A MANO*, dichiara
`Origine: operatore`, e non riporta nessuna confidenza -- non c'e' nessuna rete
che l'abbia prodotta. Nello storico l'evento e' `allerta_manuale`, con la sua
evidenza su disco come tutti gli altri.

---

## I pesi

Vengono da [Pyronear](https://pyronear.org), associazione francese che gestisce
una rete di telecamere antincendio con i vigili del fuoco (SDIS). Apache-2.0.

Sono addestrati su fumo ripreso da **torri di avvistamento**: telecamera fissa,
pennacchio lontano, incendio nascente. E' esattamente questo caso d'uso.

```
python vesta.py dati --elenco      quali rilasci ci sono
python vesta.py dati --scarica     scarica i pesi ONNX
python vesta.py dati --figlib      scarica incendi veri per prove e dimostrazioni
```

Le sequenze FIgLib scaricate servono a tre cose: `dimostra` (rigioco dal vivo,
tempo accelerato, per una dimostrazione in sala), `collauda` (una sequenza,
un verdetto) e `benchmark` (tutte insieme, il numero qui sopra).

> **Non usare FLAME.** E' ripreso da drone, su incendi gia' sviluppati, da
> vicino. Dominio sbagliato: il modello valida bene e sul campo non vede
> niente. E' l'errore piu' costoso di questo tipo di progetto.

---

## Addestrare (fuori da VESTA)

Il fine-tuning si fa **su Colab**, non su questa macchina: e' un lavoro che si
fa una volta ogni tanto, richiede una GPU e 3,3 GB di dataset, e non ha senso
tenerne le dipendenze installate in sede tutto l'anno. Si allena su
`pyronear/pyro-sdis`, si esporta in ONNX, si copia il file e si punta
`pesi_personali` dalle Impostazioni.

Il salto vero lo fanno **i tuoi** fotogrammi: 200-500 immagini del tuo
panorama, annotate in formato YOLO, meta' con fumo e meta' senza ma difficili
(nebbia, controluce, polvere). Spostano l'accuratezza sul tuo sito piu' di
altre diecimila immagini generiche — ed e' la prima cosa da provare contro i
12 incendi persi nella tabella qui sopra.

---

## Misurare (la parte che quasi nessuno fa)

L'accuratezza per fotogramma non dice niente. Le domande vere sono due:
quanto ci mette e quanto rompe. Due strumenti, due scale diverse.

**Una sequenza, un verdetto a parole:**

```
python vesta.py collauda --incendio ./sequenza --ignizione auto
python vesta.py collauda --negativo ./settimana_tranquilla
python vesta.py collauda --incendio A --negativo B --griglia
```

**Tutte le sequenze insieme, il numero che conta davvero:**

```
python vesta.py benchmark                                    tutte le sequenze in figlib/
python vesta.py benchmark --predefinita                      ignora config.json, misura i valori di fabbrica
python vesta.py benchmark --imposta persistenza_k=3          forza un parametro solo per questa misura
python vesta.py benchmark --csv misure/nuova.csv             salva una nuova baseline
python vesta.py benchmark --confronta misure/baseline_30.csv dice se sei peggiorato
```

La regola del progetto: **ogni modifica → prove + benchmark; se il confronto
segna un peggioramento, si annulla la modifica.** Tre sequenze non bastano —
la media nasce da numeri troppo sparsi — e trenta sono il minimo per fidarsi.

**Il benchmark misura la tua `config.json`, non VESTA.** Una soglia diversa o
una K diversa spostano i numeri quanto una modifica al codice. Per questo ogni
CSV si porta accanto un `.parametri.json` con i valori che l'hanno prodotto, e
`--confronta` avverte prima del confronto se la baseline e' stata misurata con
altri parametri. `--predefinita` e' il modo per produrre una misura che
qualcun altro possa rifare. Una tabella senza il suo file dei parametri non e'
una misura: e' un aneddoto.

Il set negativo migliore lo produci tu: lascia girare VESTA una settimana con
l'invio spento e la cartella `evidenze` diventa il tuo banco di prova, con la
tua nebbia e i tuoi camini.

---

## L'azimut

Ogni allerta riporta la direzione bussola della colonna. Per una squadra
"fumo a 212°, SSO" vale dieci volte piu' di una foto.

Non e' una posizione, ed e' importante non farlo sembrare: un angolo da un
punto e' una **semiretta**, il fuoco ci sta sopra a distanza ignota. Il
messaggio porta il **settore** fra i due bordi del riquadro («fra 208° e 216°»,
che e' quello che VESTA sa davvero) e, se le coordinate della telecamera sono
nelle Impostazioni, il link alla mappa del punto di vista. Niente altro: un
punto a una distanza scelta a caso, su una mappa, si legge come l'incendio.

Per una posizione vera servirebbe o una seconda postazione lontana chilometri
(a pochi metri di distanza le due direzioni differiscono di un decimo di grado,
cioe' meno dell'errore di calibrazione) oppure un modello del terreno e una
calibrazione verticale che oggi VESTA non ha.

Si calibra una volta: punta due riferimenti noti sull'orizzonte, misurane la
direzione con una bussola, e ricava campo visivo e azimut del centro.
Impostazioni → Telecamere, telecamera per telecamera.

Con **due** telecamere in punti diversi, l'intersezione dei due azimut ti da'
la posizione dell'incendio — e la conferma piu' solida che esista, perche' due
telecamere non condividono ne' l'ottica ne' gli artefatti. VESTA le fa girare
insieme, una per thread, ma l'intersezione la fa ancora la persona che legge i
due messaggi: non c'e' triangolazione automatica.

---

## Struttura

```
VESTA.bat                   l'unico file da aprire: menu a numeri
vesta.py                    l'unico comando: instrada i sottocomandi
VESTA.spec                  come si impacchetta il programma (lo legge PyInstaller)
vesta/
  avvia.py       avvia la sorveglianza
  config.py      configurazione persistente, e quali pesi verranno caricati
  percorsi.py    dove stanno le cose: dall'albero del repo o da dentro l'exe
  rilevatori.py  ONNX su CPU, piu' un ripiego senza pesi
  sorgenti.py    RTSP, USB, cartella, video, sintetica
  temporale.py   buffer, filtro di persistenza, Modello B
  motore.py      il ciclo, storico SQLite, evidenze
  notifiche.py   Telegram
  nativa/        l'interfaccia PySide6: finestra, pagine, widget, risorse
strumenti/
  setup.py               verifica ambiente, scarica i pesi e le sequenze FIgLib
  collauda.py            ritardo di rilevazione e falsi allarmi, una sequenza
  benchmark_completo.py  tutte le sequenze, la baseline, il confronto
  avvio_automatico.py    fa ripartire VESTA da sola dopo un blackout
  scatola_nera.py        registratore di bordo: cosa e' stato detto e fatto
  impacchetta.py         compila il programma e poi lo lancia per controllarlo
prove/
  test_vesta.py             prove automatiche (python vesta.py prove)
misure/
  baseline_30.csv           la tabella del numero qui sopra, sequenza per sequenza
  baseline_30.parametri.json  con quali parametri e' stata misurata
  tiling_18.csv             il confronto tasselli / inquadratura intera
  persistenza_k_4.csv       K=3 contro K=6 a parita' di codice
docs/
  TELECAMERA.md             quale telecamera comprare
```

Dati, pesi, storico ed evidenze finiscono in `~/VESTA-dati` (cambiabile con la
variabile d'ambiente `VESTA_DATI`).

## Quanto resta sul disco

A un fotogramma al minuto sono 1440 righe di storico al giorno, e per ognuna che
supera il filtro di persistenza anche una foto. Senza potatura il disco del PC
in sede si riempie dopo mesi, in silenzio, e VESTA si ferma da sola senza che
nessuno colleghi le due cose.

Una volta al giorno -- e una all'avvio -- il motore chiama `Storico.pota()`, che
toglie righe e foto piu' vecchie di `giorni_diagnostica` (60 di fabbrica, campo
nelle Impostazioni). Toglie anche le foto orfane, quelle scritte sul disco e mai
arrivate a una riga perche' il processo e' morto in mezzo.

**Le allerte non si cancellano mai**, a nessuna eta'. Sono il verbale di cosa ha
visto VESTA e quando: e' l'unica cosa che si va a rileggere se qualcuno chiede
conto di un intervento, e sono poche. E' il resto -- i minuti in cui non c'era
niente -- che cresce.

Il log ruota da solo: 2 MB per file, 3 di scorta, **8 MB al massimo**.

## La scatola nera

`python vesta.py scatola --apri`. Genera
`scatola-nera/scatola-nera.html`: tutto quello che e' stato detto e tutto quello
che e' stato fatto per costruire VESTA, in ordine di tempo, in una pagina sola
che si apre **senza internet**.

Di serie registra **la conversazione in corso**, che e' la domanda che si fa
davvero: questa chat, cosa ti ho detto, cosa hai fatto, com'e' andata. Con
`--tutte` si prendono tutte le conversazioni del progetto, con `--sessione ID`
una precisa.

In cima c'e' **Come e' andata**: un riquadro per ogni cosa chiesta da una
persona, con quante azioni ne sono seguite, quanti comandi sono falliti, quali
file sono stati toccati, che numero hanno dato le prove e che commit ne e'
uscito. Quei conti sono presi dai comandi registrati e dai loro esiti, non dal
resoconto scritto a fine lavoro: e' la parte che non si puo' addolcire. Il tempo
indicato e' quello trascorso, pause comprese, non quello lavorato. Sotto, la
cronologia per intero, con ricerca e tre interruttori (azioni, ragionamenti,
voci di servizio).

Serve a rispondere alla domanda che arriva sempre dopo, mai durante: *perche'
quella soglia e non un'altra?* La risposta e' una riga con la data, non un
ricordo.

Le credenziali non ci finiscono dentro: URL RTSP con password, token Telegram e
campi che si chiamano `token`, `password` o `chiave_accesso` vengono mascherati
prima della scrittura. La cartella `scatola-nera/` e' in `.gitignore` per la
stessa ragione per cui c'e' `config.json`.

---

## Chi puo' comandare

Chi ha davanti la macchina. Nessun altro, e non per distrazione.

Fino alla 2.0.4 l'interfaccia era una pagina web servita da VESTA stessa, e
si poteva farla uscire da `127.0.0.1` per il monitor in sede o per il telefono
del caposquadra. Quella comodita' costava una porta aperta, una chiave da
inventare, una distinzione fra chi puo' leggere e chi puo' comandare, e il
codice che la teneva in piedi. Dalla 2.0.5 e' una finestra vera: la porta non
c'e' piu' e con lei tutto il resto.

Chi vuole cambiare qualcosa siede davanti allo schermo -- e chi siede davanti
allo schermo apre comunque `config.json` con un editor, quindi non ha senso
chiedergli una password. **E' una semplificazione voluta, non una dimenticanza:
si e' tolta una superficie che serviva a poche persone e poteva sbagliare per
tutte.**

Il guasto da cui ci si difende non e' il furto di dati, e' **il silenzio**: il
danno vero e' qualcuno che toglie `invio_reale` e lascia VESTA verde,
apparentemente sana, con le allerte che non partono piu'. Adesso per farlo
bisogna essere in sede. Se un giorno il monitor remoto tornera' a servire, il
conto da rifare e' questo, non la porta.

## Una sola tabella di limiti

`config.LIMITI` (`vesta/config.py`) e' l'unico posto dove sta scritto entro
quali valori una configurazione ha senso. Da li' discendono tre cose:

- `Config.errori()`, che `aggiorna()` consulta **prima** di toccare qualsiasi
  campo: o si applica tutto, o non si applica niente e si solleva `ValueError`
  con una frase leggibile, che le Impostazioni mostrano com'e';
- `Config.ripara()`, chiamata da `carica()`: un `config.json` scritto a mano con
  `persistenza_k=1` spegneva il filtro temporale in silenzio, adesso viene
  riportato dentro i limiti e la correzione viene stampata;
- i `min`/`max` dei campi numerici dell'interfaccia, che arrivano dal motore
  (`_applica_limiti()` in `vesta/nativa/pagine/impostazioni.py`). Erano scritti
  a mano nella pagina e avevano gia' preso strade diverse: una prova legge il
  sorgente e non lascia che ricapiti.

`Config.avvertenze()` e' l'altra meta': quello che e' legale ma probabilmente
non e' voluto (invio spento, soglia fuori banda, K basso, cooldown a zero). Non
blocca niente, si legge nelle Impostazioni e nella schermata d'avvio.

C'e' un caso che nessuna delle due copre da sola: **una `config.json` gia'
scritta non riceve mai un valore predefinito nuovo.** `_da_file` tiene quello
che c'e', ed e' giusto -- nessuno vuole che un aggiornamento gli cambi le
soglie sotto i piedi -- ma vuol dire che cambiare un default non cambia niente
sulla postazione di chi VESTA ce l'ha gia' accesa. Per questo in Impostazioni
c'e' **Riporta ai valori provati**: rimette i sei parametri dell'analisi come
escono di fabbrica, dice riga per riga cosa cambia, e lascia a te il Salva.

---

## Limiti dichiarati

- **Il tasso di mancata rilevazione non e' zero.** Sulla baseline (30 incendi
  FIgLib, `misure/baseline_30.csv`) 11 su 30 non fanno scattare nessuna
  allerta in tutta la sequenza. Prima di una dimostrazione in sala conviene
  scegliere una sequenza dalla colonna "rilevati".

  **Perche' li perde.** Il 13/09/2026 i dodici incendi mancati dalla 2.0.9
  sono stati rigiocati fotogramma per fotogramma, registrando cosa rispondeva
  la verifica fisica e guardando le immagini:

  | causa | quanti |
  |---|---:|
  | fumo pallido contro la foschia: B non vede la variazione | 6 |
  | telecamera in bianco e nero: B non puo' vedere niente | 2 |
  | la rete non vede il fumo, o resta sotto la soglia di 0,3 | 3 |
  | notte, si vede solo il bagliore | 1 |

  In nessuno dei dodici B ha dato un punteggio basso. Dopo l'ignizione ha
  sempre risposto `statico`, perche' la sua maschera pretende che lo stesso
  pixel perda saturazione **e** cambi luce, e il fumo lontano fa una cosa o
  l'altra. Abbassare `soglia_verifica_b` non ne recupera nessuno. Questo README
  aveva scritto che "dieci arrivano alla verifica fisica e B le scarta tutte":
  contava anche gli scarti prima dell'ignizione, ed era sbagliato.

  Da li' vengono le correzioni della 2.0.10: B lavora a 2048 px sulle
  macchine con almeno 8 GB e con un'apertura morfologica di 3 px invece di 5.
  Recupera uno dei sei incendi col fumo pallido (`bi-w`, a 36 minuti), e gli
  undici mancati di oggi sono 5, 2, 3 e 1. Sotto i 5 GB B lavora a 640 px e
  rileva 17 incendi su 30. Le altre varianti
  provate recuperano piu' incendi ma portano falsi allarmi, e le 19,7 ore di
  negativo di FIgLib sono troppo poche per sceglierne una: si decide con i
  dati della telecamera.
- **In bianco e nero VESTA non allerta da sola.** Infrarosso notturno,
  telecamere monocromatiche: la verifica fisica riconosce il fumo da un calo di
  saturazione, e senza colore non ce n'e'. La fascia lo dice, **SENZA COLORE**
  in rosso, invece di restare su CALMO. La segnalazione a mano funziona.
- **Di notte il sistema e' cieco.** Niente luce, niente fumo visibile. Diversi
  inneschi dolosi sono notturni: va detto alla squadra, non nascosto.
- **Non sostituisce la vigilanza umana.** Ogni allerta va verificata prima di
  muovere una squadra. Il messaggio Telegram lo dice esplicitamente.
- **I falsi positivi che incontrerai davvero**, in ordine: nebbia mattutina e
  nubi basse, foschia in controluce all'alba, polvere da strade bianche e mezzi
  agricoli, abbruciamenti autorizzati (che *sono* fumo: serve una whitelist),
  camini d'inverno, ragnatele sull'obiettivo, auto-esposizione della telecamera.
  Contro le zone fisse c'e' la maschera statica; contro il resto, il filtro
  temporale.

---

## Licenze

Codice VESTA: usalo come vuoi.
Pesi e dataset Pyronear: Apache-2.0.
OpenCV: BSD. ONNX Runtime: MIT. **PySide6/Qt: LGPL-3.0.**

La LGPL c'e' dalla 2.0.5, da quando l'interfaccia e' una finestra Qt e non
piu' una pagina web. E' copyleft debole, e la differenza conta: chiede che chi
riceve VESTA possa sostituire Qt con una sua versione, non che il codice di
VESTA diventi LGPL. Il pacchetto lo permette per costruzione, perche' le
librerie di Qt restano file separati accanto all'eseguibile invece di essere
cucite dentro.

**Ultralytics, invece, e' AGPL-3.0** -- copyleft forte, che si estende a chi
offre il programma in rete -- ed e' uno dei motivi per cui e' uscito insieme al
profilo GPU. Se un giorno VESTA passa a un'altra sezione VAB, l'unico obbligo
che si porta dietro e' quello di Qt, ed e' gia' soddisfatto.

---

## Altri documenti

[`docs/ROADMAP.md`](docs/ROADMAP.md) — cosa manca da qui all'estate 2027, stagione per stagione.
[`docs/TELECAMERA.md`](docs/TELECAMERA.md) — quale telecamera comprare, con i prezzi.
[`CLAUDE.md`](CLAUDE.md) — comandi, trappole e regole per chi ci lavora dentro.
