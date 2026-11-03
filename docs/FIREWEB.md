# Integrazione con FireWeb: telecamera CSN 3 - Montalbano

> **In pausa (03/11/2026)** finché VESTA non si installa e configura senza aiuto
> ([ROADMAP](ROADMAP.md)). Alcuni numeri qui sotto sono di quando l'analisi a
> tasselli era attiva: quelli attuali sono in [MISURE.md](MISURE.md).

Documento del 16/09/2026. I valori qui sotto li ho misurati interrogando il
sito, non letti da una documentazione: FireWeb non ne pubblica una.

Obiettivo: portare in VESTA i fotogrammi della telecamera **CSN 3 - Montalbano
(PO)**, gestita dai Volontari del CSN e pubblicata su
`https://fireweb.cvt-aib.org/`. Serve a due cose che la roadmap colloca
nell'inverno 2026-27 e che oggi aspettano l'acquisto di una telecamera:
raccogliere immagini negative del versante reale e far girare la catena su un
panorama vero invece che su FIgLib.

---

## 1. Cosa espone il sito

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
tempo di aggiornamento di `15` secondi, che il visore usa per il conto alla
rovescia.

L'EXIF del JPEG dice **AXIS Q8685-E**, firmware 8.40.4.6, e riporta l'ora
locale della ripresa. Il fotogramma porta tre sovrimpressioni: la banda bianca
in alto a sinistra con `Pan:` e `Tilt:`, il logo CSN al centro (colonne 817-1103,
fino alla riga 135) e la scritta rossa in alto a destra con data e ora.

Il login serve al comando della telecamera, non alla lettura: `lib/PutCamPan.php`
la sposta su un angolo. Non l'ho chiamata e la mission non ne ha bisogno.

## 2. Il vincolo che decide tutto: la telecamera gira su sette posizioni

Campionando il pan ogni 5 secondi per due minuti, i valori non scorrono: si
ripetono identici. La telecamera esegue un giro di preset.

| preset | pan | azimut stimato (pan − 134°) |
|---|---:|---:|
| 1 | −170,8° | 55° |
| 2 | −109,6° | 116° |
| 3 | −50,8° | 175° |
| 4 | −0,1° | 226° |
| 5 | +50,0° | 276° |
| 6 | +87,1° | 313° |
| 7 | +141,5° | 8° |

Ogni posizione resta pubblicata per circa 15 secondi, il giro completo dura
**105 secondi**. La ripetibilità del posizionamento è migliore di 0,05°: fra un
giro e il successivo lo stesso preset torna a `-109,60` e `-109,56`,
`141,48` e `141,51`.

In pixel questo significa che **i fotogrammi dello stesso preset sono
allineati**. Su 28 fotogrammi raccolti in nove minuti, misurati con correlazione
di fase fra tutte le coppie dello stesso preset, lo scarto massimo è di **3,3
pixel**, e nella maggior parte delle coppie sta sotto il pixel.

La misura è notturna, quindi prudente: su una scena scura la correlazione di
fase è rumorosa e più di metà delle coppie va scartata perché la risposta resta
sotto 0,30. Va ripetuta di giorno, quando il paesaggio ha contorni.

Per VESTA ogni preset è quindi una telecamera fissa che consegna un fotogramma
ogni 105 secondi.

**Il giro non è garantito.** In nove minuti un fotogramma è arrivato con pan
79,75, fuori dai sette preset: qualcuno con un account può spostare la
telecamera con `PutCamPan.php`, e il giro riprende dopo. La sorgente deve
trattare come normale un preset che non compare per qualche minuto, e non
contare quel silenzio come guasto della telecamera.

**E può restare ferma.** Il 22/09/2026 dalle 19:40 era parcheggiata a −153,21°,
fuori dai sette preset, e pubblicava un'immagine nuova ogni 15 secondi; il 16/09
alle 21 faceva il giro. Chi l'ha fermata, e per quanto, non si sa. Da ferma è una
telecamera fissa, cioè il caso per cui VESTA è progettata: un fotogramma al
minuto e nessuna attesa del preset.

**O girare senza fermarsi.** Il 26/09/2026 alle 18:15 ruotava di continuo, circa
11° ogni 6 secondi, un giro completo in tre-quattro minuti. Nessun pan resta
uguale fra due interrogazioni, quindi `SorgenteFireWeb` non consegna fotogrammi e
la barra passa a GUASTO: è l'indicazione giusta, perché nessun settore è
sorvegliato. Il pan scritto nella sovrimpressione dell'immagine restava indietro
di 5-20° rispetto a quello di `GetCamPan.php`, perché l'immagine è di qualche
secondo prima. Da ferma non conta; se il giro dei preset riprende, va controllato
sulla sovrimpressione che l'immagine scaricata appartenga davvero al preset,
perché il controllo del pan prima e dopo lo scaricamento non vede questo scarto.

In dieci giorni tre comportamenti: il giro dei sette preset (16/09), ferma a
−153,21° (22-23/09), la rotazione continua (26/09). VESTA lavora nei primi due e
si ferma nel terzo. Chi decide come si muove la telecamera non è VAB sez. C.M.

L'azimut della terza colonna è una stima: deriva dalla correzione `-134.00` che
FireWeb applica agli angoli, e va verificata su un fotogramma diurno con due
riferimenti noti sull'orizzonte, come per qualsiasi telecamera di VESTA. I
riferimenti di calibrazione nel record di FireWeb sono valori segnaposto
(`0/106.00` ripetuti quattro volte), quindi il sito non ha una calibrazione da
riusare.

## 3. Cosa funziona già senza scrivere codice

`costruisci_sorgente` instrada `https://` su `SorgenteTelecamera`, e OpenCV
decodifica il JPEG. Provato il 16/09/2026:

```
tipo: SorgenteTelecamera
lettura 1: (1080, 1920, 3) media=27.9 in 1.5s
lettura 2: (1080, 1920, 3) media=25.2 in 1.2s
```

Basta scrivere quell'URL nel campo sorgente della telecamera in Impostazioni e
VESTA acquisisce, registra nello storico e mostra l'anteprima. Con
`invio_attivo` disattivato non parte nessuna allerta, ed è la condizione che la
roadmap chiede per l'inverno.

## 4. Cosa non funziona, e perché

**Un fotogramma al minuto prende un preset diverso ogni volta.** Il giro dura
105 secondi e le posizioni sono sette, cioè una ogni 15 secondi. Chi interroga
ogni 60 secondi salta quattro posizioni per volta, e 4 e 7 non hanno divisori
comuni: la sequenza percorre tutti e sette i preset e torna al primo dopo sette
minuti. Ogni preset riceve così **un fotogramma ogni sette minuti**, e il filtro
di persistenza, che ne vuole tre entro dieci minuti nella stessa cella, non può
mai confermare.

**La verifica temporale confronta scene diverse.** Il buffer dei dodici
fotogrammi mescolerebbe sette panorami: la maschera di variazione riempirebbe
l'inquadratura a ogni ciclo.

**Le sovrimpressioni cambiano a ogni fotogramma.** I numeri del pan, del tilt e
dell'orologio stanno nelle prime 135 righe. Il rilevatore li vede, e la
verifica temporale li conta come variazione. La riga 135 è misurata, non stimata:
sui 37 fotogrammi raccolti, i pixel identici in tutti (cioè le sovrimpressioni,
mentre il panorama cambia) finiscono alla riga 134 e sotto non ce ne sono più.
Il primo ritaglio si fermava a 120 e lasciava la punta del logo, un oggetto
fisso e contrastato che con la verifica temporale disattivata nessun filtro
scarta: `_immobile()` valuta da tre riquadri in su, e il logo ne genera uno.

**L'orizzonte sta più in alto della banda analizzata.** Con tilt −17,4° la
telecamera guarda in basso. Nel fotogramma notturno le luci dei paesi finiscono
alla riga 321 su 1080, il 30% dell'altezza, e sotto c'è solo terreno scuro;
`BANDA_ORIZZONTE` analizza a tasselli dal 25% all'85%, quindi i tasselli
prendono quasi solo primo piano. Va scelto un ritaglio su un fotogramma diurno,
con il criterio che il confine fra cielo e terreno cada dentro quella banda.

**Di notte non serve a niente**, come per qualsiasi telecamera di VESTA. Il
fotogramma delle 21:09 mostra solo le luci dei paesi.

## 5. Piano di implementazione

### Fase 1: acquisizione e archivio (nessuna modifica al codice)

Configurare una telecamera con sorgente
`https://fireweb.cvt-aib.org/webcam/C29_1920x1080.jpg`, `invio_attivo`
disattivato, `giorni_conservazione` alzato a 180. VESTA registra un evento al
minuto e conserva le immagini secondo le sue regole.

Serve a rispondere a domande che oggi non hanno dati: quante ore al giorno la
telecamera resta a colori, quanta nebbia e quanta foschia produce quel versante,
quali preset inquadrano bosco e quali inquadrano case e strade.

**Fatto quando** ci sono sette giorni di immagini e l'elenco dei preset utili.

### Fase 2: `SorgenteFireWeb`, un preset per telecamera (fatta)

`vesta/sorgenti.py` contiene `SorgenteFireWeb`, con specifica
`fireweb://29@-109.6`: identificativo della telecamera su FireWeb e pan del
preset.

- `leggi()` interroga `GetCamPan.php` e scarica il JPEG quando il pan dista meno
  di 0,5° dal preset. Attesa massima due giri, 210 secondi, poi
  `FrameNonDisponibile` con il motivo;
- **non interroga di continuo.** La prima interrogazione del pan parte subito,
  così una telecamera ferma sul preset consegna il fotogramma senza attese. Se il
  preset non c'è, la sorgente sa che tornerà 105 secondi dopo l'ultima volta che
  l'ha visto, e fino a 20 secondi prima di quel momento non chiede niente al sito.
  Simulato su 200 cicli: con il giro e 120 secondi di intervallo, da 11
  interrogazioni del pan per fotogramma in media a 6,0; con la telecamera ferma e
  60 secondi, 2,0 (prima e dopo lo scaricamento) e nessuna attesa. Nessun
  fotogramma perso in entrambi i casi. Se un operatore
  sposta la telecamera il giro slitta, la previsione sbaglia una volta, la
  lettura va in errore e la successiva interroga di continuo finché non ritrova
  il preset: costa un fotogramma;
- consegna un fotogramma solo se il suo `Last-Modified` è diverso dall'ultimo
  consegnato: lo stesso scatto resta pubblicato quindici secondi, e due
  fotogrammi identici per la pipeline sono un oggetto fermo;
- **ricontrolla il pan dopo lo scaricamento.** Il giro avanza ogni quindici
  secondi e fra la decisione di scaricare e la risposta può cambiare
  pubblicazione: senza questo controllo VESTA riceverebbe ogni tanto il preset
  successivo, cioè un altro panorama;
- ritaglia le prime 140 righe con le sovrimpressioni, e restituisce 1920x940;
- scarta un JPEG senza il marcatore di fine e riprova al passo successivo. Il
  26/09 il sito ne ha servito uno con l'ultimo terzo ancora da scrivere: OpenCV lo
  decodifica lo stesso, con la parte inferiore fatta di strisce casuali, e la
  pipeline l'avrebbe analizzato;
- riprova uno scaricamento interrotto, fino a tre volte per lettura. Il 27/09 il
  sito ha chiuso la connessione a poche centinaia di byte dalla fine in 6 cicli
  su 124 (`IncompleteRead`), e ognuno era un minuto perso; oltre il terzo
  tentativo la lettura fallisce come prima, perché un sito irraggiungibile deve
  arrivare alla barra di stato;
- usa `requests` con timeout separati per connessione e lettura, e un
  `User-Agent` che nomina VESTA e la sezione VAB sez. C.M.;
- ogni messaggio di errore passa da `maschera_credenziali_nel_testo()`;
- `costruisci_sorgente` riconosce `fireweb://` prima del ramo `https://`, e una
  specifica malformata solleva `SorgenteSconosciuta`, mai `SystemExit`.

Provata dal vivo contro Montalbano il 16/09/2026, tre letture consecutive:
20, 128 e 3 secondi di attesa, tre fotogrammi diversi, tutti al preset
richiesto (pan −109,62, −109,57, −109,62).

`intervallo_secondi` resta a 60. Con la telecamera ferma i fotogrammi arrivano al
minuto; quando gira, ogni lettura attende il preset e i fotogrammi arrivano ogni
105 secondi, con qualsiasi intervallo inferiore a quella durata.

**Su Montalbano la verifica temporale è disattivata**, per scelta del 22/09/2026,
anche con la telecamera ferma: presuppone una telecamera rigida a un fotogramma
al minuto, e quando la telecamera gira FireWeb consegna un preset ogni ~105
secondi con fino a 3,3 pixel di scarto. Il giro può riprendere in qualsiasi
momento, e un'impostazione che cambia con la telecamera sarebbe un difetto in
più da cercare. Le
difese che restano sono la persistenza e lo scarto degli oggetti fermi, e il
secondo è fragile proprio qui: `_immobile()` chiede un IoU di almeno 0,92, e su un
riquadro di 40 pixel basta un pixel di spostamento in diagonale per scendere a
0,906. Va misurato sui fotogrammi veri prima di fidarsi.

Dal 01/11/2026 `modo_verifica` e `intervallo_secondi` **si scelgono per
telecamera** (Impostazioni, Telecamere): su Montalbano la verifica disattivata,
sulla telecamera della sezione quella richiesta. Una telecamera senza valori
propri usa quelli generali, quindi un `config.json` scritto prima non cambia
comportamento e non serve una migrazione.

Sei prove senza rete coprono l'instradamento, il ritaglio con il giro degli
angoli attorno a ±180°, la previsione del giro, l'immagine scritta a metà, lo
scaricamento interrotto e il mascheramento delle credenziali negli errori di rete.

### La prova dal vivo, passo per passo

Va eseguita da chi ha la postazione, perché richiede un'ora di luce e una VESTA
che resta accesa.

1. Impostazioni, telecamera 1: sorgente `fireweb://29@-153.21` se la telecamera
   è ancora parcheggiata come il 22/09, altrimenti il pan del preset scelto
   (`fireweb://29@-109.6`), nome `CSN 3 Montalbano`. Campo visivo e azimut restano come sono: i 116° stimati
   vanno verificati su un fotogramma diurno con due riferimenti noti
   sull'orizzonte, come per qualsiasi telecamera di VESTA.
2. `intervallo_secondi` a 60, invio delle notifiche disattivato, *Verifica
   temporale* su `disattivata`, che su Montalbano è la scelta del 22/09.
3. I quattro controlli si leggono di giorno. La notte conta per i falsi allarmi:
   senza verifica temporale una luce ferma vista tre volte in dieci minuti è
   un'allerta, se `_immobile()` non la riconosce come ferma.
4. Dopo un'ora, la prova è superata se:
   - la barra di stato non è mai passata a GUASTO;
   - lo storico ha una sessantina di righe con la telecamera ferma, una trentina
     se gira, senza silenzi da dieci minuti. Un preset saltato perché un operatore ha spostato la telecamera
     è normale, un'ora di silenzio no;
   - l'anteprima cambia fra una riga e l'altra. Due fotogrammi identici di seguito
     vogliono dire che il controllo su `Last-Modified` non ha funzionato;
   - su un'immagine salvata dallo storico non resta traccia della banda `Pan/Tilt`,
     del logo CSN o dell'orologio.
5. Quello che questa prova **non** dice è quanti falsi allarmi genera il versante.
   Per quel numero servono l'archivio della Fase 1 e `collauda --negativo`, cioè
   giorni di immagini.

Fino al 22/09 questo documento chiedeva 120 secondi, e `Config.avvertenze()` lo
segnalava: il calcolo trattava l'attesa massima di una lettura, 210 secondi, come
l'attesa di ogni lettura. Simulato su 200 cicli a 60 secondi con il giro
regolare, l'anteprima invecchia al massimo di 108 secondi, sotto la soglia del
guasto di 240 (`3 × intervallo + 60`). La supera, fino a 251 secondi, solo
quando un operatore sposta la telecamera e il preset manca per qualche minuto:
in quei minuti il bosco non è sorvegliato, e GUASTO è l'indicazione giusta.
L'avvertenza è stata tolta, e la prova della previsione controlla l'anteprima a
60 secondi.

**Fatto quando** quei quattro controlli passano su un'ora di immagini diurne.

### La prima notte dal vivo (22-23/09/2026)

Motore vero senza interfaccia, sul cloud, con la telecamera ferma a −153,21°:
`disattivata`, K=3, N=10, 60 secondi, invio spento. Dalle 20:04 alle 03:19 ora
italiana, con due interruzioni del contenitore: **379 fotogrammi, 6,3 ore**.
Misura in `misure/montalbano_notte_20260922.csv`, uscite del rilevatore
registrate una volta e riprodotte dalla cache.

- Un fotogramma al minuto, 2 interrogazioni del pan ciascuno, barra mai su
  GUASTO, nessuna sovrimpressione, nessun fotogramma monocromatico: di notte
  l'immagine resta a colori.
- **Nessuna allerta**, conteggio massimo 2 su 3.
- Il rilevatore vede una luce sul versante in primo piano (circa 22×18 pixel)
  44 volte, ma solo in 14 fotogrammi sopra la soglia di 0,30, mai tre in dieci
  minuti. Altri cinque punti superano la soglia una o due volte.
- **`_immobile()` non riconoscerebbe quella luce come ferma.** La telecamera
  non si è mossa, ma il riquadro del rilevatore su un oggetto di 20 pixel cambia
  di qualche pixel a ogni fotogramma: fra due rilevamenti consecutivi l'IoU
  mediano è 0,77, e nessuna delle 42 terne consecutive arriva al 92%. Allineare i
  fotogrammi non servirebbe, perché l'incertezza è del riquadro e non della
  telecamera. Quella notte l'unica difesa è stata la confidenza, rimasta quasi
  sempre sotto soglia.
- La riproduzione coincide con lo storico dal vivo in 330 minuti su 379. I 49
  diversi sono rilevamenti vicini a 0,30 che cambiano lato della soglia perché
  il fotogramma salvato è ricodificato in JPEG. In entrambi i casi nessuna
  allerta e conteggio massimo 2.

Il giudizio: sei ore di notte senza allerte non bastano a stimare i falsi
allarmi del versante. Il dato che conta è un altro: **una luce che una notte
superasse la soglia tre volte in dieci minuti partirebbe come allerta**, perché
senza verifica temporale l'unico filtro che resta per gli oggetti fermi non ha
funzionato su un oggetto di 20 pixel. Se la telecamera torna ferma e la raccolta riprende, va misurato quante
notti succede; la correzione possibile è un confronto del riquadro più
tollerante per gli oggetti piccoli, da misurare anche sulla baseline FIgLib.

Il 26/09 alle 18 la telecamera ruotava senza fermarsi, e la raccolta di giorno
non è partita.

### La seconda raccolta (27/09/2026, telecamera ferma a +147,07°)

Un'altra posizione, scelta da chi gestisce la telecamera: il traliccio occupa il
terzo sinistro, poi il versante boscato e la pianura di Prato. Stessa
configurazione, dalle 18:04 alle 00:04 ora italiana: **354 fotogrammi, 5,9 ore**,
di cui circa un'ora di luce. Misura in `misure/montalbano_147_20260927.csv`.

- **Due allerte false, tutte e due di notte**, alle 20:34 e alle 23:46: due luci
  isolate e azzurrate sul versante buio, riquadri di circa 20×18 pixel, confidenza
  fra 0,30 e 0,61. La riproduzione dalla cache ritrova le stesse due.
- `_immobile()` non le scarta, come previsto dalla notte del 22/09: l'IoU fra
  riquadri consecutivi della stessa luce va da 0,42 a 0,94, e nessuna terna arriva
  al 92% su tutte le coppie.
- Di giorno nessuna allerta. Al tramonto il traliccio è arrivato a 2 rilevamenti
  su 3: se questa posizione resta, va escluso come zona.
- 6 cicli persi su 360 per uno scaricamento interrotto dal sito: il processo usava
  il codice di prima della correzione descritta sopra.

**Senza una correzione, a +147,07° la verifica disattivata dà circa due allerte
false per notte.** Il 22/09 a −153,21° non ne aveva date, ma la causa è la
stessa: il criterio di `_immobile()` non riconosce le luci piccole.

### Due correzioni misurate, adottata la sospensione col buio

Misurate riproducendo dalla cache, con uno script fuori dal repository che
sostituisce `_immobile()` in memoria o filtra le allerte a valle. La variante
senza correzioni riproduce esattamente le tre misure di riferimento (19/12,8/0,
28/10,5/24,4, 27/13,1/19,5).

- **Tolleranza sui bordi per gli oggetti piccoli**: un gruppo di riquadri con il
  lato massimo entro 40 pixel è fermo se ogni bordo resta entro N pixel dal primo.
  Vale per tutte le telecamere.
- **Sospensione col buio**: nessuna allerta automatica se la luminosità media del
  fotogramma è sotto una soglia. Su Montalbano la notte sta fra 16 e 30, il
  pomeriggio fra 59 e 80.

| con `disattivata` | FIgLib: incendi | ritardo | falsi al giorno | Montalbano: allerte in 12,2 h |
|---|---:|---:|---:|---:|
| nessuna correzione | 28/30 | 10,5 | 24,4 | 2 |
| tolleranza 3 o 5 px | 26/30 | 9,0-9,3 | 13,4 | 1 |
| tolleranza 8 px | 26/30 | 9,3 | 13,4 | 0 |
| buio sotto 30 | 27/30 | 9,8 | 24,4 | 0 |
| buio sotto 45 | 26/30 | 9,8 | 20,7 | 0 |
| tolleranza 8 px e buio sotto 45 | 25/30 | 9,3 | 9,8 | 0 |

Con `richiesta` nessuna delle due cambia niente (19/30, 12,8 minuti, zero falsi):
la verifica temporale scarta già quelle luci.

Cosa costano:

- la **tolleranza** perde `hp-w` e `rm-e`, i due incendi che `disattivata`
  rilevava più tardi (30 e 29 minuti): il riquadro del fumo appena nato cambia
  poco quanto quello di una luce. In cambio toglie quasi metà dei falsi allarmi
  diurni di FIgLib (su `om-n`, `om-e`, `pi-s`);
- il **buio sotto 45** perde `rm-s`, l'unico incendio notturno di FIgLib, e
  `rm-e`, rilevato al crepuscolo. Su FIgLib toglie pochi falsi allarmi, perché
  lì sono quasi tutti di giorno; su Montalbano li toglie tutti. Sotto 30 perde
  solo `rm-e`, ma la notte di Montalbano arriva a 29 e il margine non c'è.

**Decisione del 01/11/2026: la sospensione col buio**, solo per Montalbano. È
l'opzione per telecamera `allerte_sospese_al_buio` (Impostazioni, Telecamere,
"sospendi le allerte con il buio"), spenta per tutte le altre. Con luminosità
media sotto `LUMINOSITA_BUIO` (45, `temporale.py`) l'analisi prosegue, ma una
conferma della persistenza diventa `allerta_sospesa_buio`: lo storico la
registra con l'immagine, nessuna notifica parte, e la barra di stato mostra
BUIO. Il prezzo è che di notte Montalbano non dà allerte automatiche. La
tolleranza sui bordi resta non adottata: cambia tutte le telecamere e servono
prima i dati diurni.

### Fase 3: taratura sui fotogrammi raccolti

Con l'archivio della Fase 1, `collauda --negativo` misura i falsi allarmi del
versante reale invece che quelli di FIgLib. Solo qui si decide se le varianti
della verifica temporale citate nella roadmap (soglie dimezzate, 24 incendi su
30 con 5 falsi allarmi) siano accettabili su questa postazione.

È anche il punto in cui si sceglie `modo_verifica`. Le due varianti sono
misurate su FIgLib, con i tasselli allora attivi
(`misure/verifica_disattivata_tasselli_30.csv`,
`misure/scadenza_anche_statico_tasselli_30.csv`; senza tasselli, il valore
predefinito dal 02/11/2026, i falsi scendono a 11,0 e 9,8 al giorno con 29 e 28
incendi, vedi README): `disattivata` porta gli incendi da 19 a
28 su 30 e il ritardo da 12,8 a 10,5 minuti, al prezzo di 24,4 falsi allarmi per
telecamera-giorno contro zero; `scadenza_anche_statico` ne rileva 27 con 19,5
falsi, cioè paga un incendio e due minuti e mezzo per risparmiarne quattro. Quei
numeri vengono da 19,7 ore di immagini della California, non da questo versante:
dicono l'ordine di grandezza del rischio, non quanto costerà qui. Con
`invio_attivo` disattivato un falso allarme è una riga nello storico, e serve
proprio a contarli.

Il confronto con `misure/baseline_30.csv` resta obbligatorio a ogni modifica.

**Fatto quando** esiste una misura dei falsi allarmi su almeno una settimana di
immagini del versante.

### Fase 4: chiedere ai Volontari del CSN

**Decisione del 22/09/2026: al CSN non si chiede niente.** Le domande restano
qui perché le risposte cambierebbero il lavoro. Il carico che VESTA mette sul
sito, con la telecamera ferma e 60 secondi, è un'immagine e due interrogazioni
del pan al minuto.

Da fare in parallelo alla Fase 1, non dopo. Le domande:

1. **Il permesso.** Interrogare il sito ogni 105 secondi è uso automatico di un
   servizio altrui. Il file è pubblico e non esiste un `robots.txt` che lo
   vieti, ma l'assenza di un divieto non è un permesso.
2. **La cadenza sostenibile.** Un fotogramma ogni 105 secondi sono 823 immagini
   al giorno, circa 165 MB, che scendono a 100 MB limitando l'acquisizione alle
   ore di luce. Va detto quanto pesa e va concordato.
3. **Se un preset può restare fermo.** Una telecamera parcheggiata su un settore
   boscato farebbe funzionare VESTA come è progettata, con un fotogramma al
   minuto e nessuna delle complicazioni della Fase 2.
4. **Se esiste un accesso diretto.** La Q8685-E espone uno snapshot HTTP e un
   flusso RTSP. Leggere la telecamera senza passare da FireWeb toglierebbe
   carico al sito e darebbe il fotogramma completo, senza sovrimpressioni.

La quarta domanda è quella che conta: se la risposta è sì, le Fasi 2 e 3 si
semplificano e il resto di questo documento serve solo a spiegare perché.

## 6. Parametri da rivedere

| parametro | valore oggi | con FireWeb | perché |
|---|---:|---:|---|
| `intervallo_secondi` | 60 | 60 | da ferma un fotogramma al minuto; se gira ne arriva comunque uno ogni 105 s |
| `persistenza_n` | 10 | 10, 14 se gira | con il giro dieci minuti contengono 5-6 fotogrammi, e K=3 lascia poco margine |
| `giorni_conservazione` | 60 | 180 | l'archivio serve alla taratura di primavera |
| `modo_verifica` | `richiesta` | `disattivata` | scelta del 22/09; costa 24 falsi allarmi al giorno su FIgLib, e qui il numero va rimisurato |
| `invio_attivo` | falso | falso | nessuna allerta finché i falsi positivi del versante non sono catalogati |
| `BANDA_ORIZZONTE` | 0,25-0,85 | da scegliere | l'orizzonte di questa inquadratura sta più in alto |
| zone escluse | nessuna | da tracciare | nell'inquadratura c'è un palo che taglia la scena in verticale |

Se la telecamera gira il ritardo di rilevamento cresce: la baseline di 12,8
minuti è misurata a un fotogramma al minuto, e il giro ne consegna uno ogni 105
secondi. Da ferma la cadenza è quella di FIgLib.

## 7. Credenziali

**L'accesso non serve.** Il fotogramma, l'angolo e l'elenco delle telecamere
sono pubblici; l'account serve solo a spostare le telecamere, cosa che VESTA non
deve fare. L'integrazione non conserva nessuna credenziale di FireWeb.

Le credenziali del sito, se un giorno serviranno, vanno in `config.json` come
quelle RTSP, mai nel repository.
