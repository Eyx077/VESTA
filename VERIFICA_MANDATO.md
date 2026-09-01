# Verifica del MANDATO contro il codice vero

*1 settembre 2026 — prima di eseguire il piano.*

`MANDATO.md` e' un'analisi esterna: e' stata scritta guardando il progetto, non
eseguendolo. Prima di cambiare il codice sulla sua parola ho verificato ogni
affermazione andando a leggere le righe citate, e dove serviva misurando.

**Il risultato conta piu' del conteggio: due dei tre difetti piu' gravi che ho
trovato non sono nel documento, e due degli interventi che il documento mette in
cima non vanno fatti.**

| | affermazioni |
|---|---|
| confermate | 7 |
| vere a meta' (fatto giusto, conseguenza sbagliata) | 9 |
| gia' fatte nel progetto | 3 |
| smentite | 2 |
| trovate da noi, non nel documento | 2 |

---

## I tre guasti gravi

### 1. Togliere la spunta "raggiungibile dagli altri PC" apre VESTA invece di chiuderla

**Non e' nel documento.** E' emerso verificando l'affermazione TEL1.

`_autorizza()` comincia con `if not self.config.ascolta_lan: return`
(`vesta/server.py:214`), e legge la configurazione **viva**. Ma l'indirizzo su
cui il server ascolta e' scelto una volta sola all'avvio
(`vesta/server.py:236`). E `ascolta_lan` non e' fra i parametri "pesanti" di
`applica_config` (`vesta/motore.py:588`), quindi si cambia a caldo e
l'interfaccia non chiede nessun riavvio.

Le tre cose insieme si invertono: su una VESTA avviata in rete, **togliere** la
spunta lascia il socket su `0.0.0.0` e spegne il controllo della chiave.
Misurato in sequenza: prima `POST /api/comando` dalla LAN senza chiave → 401;
dopo `POST /api/config {"ascolta_lan": false}` → la stessa richiesta passa, e
`POST /api/config {"postazione": "DIROTTATA", "invio_reale": false}` va a segno.

Chi segue il consiglio scritto nel progetto stesso (`TELECAMERA.md:152`, "tieni
`ascolta_lan` spento se non ti serve") crede di aver chiuso la porta e ha tolto
la serratura.

### 2. VESTA puo' piantarsi senza che nessun indicatore lo dica

Il documento (SIS1) dice: "se `cv2.VideoCapture` non rilascia il socket, dopo N
cicli la telecamera non risponde piu'". **Quel meccanismo e' smentito**: il
rilascio e' incondizionato, in un `finally` (`vesta/sorgenti.py:128-129`).

Ma la conclusione e' giusta per un'altra strada. Il timeout di
`vesta/sorgenti.py:105-110` e' controllato **fra** una `cap.read()` e l'altra,
quindi non interrompe mai una lettura in corso; ne' l'apertura ne' la lettura
hanno un timeout proprio, e `OPENCV_FFMPEG_CAPTURE_OPTIONS` non e' mai
impostata. Contro una telecamera raggiungibile in TCP che smette di consegnare
RTP — singhiozzo dello switch PoE, firmware impallato, firewall che passa a
DROP — `cap.read()` non ritorna piu'.

Da quel momento, e nessuno se ne accorge:

- il watchdog interno si attiva solo su `FrameNonDisponibile`, cioe' solo se
  `leggi()` **ritorna** (`vesta/motore.py:409-413`);
- `/api/salute` risponde `{"ok": true, "attivo": true}` perche' guarda
  `is_alive()`, che resta vero per un thread congelato dentro codice C;
- l'interfaccia non segnala niente, perche' guarda `errori_consecutivi`, che
  resta 0;
- `RestartOnFailure` del compito pianificato non riavvia niente, perche' il
  processo e' vivo.

Va corretta anche la Guida (`vesta/web/index.html:339-344`), che presenta il
riavvio automatico come rimedio proprio al caso "un blocco alle tre di notte":
quel meccanismo copre la morte del processo, non il blocco.

### 3. Il silenzio di VESTA e' identico alla vigilanza tranquilla

Confermato (OPS2). I soli tre punti che mandano un Telegram sono l'allerta, il
watchdog telecamera e il pulsante di prova: nessuno e' periodico. E il watchdog
scatta **una volta sola** per guasto, perche' la condizione e'
`== WATCHDOG_SOGLIA` invece di `>=` (`vesta/motore.py:486`): una telecamera
morta da tre giorni ha prodotto un solo messaggio, tre giorni fa.

Blackout notturno, il PC riparte ma si ferma alla schermata di accesso: VESTA
non parte. Sul telefono non arriva niente — ma non arrivava niente nemmeno nei
tre mesi prima, perche' senza fumo VESTA tace per definizione.

---

## Due interventi che il documento mette in cima e che non vanno fatti

### NMS cross-tile — "questo e' un bug", "la prima cosa da fare"

Il **fatto** e' vero: `RilevatoreATile.analizza()` concatena i box di tutti i
tile senza soppressione globale (`vesta/temporale.py:638-657`).

La **conseguenza** e' falsa. Il documento dice: "due box → il filtro di
persistenza conta 2 rilevazioni dove ce n'e' 1 → conferma prematura". Ma il
filtro di persistenza **non conta i box, conta i minuti**:

- `BufferTemporale._estrai` riduce la lista a un solo box con
  `max(rilevamenti, key=confidenza)` (`vesta/temporale.py:220`);
- `PipelineTemporale.passo` aggiunge **un** campione per minuto (riga 751);
- `FiltroPersistenza.valuta` parte da `[c for c in buffer.in_finestra(n) if
  c.positivo]` (riga 318) e raggruppa campioni.

Con K=3 servono comunque tre minuti distinti nella stessa cella. Nessuna
conferma prematura e' possibile per questa via.

Anche il rimedio proposto sarebbe inerte: `cv2.dnn.NMSBoxes` sopprime, non
fonde, e produrrebbe esattamente il box che `max()` gia' sceglie. Con finestra
640 e passo 480 la sovrapposizione e' di 160 px, quindi un pennacchio da 30-60
px — il bersaglio dichiarato del tiling — e' sempre contenuto **intero** in
almeno un tile: i duplicati sono copie, non frammenti.

**Difetto vero trovato mentre si verificava questo**: `analizza()` ritorna
l'oggetto di un solo tile, quindi `millisecondi` e' il tempo di quel tile
soltanto. Con il tiling acceso l'interfaccia mostra circa **un quindicesimo**
del costo reale del fotogramma (0,61 s misurati contro ~0,04 s mostrati).

### Allineamento ORB+RANSAC contro il vento

Il documento dice: "se la telecamera si e' mossa di 5 px per vento → **tutto**
e' cambiato → crescita, ancoraggio e salita sono falsi".

Misurato sulla catena vera:

| | punteggio B |
|---|---|
| ferma | 0,771 |
| spostata di 5 px | 0,701 |
| jitter casuale ±5 px ogni minuto | 0,577 – 0,793 |

La soglia di scarto e' 0,55: **l'allerta parte in tutti e tre i casi.** Una
traslazione di 5 px mette in maschera lo 0,27% dei pixel, perche' la maschera
pretende insieme calo di saturazione > 12 e variazione di luce > 8 su immagini
gia' sfocate, poi ripulite con un'apertura morfologica che cancella la frangia
sui bordi. E `crescita` confronta solo aree: e' invariante per traslazione.

In piu' uno spostamento costante si autoannulla dopo 4 minuti, quando anche il
fotogramma di riferimento e' post-spostamento.

Due ore di lavoro per difendersi da un problema che non si misura.

---

## Gia' fatto, contrariamente al documento

- **Cache miniature LRU** (`server.py:399-425`): c'e', con chiave
  `path+mtime+lato`, e le miniature escono con `Cache-Control: max-age=86400`.
- **RTSP su TCP**: `cv2.CAP_PROP_RTSP_TRANSPORT` **non esiste** in OpenCV.
  Il backend FFmpeg chiede gia' TCP interleaved come prima scelta (verificato
  contro un server RTSP finto: la prima SETUP e'
  `RTP/AVP/TCP;unicast;interleaved=0-1`).
- **CSS mobile**: due `@media` gia' presenti; a 375 px nessuna sovrapposizione
  su Vigilanza, Storico e Impostazioni. Residuo reale: le due tabelle della
  Guida escono di 44 px perche' non hanno il contenitore `.tabella-avvolgi`.
- **K=1 disarma il filtro / 50 falsi al giorno**: il minimo ammesso e' 2
  (`config.py:215`), imposto in tre punti indipendenti. E il conto del progetto
  e' 14 falsi/giorno all'1% di FP per fotogramma, non 50.
- **Messaggio Telegram "Modello A: 0.75"**: quella stringa non esiste. Il
  messaggio dice gia' postazione, ora, direzione con rosa dei venti, persistenza
  e l'istruzione di verificare prima di muovere la squadra.

## Smentito

- **Limite di banda per il nodo, 1,7 GB/giorno**: il modo a nodi e' stato
  rimosso; il codice sta in `_archivio/`. Nessun fotogramma parte a cadenza
  fissa. Restano due docstring stantie da correggere (`server.py:5`).

---

## Sulla FASE 0: i due criteri non stanno insieme

Il documento chiede "≥30 incendi, **≥100 ore di negativo**".

Ogni sequenza FIgLib comincia esattamente 40 minuti prima dell'ignizione
(verificato: gli scarti nei nomi vanno da `_-02400` a `_+02400`, in secondi).
Quei 40 minuti sono l'unico negativo disponibile, ed e' quello che
`allerte_premature` gia' conta.

**30 sequenze = 20 ore di negativo, non 100.** Per 100 ore servono circa 150
sequenze, cioe' ~9,6 GB di scarico. Non e' una scelta: e' la forma del
materiale. La baseline e' fatta su 30 sequenze (~1,9 GB) e le ore di negativo
sono dichiarate per quello che sono.

**Difetto trovato scaricando**: gli archivi FIgLib dal 2024 in poi annidano la
sequenza sotto `Data/HPWREN-FIgLib/HPWREN-FIgLib-Data/`. Lo scaricatore le
dichiarava mancanti — sei su trenta, tutte recenti, cioe' proprio quelle riprese
con le telecamere di adesso. Corretto in `strumenti/setup.py`.
