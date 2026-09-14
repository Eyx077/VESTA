# Che telecamera comprare per VESTA

Scritto il 31/08/2026, quando la telecamera non c'era ancora.
Ogni numero qui dentro e' stato verificato nel codice, non stimato.

---

## 1. La cosa che decide tutto: i megapixel arrivano davvero al modello

Prima di consigliare qualcosa ho verificato una cosa sola, perche' se la
risposta fosse stata l'opposto tutta questa pagina cambiava:

> **il fotogramma viene rimpicciolito prima di essere analizzato?**

**No.** Il fotogramma grezzo della telecamera va dritto al rilevatore
(`vesta/motore.py:292`), e il rilevatore lo ritaglia in tasselli **a piena
risoluzione** dal fotogramma originale (`vesta/temporale.py:641-645`). L'unico
ridimensionamento a 1024 px che si trova nel motore (`motore.py:386-388`) serve
solo a fare la fotina JPEG per l'interfaccia: non tocca l'analisi.

Quindi **una 4K non e' un vezzo: quadruplica i pixel sul pennacchio.**

Il tiling analizza solo la fascia dell'orizzonte, dal 25% all'85%
dell'altezza (`FASCIA_ORIZZONTE`, `temporale.py:96`), in tasselli da 640 px
sovrapposti al 25%. Contati:

Misurato il 31/08/2026 su questa macchina, con i pesi veri e un fotogramma
FIgLib riscalato (`RilevatoreATile.tile()` per il conteggio, `analizza()` per il
tempo). La colonna "PC datato" applica il rapporto 1,7x fra 12 e 2 thread gia'
misurato in `config.py`.

| sensore | tasselli per ciclo | tempo misurato | su PC datato (x1,7) |
|---|---:|---:|---:|
| 720p (1280x720) | 3 | 0,61 s | ~1,0 s |
| 1080p (1920x1080) | 8 | 1,8 s | ~3,0 s |
| **4K (3840x2160)** | **24** | **5,0 s** | **~8,6 s** |

Su 60 secondi di budget al minuto, la 4K costa l'**8% qui, il 14% su un PC
datato**. Te la puoi permettere senza pensarci -- ma il numero e' questo, non
lo 0,61 s che vale solo a 720p.

## 2. La cosa che quasi nessuno ti direbbe: NON prendere una PTZ

Sembra che una telecamera motorizzata che ruota sia meglio: vede di piu'.
**Per VESTA e' il contrario, e la romperebbe.**

Il filtro di persistenza non conta solo *quante* volte ha visto qualcosa:
conta quante volte l'ha visto **nello stesso punto dell'inquadratura**. Divide
l'immagine in una griglia 16x9 e pretende K=3 rilevazioni entro N=10 minuti
nella stessa cella (tolleranza 1 cella). Se la telecamera si e' mossa fra un
minuto e l'altro, lo stesso pennacchio cade in celle diverse, non accumula mai
le tre rilevazioni **e l'allerta non parte mai.**

Pyronear le PTZ le usa (montano due `RLC-823A 16X` su tralicci, ~290 EUR l'una)
ma per un mestiere diverso dal nostro: scandagliano 360 gradi a 30-60 km di
distanza con lo zoom 16x, e il loro software sa a quale preset e' puntata la
telecamera in ogni istante. VESTA guarda **un settore fisso**. Non ci serve.

**Serve un corpo fisso.** Se poi ha lo zoom motorizzato (varifocale) e' un
vantaggio: regoli l'inquadratura una volta dal telefono senza risalire sul
tetto, e poi resta ferma li'.

## 3. Cosa comprare

### Consigliata — Reolink RLC-811A, ~120-135 EUR

Prezzi rilevati il 31/08/2026 (Trovaprezzi, Kaufland): **117-137 EUR** secondo il
rivenditore, ~104 EUR con coupon. Il listino oscilla: riverificalo il giorno
che compri.

- 8 MP / 4K (3840x2160), sensore 1/2.8"
- obiettivo **varifocale motorizzato 2,7-13,5 mm**: campo visivo regolabile da
  **105 gradi a 31 gradi** senza toccare la telecamera
- PoE (un solo cavo di rete porta corrente e dati), IP67
- RTSP standard, che e' l'unica cosa che a VESTA interessa davvero

E' il punto di equilibrio: corpo fisso (la persistenza funziona) ma
inquadratura regolabile (punti esattamente il crinale che ti interessa).

Quanti pixel prende un pennacchio largo 30 m, a 4K:

| distanza | a 105 gradi (tutto aperto) | a 60 gradi (consigliato) | a 31 gradi (tutto chiuso) |
|---|---:|---:|---:|
| 3 km | 21 px | 37 px | 71 px |
| 5 km | 13 px | 22 px | 43 px |
| 8 km | 8 px | 14 px | 27 px |

E ricorda che ogni tassello da 640 px viene poi dato in pasto al modello a
1024 px: e' un ingrandimento di 1,6x. I 22 px a 5 km diventano ~35 px sotto gli
occhi della rete. Sono sufficienti.

**Impostazione consigliata: zoom a meta' circa, ~60 gradi**, inquadrando il
crinale con **un po' di cielo sopra** -- il fumo si vede perche' sale contro il
cielo, non contro il bosco.

### Se il budget e' stretto — Reolink RLC-810A, ~90-110 EUR

Stessa 4K, stesso PoE, stesso IP67, ma **obiettivo fisso**: l'inquadratura te
la tieni com'e'. Funziona benissimo, semplicemente devi azzeccare il
puntamento a mano quando la monti.

### Prima di spendere un euro — la prova a costo zero

Hai un vecchio telefono Android in un cassetto? Installaci un'app che espone
RTSP, appoggialo a una finestra che guarda il bosco, e metti il suo indirizzo
nel campo **Sorgente** di VESTA. Fai girare la catena completa per qualche
giorno.

Serve a rispondere a domande che nessuna scheda tecnica risponde: da dove si
vede davvero il crinale, quante ore al giorno il sole ti sta in faccia, quanti
falsi allarmi genera quel punto di vista. **Poi** compri, sapendo dove metterla.

## 4. Quando la avrai in mano

1. **Attaccala alla rete** e trova il suo indirizzo IP (dall'app Reolink o dal
   pannello del router).
2. **In Impostazioni -> Telecamere**, nel campo Sorgente, metti:
   `rtsp://utente:password@INDIRIZZO_IP:554/h264Preview_01_main`
   (`_main` = flusso a piena risoluzione, quello che ci serve. `_sub` e' il
   flusso ridotto: non usarlo, butti via i pixel del punto 1.)
3. **Se non si connette**, prima prova quello stesso indirizzo in VLC. Se non
   va in VLC non e' colpa di VESTA.
4. **Calibra la geometria** della telecamera: campo visivo e azimut del centro. Il
   valore predefinito di 60 gradi ha scritto nel codice `(da calibrare!)`
   (`temporale.py:99`). Senza calibrazione l'allerta ti dice una direzione
   bussola sbagliata, ed e' peggio di non dirtela.
5. **Disegna le zone da ignorare** su camini, case, strade bianche: risparmiano
   mesi di falsi allarmi.
6. **Se ne colleghi piu' d'una**, ripeti dal punto 1 con *Aggiungi*: sorgente,
   calibrazione e zone sono di ogni telecamera, le soglie valgono per tutte.

## 5. Tre cose che devi sapere prima, non dopo

**VESTA e' cieca di notte.** Riconosce il fumo perche' lo *vede*: al buio non
c'e' niente da vedere, e i LED infrarossi della telecamera arrivano a 30 metri,
non a 5 km. Peggio: il controllo sul fotogramma nero (`sorgenti.py:115-116`)
scarta i fotogrammi troppo scuri, quindi di notte vedrai errori di cattura.
Vigilanza reale: **dall'alba al tramonto.** Per la notte servirebbe una
termica, che e' un altro ordine di prezzo.

**Di giorno deve restare a colori.** La verifica fisica riconosce il fumo da un
calo di saturazione: se la telecamera passa in bianco e nero (infrarosso acceso
all'alba, al tramonto, con la nebbia) nessuna allerta automatica puo' partire.
Misurato su FIgLib il 13/09/2026: le due sequenze da telecamere monocromatiche
su trenta sono mancate tutte e due. VESTA se ne accorge e la fascia dice
**SENZA COLORE** invece di CALMO; se succede di giorno, nelle impostazioni
dell'immagine va tolto il passaggio automatico al notturno.

**Punta il bosco, non il paese.** Se l'inquadratura prende case, giardini o
strade con persone riconoscibili, entri nella normativa sulla videosorveglianza
con tutto quello che comporta per un'associazione. Puntata su un crinale
boscato a chilometri, il problema semplicemente non esiste. E' anche la
posizione che funziona meglio.

**La password della telecamera non esce piu' in chiaro** -- ma c'e' voluta una
correzione. Scrivendo questa pagina avevo trovato che `Config.pubblica()`
mascherava il token di Telegram ma **non** il campo `sorgente`, che contiene
`rtsp://utente:password@...`: chiunque aprisse l'interfaccia la leggeva.
Corretto il 31/08/2026 (commit `6cf3e82`): la password esce sempre come
`rtsp://utente:***@...`, e risalvare le impostazioni non sovrascrive il valore
vero con la maschera.

Il consiglio che stava qui -- tenere spenta l'interfaccia in LAN -- non serve
piu': dalla 2.0.5 VESTA e' una finestra e non apre nessuna porta. Per
leggere o cambiare qualcosa bisogna essere seduti davanti alla macchina.

## 6. Quante comprarne

Sulla stessa postazione ne stanno **fino a sei**, ognuna con il suo nome, il
suo indirizzo e la sua direzione. Non serve un secondo PC: il rilevatore e'
uno solo per tutte e le telecamere si mettono in coda, quindi la memoria non
si moltiplica. Il tempo si somma: sei telecamere 4K con i tasselli accesi
consumano circa un quarto del minuto disponibile.

**Il secondo acquisto migliore non e' una telecamera migliore: e' una
telecamera altrove.** VESTA da un punto solo sa dire *da che parte*, non *a
che distanza* -- un angolo non e' una posizione. Due telecamere che
inquadrano la stessa valle da punti diversi danno due angoli che si
incrociano, e quell'incrocio e' il fuoco. Il conto lo fai tu sulla mappa con
le due direzioni che arrivano su Telegram; VESTA non lo fa da sola. Ma e'
l'unico modo per passare da una direzione a un luogo, e costa quanto la
seconda telecamera piu' economica di questa pagina.

Se invece le punti tutte nella stessa direzione, non guadagni un incrocio:
guadagni solo altri occhi sullo stesso pezzo di bosco.

---

Fonti per modelli e prezzi (verifica il prezzo del giorno su Trovaprezzi):
Reolink [RLC-811A](https://reolink.com/product/rlc-811a/),
[RLC-810A](https://reolink.com/product/rlc-810a/),
[RLC-823A 16X](https://reolink.com/product/rlc-823a-16x/),
[formato RTSP](https://support.reolink.com/articles/900000630706-Introduction-to-RTSP/),
[pyro-engine](https://github.com/pyronear/pyro-engine).
