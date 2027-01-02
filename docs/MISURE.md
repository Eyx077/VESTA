# Misure

Cosa è stato misurato su VESTA, con quali dati e con quali limiti. Ogni numero
citato in altri documenti viene da qui. Chi cambia un valore predefinito, una
soglia, la verifica temporale o i pesi rifà la misura (skill `misura-benchmark`)
e aggiorna questa pagina.

I file delle misure sono in `misure/`: ogni CSV ha accanto il suo
`.parametri.json`. Il riferimento attuale è `misure/baseline_30.csv`.

---

## Prestazioni di riferimento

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
incendi. La sezione *Perché alcuni incendi non vengono rilevati* riporta le cause: quasi sempre il fumo è chiaro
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
storico con l'immagine, per giudicarle sulla telecamera reale (sezione *Il criterio della luminosità*).

Per ripetere la misura:

```
python vesta.py benchmark --confronta misure/baseline_30.csv
```

`misure/baseline_30.csv` contiene la tabella completa, sequenza per sequenza.
È versionata in git perché ogni modifica futura si confronti con questi valori.

---

## Perché alcuni incendi non vengono rilevati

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

Il criterio della luminosità, descritto sotto, è il tentativo di recuperarne una
parte senza togliere il veto.

**Gli otto che restano**, ripercorsi il 02/01/2027 fotogramma per fotogramma con
le immagini:

| dove si perde il fumo | incendi |
|---|---|
| il rilevatore lo vede, la persistenza conferma, la verifica temporale lo scarta | `mg-w`, `mlo-s`, `pi-e`, `bh-w` (a colori), `rm-s` (notte, bianco e nero) |
| il rilevatore resta quasi sempre sotto 0,3 | `hp-w` (mai sopra 0,2), `mpo-w` (sopra 0,3 in 2 fotogrammi), `om-n` (bianco e nero) |

La verifica risponde quasi sempre 0; solo su `pi-e` arriva a 0,498, contro una
soglia di 0,55. Una verifica a risoluzione piena non serve: a 3072 px gli
incendi rilevati scendono a 21 su 30, con una allerta prematura (1,2 falsi per
telecamera-giorno sulle 19,7 ore senza incendi, fino a 5,8 al 95%) e `rm-e`
perso (`misure/larghezza_3072_30.csv`).

**Su un'immagine in bianco e nero la verifica temporale non rileva niente.** La
maschera richiede un calo di saturazione, che senza colore non esiste
(infrarosso, telecamere monocromatiche). `immagine_monocromatica()`
(`temporale.py`) riconosce il caso e la barra di stato mostra BIANCO E NERO
invece di NORMALE. La prova fallirà quando la verifica rileverà una variazione
su un'immagine grigia: a quel punto l'avviso va rimosso. Usare la sola
luminosità sulle immagini grigie recupera `om-n` ma su `rm-s` (notte, luci
urbane) genera due falsi allarmi: non adottato.

---

## Il criterio della luminosità (in prova)

Il veto `statico` scatta quando la maschera di variazione resta vuota. Succede sia
davanti a un sasso sia davanti a un pennacchio chiaro contro la foschia: il veto
non distingue i due casi, e per questo non scade mai.

Quello che era già misurato, con i tasselli allora attivi:

- togliere il veto funziona e costa troppo: `modo_verifica=disattivata` porta gli
  incendi da 19 a 28 su 30, e i falsi allarmi da zero a 24,4 per
  telecamera-giorno. Far scadere il veto invece di ignorarlo non è un
  compromesso: 27 incendi e 19,5 falsi (`misure/*_tasselli_30.csv`). Senza
  tasselli: 29 e 11,0, 28 e 9,8;
- cinque dei nove incendi recuperati guadagnano allerte premature **sulla stessa
  sequenza**: quel veto non tratteneva solo incendi;
- abbassare `soglia_verifica` non recupera nessuno dei dodici mancati, perché
  nessuno si è fermato su un punteggio: la risposta era sempre `statico`;
- dimezzare le soglie della verifica dà 24 incendi su 30 con 5 falsi allarmi.

**Prima misura, 02/11/2026: la luminosità locale a undici minuti.** Su 28 delle 30
sequenze (le altre due non erano ancora registrate), dalla cache. A ogni veto
`statico` si è misurato, sulla zona della persistenza allargata come nella
verifica, quanto è cambiata la luminosità media rispetto al fotogramma più vecchio
del buffer (11 minuti prima), tolta la variazione dei dintorni. La correlazione
normalizzata, il contrasto e il canale scuro non separano fumo e falsi positivi.
La luminosità li separa in parte: mediana 0,8 sui veti prima dell'ignizione e 2,6
dopo, ma con code che si sovrappongono.

| criterio che toglie il veto (poi scadenza) | incendi | premature |
|---|---|---|
| nessuno (baseline) | 18/28 | 0 |
| luminosità ≥ 3 | 22/28 | 1 (`rm-s`, bianco e nero, notte) |
| ≥ 3, solo a colori | 21/28 | 0 |
| ≥ 3, a colori e non al buio | **20/28** | **0** |
| ≥ 2, a colori | 21/28 | 3 |
| ≥ 5, a colori | 20/28 | 0 |
| ≥ 6, a colori | 19/28 | 0 |

**I numeri da soli ingannano: due "recuperi" su quattro erano falsi.** `rm-e` era
un lampione di 19×14 pixel alle 21, dopo l'ignizione e quindi contato come
rilevato; `rm-s` le luci della città su un'immagine in bianco e nero. Restano
`bm-e` (riquadro sul pennacchio) e `pi-e` (riquadro accanto a una macchia di fumo
all'orizzonte), più alcuni ritardi più brevi (`tp-s` da 19 a 12 minuti, `rm-w` da
13 a 8). Due incendi su 28 danno p = 0,5 al McNemar: una direzione, non una prova.
La soglia è stata scelta sugli stessi dati su cui è misurata, e la finestra senza
falsi allarmi è stretta (a 2 compaiono già). Con l'allerta subito invece che dopo
la scadenza servono soglie da 6 in su: a 4 le premature sono quattro.

Su una telecamera vera il rischio è un'ombra di nuvola che passa su un cespuglio a
colori di giorno: è la misura che FIgLib non può dare. Da qui la proposta di
registrare il criterio nello storico senza che decida niente, e di adottarlo solo
con i dati del versante.

**Seconda misura, stesso giorno: senza tasselli e con il criterio insieme**, sulle
30 sequenze. Senza tasselli la baseline sale da 19 a 22 incendi, ed è diventata
il valore predefinito (`misure/baseline_30.csv` contro `misure/tasselli_30.csv`).
Aggiungendo il criterio della
luminosità (≥ 3, a colori, non al buio) si arriva a **24 su 30, zero premature**,
ritardo censurato 18,2 minuti. I due in più sono `pi-e` e `bh-w` del 2023, e
`bh-w` è il caso per cui il criterio è nato: un pennacchio chiaro ben visibile
sopra una foschia già desaturata, mai confermato dalla verifica. Con la soglia a 4
nessuno dei due viene recuperato: il risultato dipende da un'unità di soglia.
Per questo il criterio è in VESTA solo in prova. Il benchmark lo misura nelle
colonne `*_criterio_luminosita`, che riproducono la variante sequenza per
sequenza.

---

## Parametri misurati

**30 sequenze dicono meno di quanto sembri.** Il riepilogo del benchmark
(`strumenti/statistica.py`) riporta l'intervallo di Wilson degli incendi rilevati
(22/30 è 55,6-85,8%), il limite superiore di Poisson dei falsi allarmi (zero in
19,7 ore è compatibile con fino a 3,66 al giorno) e il ritardo censurato, dove un
incendio mancato conta 40 minuti. `--confronta` aggiunge il McNemar esatto sulle
sequenze discordanti: servono almeno sei incendi guadagnati o persi tutti nello
stesso verso per p<0,05, quindi le decisioni prese su differenze di 1-3 incendi
indicano una direzione, non una prova. 0 persi e 9 recuperati di `disattivata`
danno p=0,004.

**Aumentare K fa perdere incendi.** Misura del 12/09/2026, stesso codice, quattro
sequenze (`misure/persistenza_k_4.csv`): K=3 le rileva tutte (2, 3, 4, 38 min),
K=6 ne rileva **due**. Un pennacchio che si sposta fra celle vicine accumula tre
rilevamenti in dieci minuti, non sei. Il valore predefinito è 3 ed è l'unico
misurato: chi lo modifica ripete la misura. La stima "(K-1) minuti di ritardo"
è falsa. La stessa misura mostra che `_immobile` e la scadenza della verifica temporale non
introducono regressioni: a K=3 i quattro ritardi coincidevano con la baseline
della 2.0.9 (quella della 2.0.10 lavora a 2048 px e ne accorcia due).

**L'analisi a tasselli è un compromesso misurato.** Su 18 sequenze FIgLib: +1
incendio e -0,4 min di ritardo, contro 2,7 volte i falsi positivi su cielo
sereno e 13 volte il costo (2,6 s contro 0,20 s su 3072x2048).
**Alla soglia predefinita i tasselli perdono incendi, e dal 02/11/2026 sono
spenti per impostazione predefinita** (30 sequenze, `misure/baseline_30.csv`
contro `misure/tasselli_30.csv`): senza tasselli 22 incendi su 30 contro 19, zero
allerte premature in entrambi i casi, ritardo censurato 20,3 contro 22,8 minuti,
sette ritardi più brevi e sei più lunghi (`pi-s` e `lp-s` da 9-10 a 17 minuti). I
tre recuperati sono sul fumo, controllati sulle immagini. McNemar
p = 0,25. La causa non è che il filtro guardasse solo il riquadro più sicuro di ogni
fotogramma: da quando li valuta tutti, con i tasselli restano 19 incendi su 30,
zero premature, ritardo censurato 22,7 minuti, e due ritardi si accorciano di 2 e
1 minuti (`misure/tasselli_riquadri_multipli_30.csv`). Senza tasselli la stessa
modifica non cambia nessuna delle 30 sequenze. La causa non è nota.
Non c'è migrazione: `Config.salva()` scrive tutti i
campi, quindi un `config.json` precedente ha `true` scritto e lo mantiene, e non
si distingue da una scelta dell'utente. Per questo `avvertenze()` segnala i
tasselli attivi, con i numeri.

**La larghezza di analisi determina quanti incendi conferma la verifica
temporale.** La verifica lavora sul buffer ridotto, dove un pennacchio
all'orizzonte è largo pochi pixel: senza tasselli 18 incendi su 30 a 640 px, 19
a 960, 22 a 2048 (`misure/larghezza_*_30.csv`, apertura 3x3); con i tasselli
erano 17, 18 e 19. `larghezza_analisi_consigliata()`
sceglie in base alla RAM, quindi `--predefinita` produce misure diverse su
computer diversi: `parametri()` del benchmark registra la larghezza effettiva,
e una prova lo verifica. Chi riporta `APERTURA_MASCHERA` a 5 deve ripetere la
misura: a 640 px costa tre incendi. Le varianti che recuperano più incendi
(soglie dimezzate, "o" invece di "e") generano 5-7 falsi allarmi sulle 19,7 ore
di immagini negative: non sono state adottate, la scelta richiede i dati della
telecamera reale.

**`modo_verifica` scavalca quel veto, ed è opt-in.** Oltre a `richiesta`
(predefinito) esistono `scadenza_anche_statico`, dove la scadenza vale anche
senza variazioni misurate, e `disattivata`, dove l'allerta parte appena la
persistenza conferma. Servono a una telecamera su cui la verifica non misura
niente, come un preset di FireWeb o un'immagine in bianco e nero. Con questi
due modi `Config.errori()` **richiede K>=3**: `_immobile()` valuta da tre
riquadri in su, e a K=2 la persistenza conferma prima, quindi un cespuglio
genera un'allerta (misurato: una allerta a K=2, nessuna a K=3). Chi tocca il
minimo di `_immobile()` deve rimisurare la baseline. Il prezzo dei due modi è
misurato sulle 30 sequenze senza tasselli (`misure/verifica_disattivata_30.csv`,
`misure/scadenza_anche_statico_30.csv`, 02/11/2026): 29 incendi su 30 e 11,0
falsi per telecamera-giorno con `disattivata`, 28 e 9,8 con
`scadenza_anche_statico`, contro 22 e zero della baseline. Con i tasselli erano
28 e 24,4, 27 e 19,5, contro 19 e zero (`misure/*_tasselli_30.csv`). Il modo
intermedio non è un compromesso: costa un incendio e 1,7 minuti di ritardo per un
falso allarme al giorno in meno. Con i tasselli, cinque dei nove incendi
recuperati portavano anche falsi allarmi sulla stessa sequenza.

**Con `disattivata`, di notte partono allerte sulle luci.** Due notti su
Montalbano (settembre 2026): due allerte false su luci isolate di 20 pixel, che
`_immobile()` non riconosce perché il riquadro del rilevatore cambia di qualche
pixel a ogni minuto (IoU 0,42-0,94). L'opzione per telecamera
`allerte_sospese_al_buio` le sospende sotto `LUMINOSITA_BUIO` (45): l'esito
diventa `allerta_sospesa_buio`, registrato e senza notifica, e la barra mostra
BUIO. Su FIgLib con `disattivata` costa l'unico incendio notturno e uno al
crepuscolo (28 su 30 diventano 26, misurato con i tasselli). È spenta per ogni telecamera che non la
sceglie; i numeri sono in
[Montalbano dal vivo](#montalbano-dal-vivo-settembre-2026).

**Le colonne `scartati_*` del CSV contano anche i minuti prima dell'ignizione.**
Lette da sole hanno portato a scrivere che "dieci incendi arrivano alla
verifica e vengono tutti scartati", ed era falso: `20240908 rm-e` non ha scarti
della verifica dopo l'ignizione, `20200202 hp-w` si ferma su `_immobile`. Per
capire dove si ferma un incendio bisogna riprodurre la sequenza e leggere gli
esiti dal minuto dell'ignizione.

---

## Montalbano dal vivo (settembre 2026)

Due raccolte contro la telecamera pubblica del Montalbano, descritta in
[FIREWEB.md](FIREWEB.md), con il motore vero senza interfaccia e la telecamera
ferma. Le misure sono di quando i tasselli erano attivi. La procedura è la skill
`raccolta-dal-vivo`, e i risultati delle prossime raccolte si aggiungono qui.

### La prima notte (22-23/09/2026, telecamera ferma a −153,21°)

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
  il codice di prima che `SorgenteFireWeb` riprovasse gli scaricamenti
  interrotti.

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

**Il modello temporale di Pyronear costa poco, se ricorda i ritagli già
calcolati** ([#41](https://github.com/Eyx077/VESTA/issues/41)). Misura del
27/11/2026 in cloud, Xeon a 2,1 GHz, 1 thread, con i pesi `tenacious-tiger`
v8.3.0 e il modello temporale v0.6.1 (`misure/costo_giudice_30.csv`). Il PC
della sede sarà diverso: per trasferire i tempi conta il rapporto con U, il
tempo del rilevatore sullo stesso computer (qui 0,58 s).

Sulle 30 sequenze, con la v8.3.0 a soglia 0,10, i sospetti da giudicare ogni
minuto sono in mediana 1, al 95° percentile 2, al massimo 4, e nel 43% dei
minuti nessuno. Sono contati su tutti i minuti, quindi per eccesso: il giudice
voterebbe solo su quelli confermati dalla persistenza. Su `hp-w` la v8.3.0 non
vede niente, come i pesi di oggi.

| sospetti per telecamera | minuto con 2 telecamere, 95° percentile |
|---|---:|
| 0 | 1,2 s (2,2 U) |
| 1 | 1,5 s (2,6 U) |
| 3 | 2,2 s (3,8 U) |
| 5 | 2,6 s (4,6 U) |
| 8 | 3,5 s (6,1 U) |

Il conto vale solo con la cache dei ritagli, un ritaglio nuovo per sospetto e
per minuto. La memoria di picco del processo, con i buffer di due telecamere a
2048 px, l'arena ONNX del giudice spenta e lotti da 4 ritagli, è di 971 MB.

Le varianti vengono dalla prima misura dello stesso giorno, sulla stessa
macchina (U 0,57 s), riportata solo nella
[#41](https://github.com/Eyx077/VESTA/issues/41) e senza un file in `misure/`:
senza cache, con 3 sospetti si sale a 19 s al minuto; il picco passa da 767 MB
con il solo rilevatore a 939 MB con il giudice, che con l'arena accesa e lotti
da 20 aggiunge 265 MB; far decidere i pesi di oggi e usare la v8.3.0 solo per il
giudice costa circa 1,2 s in più al minuto e porta il picco a 1353 MB.

---

## Come si misura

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

**Il modello temporale e il banco sigillato:**

```
python strumenti/costo_giudice.py --rilevatore <v8.3.0> --giudice <model_onnx>   tempi e memoria, 2 telecamere
python strumenti/costo_giudice.py ... --sorgente-tubi <temporal-model/core/src>  anche i sospetti per minuto
python strumenti/banco_sigillato.py                                              sceglie e scarica il banco V
python strumenti/banco_sigillato.py --verifica                                   le sequenze sono quelle del manifest?
```

Il banco sigillato V (`misure/banco_v.csv`, [#42](https://github.com/Eyx077/VESTA/issues/42))
contiene tutti i 97 incendi FIgLib dal 2022 a colori, accesi fra le 8 e le 16
ora locale, uno per incendio, esclusi quelli delle 30 sequenze della baseline.
Pyronear ha addestrato su FIgLib fino al 2021: le 30 sequenze servono solo a
controllare che niente peggiori, V a misurare un recupero. Su V si esegue una
sola misura, il 28/02/2027, e nessuno ne guarda i risultati prima.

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
