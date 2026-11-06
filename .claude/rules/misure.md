---
paths:
  - "strumenti/benchmark.py"
  - "strumenti/collauda.py"
  - "strumenti/cache_rilevatore.py"
  - "strumenti/statistica.py"
  - "misure/**"
  - "docs/MISURE.md"
  - ".claude/skills/misura-benchmark/**"
---

# Misure e benchmark

**Il benchmark scrive il CSV riga per riga.** Un'esecuzione sulle 30 sequenze
dura ore, e la vecchia scrittura a fine esecuzione ha già fatto perdere due ore
di calcolo per una sessione interrotta. `ScrittoreCsvIncrementale` apre il file
all'avvio e chiama `flush()` dopo ogni sequenza. Le colonne `scartati_fermo` e
`scartati_verifica` indicano quale filtro ha causato un peggioramento,
`_immobile` o la verifica temporale, senza dover riprodurre la sequenza.

**Il file dei parametri deve corrispondere a quello che la riproduzione
applica.** `riproduci()` (`strumenti/collauda.py`) costruiva la pipeline senza
`scadenza_verifica`, mentre `<nome>.parametri.json` lo dichiarava: `--imposta
scadenza_verifica=...` non aveva effetto e la misura diceva il falso. Una prova
legge il sorgente di `riproduci()` e pretende che ogni chiave di
`PARAMETRI_MISURA` compaia, tolte quelle che riguardano il rilevatore.

**Le uscite del rilevatore si registrano una volta sola.** Un benchmark sulle 30
sequenze dura circa due ore, e quasi tutto è inferenza ONNX ripetuta sugli stessi
fotogrammi: le due misure di `modo_verifica` hanno pagato 115 minuti ciascuna per
uscite del rilevatore identiche. `benchmark --registra-rilevatore` le salva in
`cache-rilevatore` nella cartella dati, `--da-cache` riproduce la sola pipeline. Misurato
il 17/09/2026 sulle 30 sequenze: **149,2 minuti registrando, 2,1 riproducendo**,
CSV identici colonna per colonna e coincidenti con la baseline di allora, con i
tasselli (oggi `misure/tasselli_30.csv`), 752 KB di registrazione. I due minuti che restano sono la decodifica dei JPEG più la
pipeline temporale, che la cache non tocca: chi si aspetta i venti secondi di uno
script che teneva in memoria anche i buffer sta confrontando due cose diverse.
`strumenti/cache_rilevatore.py` salva accanto alla registrazione l'impronta dei
parametri che determinano quelle uscite (risoluzione, soglie del rilevatore,
tasselli, sha256 dei pesi) e rifiuta la riproduzione se non coincide, dicendo
quale valore è cambiato. **`soglia_rilevamento` e `larghezza_analisi` restano
fuori dall'impronta di proposito**: la prima la applica `PipelineTemporale` ed è
il parametro che si prova più spesso, la seconda dipende dalla RAM del computer e
renderebbe la registrazione inutilizzabile altrove. L'impronta non è
`PARAMETRI_MISURA`: quella dice cosa rende confrontabili due CSV, questa cosa
rende riusabile una registrazione. Un fotogramma assente dalla registrazione è un
errore, non un fotogramma saltato, perché una registrazione interrotta darebbe
una misura diversa senza dirlo. `--registra-rilevatore` rilegge le sequenze già
registrate, quindi una registrazione interrotta riparte da quelle mancanti: le
due ore e mezza superano la durata di un processo nella sessione cloud. Ogni
sequenza si scrive con `os.replace`, perché un file troncato verrebbe scambiato
per una sequenza completa. Quattro prove lo verificano.

**Una misura senza i suoi parametri non è confrontabile.** Il benchmark usa la
`config.json` del computer, non i valori predefiniti: due CSV con ritardi
diversi possono venire dallo stesso codice con una K diversa. Per questo
`ScrittoreCsvIncrementale` salva accanto al CSV un `<nome>.parametri.json`, e
`--confronta` avvisa quando la baseline usava parametri diversi. Un parametro
nato dopo una misura non compare nel suo file: `PARAMETRI_AGGIUNTI`
(`strumenti/benchmark.py`) dice con quale valore va letto, cioè il comportamento
di prima, e chi aggiunge un parametro al file deve aggiungerlo lì. Chi rigenera
`misure/baseline_30.csv` deve usare `--predefinita`, altrimenti i valori in
apertura del README descrivono una configurazione diversa da quella
predefinita.

**`larghezza_analisi_consigliata()` dipende dalla RAM**, quindi `--predefinita`
misura diversamente su computer diversi: `parametri()` del benchmark registra la
larghezza effettiva. `APERTURA_MASCHERA` a 5 costa tre incendi a 640 px.

**Le colonne `scartati_*` del CSV contano anche i minuti prima
dell'ignizione**: per capire dove si ferma un incendio si riproduce la
sequenza.
