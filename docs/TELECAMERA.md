# Scelta della telecamera per VESTA

Documento del 31/08/2026, scritto prima dell'acquisto della telecamera. I
valori tecnici sono verificati sul codice.

---

## 1. La risoluzione del sensore arriva al rilevatore

> **Aggiornamento del 02/11/2026.** L'analisi a tasselli è spenta per
> impostazione predefinita. Alla soglia di 0,30, sulle 30 sequenze FIgLib
> (fotogrammi da 3072x2048, vicini alla 4K), senza tasselli VESTA rileva 22
> incendi invece di 19 (README, *Prestazioni misurate*). Senza tasselli il
> rilevatore riceve l'inquadratura intera ridotta a 1024 px: quello che questa
> sezione dice dei pixel che arrivano al rilevatore vale solo con i tasselli
> attivi. La risoluzione conta ancora per la verifica temporale, che lavora a
> 2048 px sui computer con almeno 8 GB di RAM. Una 1080p le fornisce 1920 px,
> una 4K tutti i 2048. Su 30 incendi la verifica ne conferma 22 a 2048 px, 19 a
> 960 e 18 a 640. La 4K resta consigliata per la verifica temporale e per poter
> riattivare i tasselli. Il tempo di calcolo della tabella qui sotto vale solo
> con i tasselli: senza, l'analisi di un fotogramma dura circa 0,2 s.

Il consiglio dipende da una verifica preliminare:

> **VESTA riduce il fotogramma prima dell'analisi?**

**No.** Il fotogramma acquisito dalla telecamera arriva intero al rilevatore
(`MotoreTelecamera._esegui_ciclo`), e l'analisi a tasselli ritaglia i tasselli
**a piena risoluzione** dal fotogramma originale (`RilevatoreATasselli`). La
riduzione a 1024 px nel motore (`_aggiorna_anteprima`) produce solo l'anteprima
JPEG per l'interfaccia e non influisce sull'analisi.

**Una telecamera 4K porta quindi sul pennacchio quattro volte i pixel di una
1080p.**

L'analisi a tasselli esamina solo la banda dell'orizzonte, dal 25% all'85%
dell'altezza (`BANDA_ORIZZONTE` in `temporale.py`), con tasselli da 640 px
sovrapposti al 25%.

Misura del 31/08/2026, con i pesi reali e un fotogramma FIgLib ridimensionato
(`RilevatoreATasselli.tasselli()` per il conteggio, `analizza()` per il tempo).
La colonna "computer datato" applica il rapporto di 1,7 fra 12 e 2 thread
misurato nella tabella dei tempi del README.

| sensore | tasselli per ciclo | tempo misurato | computer datato (x1,7) |
|---|---:|---:|---:|
| 720p (1280x720) | 3 | 0,61 s | ~1,0 s |
| 1080p (1920x1080) | 8 | 1,8 s | ~3,0 s |
| **4K (3840x2160)** | **24** | **5,0 s** | **~8,6 s** |

Su 60 secondi disponibili per ciclo, una 4K occupa l'**8% del minuto, il 14% su
un computer datato**. Il costo è sostenibile, ma va calcolato su questi valori:
gli 0,61 s valgono solo a 720p.

## 2. Evitare le telecamere PTZ

Una telecamera motorizzata copre un'area più ampia, ma **con VESTA impedisce le
allerte.**

Il filtro di persistenza conta i rilevamenti **nella stessa posizione
dell'inquadratura**. Divide l'immagine in una griglia 16x9 e richiede K=3
rilevamenti entro N=10 minuti nella stessa cella, con tolleranza di una cella.
Se la telecamera si muove fra un minuto e l'altro, lo stesso pennacchio cade in
celle diverse, i rilevamenti non si accumulano **e l'allerta non parte.**

Pyronear usa telecamere PTZ (due `RLC-823A 16X` per traliccio, circa 290 EUR
l'una) per un compito diverso: esplora 360 gradi fino a 30-60 km con zoom 16x,
e il software conosce in ogni istante il preset inquadrato. VESTA sorveglia **un
settore fisso**.

**Serve una telecamera a posizione fissa.** Uno zoom motorizzato (obiettivo
varifocale) è utile: l'inquadratura si regola una volta dall'app, senza salire
sul tetto, e poi non cambia.

## 3. Modelli consigliati

### Consigliata: Reolink RLC-811A, circa 120-135 EUR

Prezzi rilevati il 31/08/2026 (Trovaprezzi, Kaufland): **117-137 EUR** secondo
il rivenditore, circa 104 EUR con coupon. Il prezzo varia: va verificato al
momento dell'acquisto.

- 8 MP / 4K (3840x2160), sensore 1/2.8"
- obiettivo **varifocale motorizzato 2,7-13,5 mm**: campo visivo regolabile da
  **105 a 31 gradi** senza intervenire sulla telecamera
- PoE (un solo cavo di rete per alimentazione e dati), IP67
- RTSP standard, l'unico requisito di VESTA

Combina una posizione fissa, necessaria alla persistenza, con un'inquadratura
regolabile sul crinale da sorvegliare.

Pixel occupati da un pennacchio largo 30 m, in 4K:

| distanza | a 105 gradi (grandangolo) | a 60 gradi (consigliato) | a 31 gradi (tele) |
|---|---:|---:|---:|
| 3 km | 21 px | 37 px | 71 px |
| 5 km | 13 px | 22 px | 43 px |
| 8 km | 8 px | 14 px | 27 px |

Il rilevatore ingrandisce di 1,6x ogni tassello da 640 px e lo analizza a
1024 px: i 22 px a 5 km diventano circa 35 px, una dimensione sufficiente.

**Impostazione consigliata: zoom intermedio, circa 60 gradi**, con il crinale
inquadrato e **una porzione di cielo sopra**: il fumo si distingue meglio contro
il cielo che contro il bosco.

### Alternativa economica: Reolink RLC-810A, circa 90-110 EUR

Stessa risoluzione 4K, PoE e IP67, con **obiettivo fisso**: l'inquadratura non
si regola dopo l'installazione, quindi l'orientamento va scelto con cura al
montaggio.

### Prova senza costi prima dell'acquisto

Un vecchio telefono Android con un'app che trasmette in RTSP, appoggiato a una
finestra con vista sul bosco, può fare da sorgente di VESTA: basta inserirne
l'indirizzo nel campo **Sorgente** e lasciare in funzione la catena completa
per qualche giorno.

La prova risponde a domande che la scheda tecnica non copre: da quale punto il
crinale è visibile, per quante ore al giorno il sole è in controluce, quanti
falsi allarmi genera quell'inquadratura. L'acquisto viene dopo, con la
posizione già scelta.

## 4. Configurazione dopo l'acquisto

1. **Collegare la telecamera alla rete** e individuarne l'indirizzo IP (dall'app
   Reolink o dal pannello del router).
2. **In Impostazioni → Telecamere**, nel campo Sorgente, inserire:
   `rtsp://utente:password@INDIRIZZO_IP:554/h264Preview_01_main`
   (`_main` è il flusso a piena risoluzione; `_sub` è il flusso ridotto e
   perde i pixel descritti al punto 1.)
3. **Se VESTA non si connette**, provare lo stesso indirizzo in VLC. Se non
   funziona neanche in VLC, il problema è nella telecamera o nella rete.
4. **Calibrare la geometria**: campo visivo e azimut del centro. Il valore
   predefinito di 60 gradi (`CAMPO_VISIVO_GRADI`) non corrisponde a nessuna
   telecamera specifica. Senza calibrazione l'allerta riporta una direzione
   sbagliata, che può inviare la squadra nel posto sbagliato.
5. **Disegnare le zone escluse** su camini, case e strade sterrate: evitano mesi
   di falsi allarmi.
6. **Per ogni telecamera aggiuntiva**, ripetere dal punto 1 con *Aggiungi*:
   sorgente, calibrazione e zone escluse sono specifiche di ogni telecamera, le
   soglie valgono per tutte.

## 5. Limiti da conoscere prima dell'acquisto

**Di notte VESTA non vede il fumo.** Il rilevamento è visivo: al buio il fumo
non è visibile, e i LED infrarossi della telecamera illuminano fino a 30 metri,
non fino a 5 km. La sorgente scarta i fotogrammi completamente neri (luminosità
media sotto 1), che compaiono come errori di acquisizione. Copertura reale:
**dall'alba al tramonto.** Per la notte servirebbe una termocamera, con costi di
un altro ordine di grandezza.

**Di giorno l'immagine deve restare a colori.** La verifica temporale riconosce
il fumo da un calo di saturazione: se la telecamera passa al bianco e nero
(infrarosso attivo all'alba, al tramonto o con la nebbia) nessuna allerta
automatica può partire. Nella misura su FIgLib del 13/09/2026, entrambe le
sequenze da telecamere monocromatiche su trenta non sono state rilevate. VESTA
riconosce la situazione e la barra di stato mostra **BIANCO E NERO** invece di
NORMALE; se accade di giorno, va disattivato il passaggio automatico alla
modalità notturna nelle impostazioni immagine della telecamera.

**Inquadrare il bosco, non il paese.** Un'inquadratura che riprende case,
giardini o strade con persone riconoscibili ricade nella normativa sulla
videosorveglianza, con i relativi obblighi per un'associazione. Un crinale
boscato a qualche chilometro evita il problema ed è anche l'inquadratura più
efficace.

**La password della telecamera non compare in chiaro.** Durante la stesura di
questo documento è emerso che la funzione che prepara i dati per l'interfaccia
mascherava il token Telegram ma **non** il campo `sorgente`, che contiene
`rtsp://utente:password@...`: la password era visibile nell'interfaccia. La
correzione del 31/08/2026 (commit `6cf3e82`) maschera sempre la password come
`rtsp://utente:***@...` (oggi in `Config.dati_mascherati()`), e salvare di nuovo
le impostazioni non sostituisce il valore reale con la maschera.

Questo documento consigliava di non esporre l'interfaccia sulla rete locale.
Dalla 2.0.5 VESTA è un'applicazione desktop e non apre porte di rete: leggere o
modificare la configurazione richiede l'accesso al computer della postazione.

## 6. Numero di telecamere

Una postazione gestisce **fino a sei telecamere**, ciascuna con nome, indirizzo
e direzione propri. Non serve un secondo computer: il rilevatore è condiviso e
le telecamere accedono a turno, quindi la memoria non si moltiplica. I tempi di
analisi invece si sommano: sei telecamere 4K con l'analisi a tasselli occupano
circa un quarto del minuto disponibile, senza tasselli (il valore predefinito dal
02/11/2026) poco più di un secondo.

**Il secondo acquisto più utile è una telecamera in un'altra posizione.** Da un
solo punto VESTA indica la direzione del fumo, non la distanza: un angolo non è
una posizione. Due telecamere che inquadrano la stessa valle da punti diversi
forniscono due direzioni che si intersecano nel punto dell'incendio.
L'intersezione la calcola l'operatore sulla mappa, con le due direzioni
ricevute su Telegram; VESTA non la calcola. È comunque l'unico modo per passare
da una direzione a una posizione, e costa quanto la telecamera più economica di
questa pagina.

Più telecamere orientate nella stessa direzione non forniscono un'intersezione:
aumentano solo la copertura dello stesso settore.

---

Fonti per modelli e prezzi (prezzo aggiornato su Trovaprezzi):
Reolink [RLC-811A](https://reolink.com/product/rlc-811a/),
[RLC-810A](https://reolink.com/product/rlc-810a/),
[RLC-823A 16X](https://reolink.com/product/rlc-823a-16x/),
[formato RTSP](https://support.reolink.com/articles/900000630706-Introduction-to-RTSP/),
[pyro-engine](https://github.com/pyronear/pyro-engine).
