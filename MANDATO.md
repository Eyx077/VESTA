# Project VESTA — Analisi Esterna Completa e Piano Operativo

**Analista esterno** · 1 settembre 2026
**Materiale esaminato**: scatola nera (1.130 azioni, 22 richieste, 46h), codice sorgente (29 file, ~5.600 righe), stato dell'arte del settore (PyroNear, ALERTCalifornia, SmokeyNet, FIgLib)

---

# Parte 1 — Dove siamo

## In una frase

Un progetto di rilevamento incendi boschivi da telecamera fissa, nato su Linux e portato su Windows in 2 giorni intensi (30/08–01/09), passato da "non si installa nemmeno" a "vede incendi veri e misura quanto ci mette". Il lavoro è stato fatto quasi interamente da un singolo agente AI (Claude) guidato da Tommaso.

## I numeri della sessione

| Metrica | Valore |
|---|---|
| Durata totale | ~46 ore (30/08 15:50 → 01/09 13:53) |
| Richieste dell'utente | 22 |
| Azioni eseguite | 1.130 |
| Comandi falliti | ~64 (~5,7%) |
| File toccati | ~50+ unici |
| Prove automatiche | da 9/9 → fino a 22/22 |
| Commit Git | almeno 4 |

## I numeri di rilevazione

Su **3 sequenze FIgLib** (incendi veri, telecamera fissa, 1 frame/min):

| Sequenza | Ritardo | Allerte premature |
|---|---:|---:|
| `20160604_FIRE_rm-n-mobo-c` | 2 min | 0 |
| `20170520_FIRE_lp-s-iqeye` | 4 min | 0 |
| `20190610_FIRE_bh-w-mobo-c` | 11 min | 0 |
| **Media** | **5,7 min** | **0 su 120 min negativi** |

Riferimento: SmokeyNet 3,12 min. **VESTA è più lenta, e va detto.** In cambio, zero falsi allarmi — che è la cosa che decide se il sistema resta acceso o viene spento dopo una settimana.

## Dove si trova il progetto, sulla mappa

```
[Idea] → [Prototipo] → [Funziona su dati veri] → [Funziona dal vivo] → [Produzione]
                              ▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲
                                  SEI QUI
```

## Cosa sta andando bene

- **Il cuore tecnico funziona**: soglia bassa + conferma temporale K=3/N=10 + Model B fisico. È lo standard del settore.
- **Architettura pragmatica**: due profili hardware, tutto locale, niente cloud, niente Electron, funziona offline.
- **Engineering operativo maturo**: potatura disco, riavvio automatico, log rotanti, password mascherate, protezione POST da LAN.
- **Documentazione reale**: SITREP, LEGGIMI, TELECAMERA.md, Guida dentro l'app, Dossier per il consiglio.

## Rischi reali

- **Mai testato con telecamera reale** — solo sequenze registrate
- **Dipendenza da singolo agente AI** — tutto scritto da Claude, nessun review umano del codice
- **Solo 3 sequenze e 2 ore di negativo** — base statistica insufficiente
- **6 difetti nel codice** non visibili nei test attuali (dettagli sotto)

---

# Parte 2 — I 5 Specialisti

---

## 🧠 1. Ingegnere Computer Vision / ML

*"Il modello è la parte più facile. Il problema vero è cosa succede fra un frame e l'altro."*

### Cosa avete fatto bene

**La filosofia è corretta.** Soglia singolo frame bassa (conf 0.20), conferma temporale K=3/N=10, Model B fisico non correlato alla CNN. È esattamente come ragionano SmokeyNet, ALERTCalifornia, PyroNear.

**Il tiling dell'orizzonte è necessario** e ben fatto. Un pennacchio a 10 km occupa 40 px su 1080p. Senza tiling, dopo il resize a 640 diventano 15 px → invisibile.

### Problemi trovati

**1. NMS cross-tile mancante — questo è un bug.**
`RilevatoreATile.analizza()` raccoglie i box da tile sovrapposti (overlap 25%) ma non esegue un NMS globale. Un pennacchio largo attraversa due tile → due box → il filtro di persistenza conta 2 rilevazioni dove ce n'è 1 → **conferma prematura**.

> [!WARNING]
> Basta aggiungere `cv2.dnn.NMSBoxes()` dopo il ciclo dei tile. È la prima cosa da fare.

**2. I pesi del Model B non sono calibrati.**

```
crescita: 0.28 | ancoraggio: 0.26 | salita: 0.14 | morbidezza: 0.12 | specificità: 0.20
```

Scelti a intuizione, non con ottimizzazione. Su 315 sequenze FIgLib si può fare grid search. `collauda --griglia` esiste ma cerca solo K e soglia_b — dovrebbe cercare anche questi pesi.

**3. Nessun allineamento frame prima del Model B.**
`VerificatoreTemporale.verifica()` confronta pixel per pixel il frame corrente con quello di 4 minuti fa. Se la telecamera si è mossa di 5 px per vento → **tutto** è cambiato → crescita, ancoraggio, salita sono falsi. Servono 20 righe di ORB + RANSAC + `warpAffine`. Costo: ~20 ms.

**4. PyroNear ha un `temporal-model` che VESTA non usa.**
Rete che analizza sequenze di crop con DINOv2 + transformer. Apache-2.0, ~160 MB. Non sostituisce Model B — lo affianca come terzo livello. Potrebbe portare il ritardo da 5,7 a 3-4 minuti.

**5. Solo 3 sequenze su 315 disponibili.** La media di 5,7 min ha una varianza enorme (2, 4, 11). Serve un benchmark serio.

### Interventi

| # | Intervento | Sforzo | Impatto |
|---|---|---|---|
| 1 | NMS cross-tile | 30 min | Elimina duplicati |
| 2 | Benchmark ≥30 sequenze FIgLib | 2h | Numeri veri |
| 3 | Grid search pesi Model B | 4h | Ottimizzazione su dati |
| 4 | Allineamento frame ORB+RANSAC | 2h | Robustezza al vento |
| 5 | Integrazione temporal-model PyroNear | 1 giorno | Riduzione ritardo |

---

## ⚙️ 2. Ingegnere Sistemi Embedded

*"Non mi interessa se funziona oggi. Mi interessa se funziona fra 6 mesi, alle 3 di notte."*

### Cosa avete fatto bene

**Ciclo single-thread per scelta, non per ignoranza.** Zero race condition sui file. Su un sistema 24/7 a 1 frame/min, la semplicità è la forma più alta di affidabilità.

**Open/close RTSP per ciclo**: elimina il lag del buffer e i leak di memoria.

**Potatura ben pensata**: allerte mai cancellate, diagnostica dopo 60 giorni, gira sullo stesso thread del motore.

### Problemi trovati

**1. Il blocco silenzioso è peggio del crash.** Il crash viene recuperato dal Task Scheduler. Ma se `cv2.VideoCapture` non rilascia il socket, dopo N cicli la telecamera non risponde più. **Serve un watchdog esterno** che chiama `/api/salute`.

**2. `istantanea()` non è thread-safe.** Il thread FastAPI la chiama mentre il thread motore aggiorna `self.stato` senza lock. Fix: `with self._lucchetto:`.

**3. Telegram sincrono = 60 secondi di blocco potenziale.**
```
Ciclo normale:    cattura 2s + inferenza 1s + telegram 0.5s = 3.6s → dorme 56s
Telegram lento:   cattura 2s + inferenza 1s + telegram 60s  = 63s → SALTA CICLO
```

**4. Nessun monitoraggio memoria.** Python + OpenCV + ONNX su Windows con RTSP è noto per leak di handle. Log giornaliero di `process.memory_info().rss` basta.

### Interventi

| # | Intervento | Sforzo | Impatto |
|---|---|---|---|
| 1 | Watchdog esterno | 2h | Previene morte silenziosa |
| 2 | Telegram asincrono (queue + worker) | 2h | Elimina blocco motore |
| 3 | Lock su `istantanea()` | 15 min | Correttezza |
| 4 | Log memoria giornaliero | 30 min | Diagnosi leak |

---

## 📡 3. Tecnico Telecomunicazioni / Networking

*"Il codice più bello del mondo è inutile se il pacchetto non arriva."*

### Cosa avete fatto bene

**Architettura nodo→centrale corretta.** **Interfaccia su 127.0.0.1 senza risorse esterne** — perfetto per sedi con connessione instabile.

### Problemi trovati

**1. HTTP in chiaro, chiave opzionale.** Di fabbrica non c'è chiave → tutto è aperto sulla rete WiFi della sede.

> [!IMPORTANT]
> Chiave obbligatoria al primo avvio. Se il nodo è fuori LAN: HTTPS self-signed.

**2. RTSP su WiFi è fragile.** Pacchetti UDP senza retransmission. **Cavo Ethernet sempre. Se impossibile, RTSP su TCP** (`cv2.CAP_PROP_RTSP_TRANSPORT`).

**3. Se internet cade, le allerte si perdono.** **Serve una coda SQLite**: se l'invio fallisce, il messaggio resta in coda e viene riprovato.

**4. Nessun limite di banda per il nodo.** JPEG 4K = 800 KB/frame → 1,7 GB/giorno su 4G.

### Interventi

| # | Intervento | Sforzo | Impatto |
|---|---|---|---|
| 1 | Chiave obbligatoria al primo avvio | 1h | Sicurezza |
| 2 | Coda Telegram persistente | 3h | Zero allerte perse |
| 3 | RTSP su TCP come opzione | 30 min | Stabilità WiFi |
| 4 | Documentare "cavo Ethernet, sempre" | 15 min | Prevenzione |

---

## 🎨 4. UX Designer

*"Il volontario ha 55 anni, è in officina, e il telefono suona. Ha 3 secondi per capire se deve mollare tutto."*

### Cosa avete fatto bene

**Stato a una parola: perfetto.** CALMO / ALLERTA / GUASTO / FERMO. **Guida offline dentro l'app.**

### Problemi trovati

**1. Messaggio Telegram troppo tecnico.** "Modello A: 0.75" non dice niente al volontario. Deve diventare:
```
🔥 FUMO RILEVATO — C.M.
ore 14:32 — guarda verso EST
Visto 3 volte in 5 minuti.
Apri VESTA per la foto: http://IP:8321
```

**2. Impostazioni troppo esposte.** K=1 disarma il filtro → 50 falsi/giorno. **Due livelli**: base e avanzate nascoste.

**3. Nessuna vista mobile.** Su 6 pollici tutto si sovrappone. **30 righe di CSS responsive.**

**4. Demo da terminale.** Non convince un non-tecnico. **Bottone "Demo" nell'interfaccia** con banner e countdown.

### Interventi

| # | Intervento | Sforzo | Impatto |
|---|---|---|---|
| 1 | Messaggio Telegram semplice | 1h | Comprensione |
| 2 | Impostazioni a due livelli | 2h | Prevenzione errori |
| 3 | CSS responsive | 1h | Mobile |
| 4 | Bottone Demo | 3h | Riunione consiglio |

---

## 🖥️ 5. Sistemista / DevOps

*"Se non si installa in 5 minuti, non si installa mai."*

### Cosa avete fatto bene

**`VESTA.bat` menu numerato.** **Task Scheduler con RestartOnFailure.** **Import lazy.**

### Problemi trovati

**1. Nessun aggiornamento.** Serve voce "Aggiorna" in VESTA.bat (`git pull` + `vesta.py installa`).

**2. Nessun monitoraggio remoto.** Heartbeat Telegram giornaliero.

**3. `config.json` senza backup.** Salvare `.bak` prima di sovrascrivere — 3 righe.

**4. Log non accessibili da remoto.** Endpoint `GET /api/log?righe=100`.

**5. Nessun CI.** GitHub Action con `python -m prove.test_vesta` su ogni push.

### Interventi

| # | Intervento | Sforzo | Impatto |
|---|---|---|---|
| 1 | Voce "Aggiorna" in VESTA.bat | 1h | Update remoto |
| 2 | Backup config.json | 15 min | Rollback |
| 3 | Endpoint `/api/log` | 1h | Diagnosi |
| 4 | GitHub Action CI | 30 min | Anti-regressione |
| 5 | Versione nella UI | 30 min | Tracciabilità |

---

# Parte 3 — Matrice di convergenza

| Intervento | CV/ML | Sistemi | Telecom | UX | DevOps |
|---|:---:|:---:|:---:|:---:|:---:|
| **Benchmark FIgLib massivo** | ★★★ | | | | |
| **NMS cross-tile** | ★★★ | | | | |
| **Telegram asincrono + coda** | | ★★★ | ★★★ | | |
| **Heartbeat giornaliero** | | ★★★ | | | ★★★ |
| **Messaggio Telegram semplice** | | | | ★★★ | |
| **Allineamento frame (ORB)** | ★★★ | | | | |
| **CSS mobile** | | | | ★★★ | |
| **Impostazioni a 2 livelli** | | | | ★★★ | |
| **Config.json backup** | | | | | ★★★ |
| **GitHub Action CI** | | | | | ★★★ |
| **Effemeridi solari** | ★★★ | | | | |
| **Demo da interfaccia** | | | | ★★★ | |

### Le 5 cose su cui tutti sono d'accordo

1. **Misurare prima, cambiare dopo** — benchmark FIgLib completo
2. **Il telefono che suona deve essere chiaro** — messaggio semplice + coda persistente
3. **Sapere che è vivo** — heartbeat giornaliero
4. **Non rompersi col vento** — allineamento frame
5. **Non rompersi per errore umano** — impostazioni protette + backup config

---

# Parte 4 — Piano di esecuzione

## Regole inviolabili

1. Profilo leggero = solo ONNX Runtime, mai torch
2. Niente Electron — interfaccia FastAPI locale
3. `vesta/web/` non carica nulla da internet
4. Niente burst di frame ravvicinati
5. Soglia singolo frame bassa (0.20-0.30) — decide il filtro temporale
6. Solo pesi Pyronear (Apache-2.0), mai FLAME
7. Lo storico registra sempre
8. File `.bat`: CRLF e solo ASCII
9. Import pesanti nei sottocomandi, mai in cima
10. **Ogni modifica → `vesta.py prove` + benchmark — se i numeri peggiorano, annulla**

---

### FASE 0 — Benchmark (NON toccare il codice)

```bash
python vesta.py dati --figlib
```

Creare `strumenti/benchmark_completo.py` → tabella CSV con tutte le sequenze → salvare come baseline.

**Criterio**: ≥30 incendi, ≥100 ore di negativo. Tasso falsi allarmi registrato.

---

### FASE 1 — Correzione dei 6 difetti

| # | Fix | File |
|---|---|---|
| 1.1 | NMS cross-tile | `temporale.py` |
| 1.2 | Telegram asincrono + coda persistente | `notifiche.py` + SQLite |
| 1.3 | Rate-limit `scartato_da_B` (1 ogni 10) | `motore.py` |
| 1.4 | Lock su `istantanea()` | `motore.py` |
| 1.5 | Cache miniature LRU | `server.py` |
| 1.6 | Backup config.json.bak | `config.py` |

**Dopo ogni fix**: prove 22/22 + benchmark ≥ baseline.

---

### FASE 2 — Le 4 difese mancanti

| # | Difesa | File |
|---|---|---|
| 2.1 | Heartbeat giornaliero Telegram | `motore.py` |
| 2.2 | Messaggio Telegram semplificato | `notifiche.py` |
| 2.3 | Effemeridi solari (anti-controluce) | nuovo `vesta/effemeridi.py` |
| 2.4 | Allineamento frame ORB+RANSAC | `temporale.py` |

**Dopo la Fase 2**: falsi allarmi ≤ baseline, ritardo ≤ baseline + 1 min.

---

### FASE 3 — UI e DevOps

| Intervento | Sforzo |
|---|---|
| CSS responsive mobile | 1h |
| Impostazioni a 2 livelli | 2h |
| Bottone Demo nell'interfaccia | 3h |
| Voce "Aggiorna" in VESTA.bat | 1h |
| Versione nella UI | 30min |
| Endpoint `/api/log` | 1h |
| GitHub Action CI | 30min |
| Editor maschere statiche | 4h |

---

## Criteri di successo

| Metrica | Baseline | Obiettivo |
|---|---|---|
| Sequenze testate | ≥30 | ≥30 |
| Ritardo medio | da misurare | ≤ 6 min |
| Falsi allarmi / telecamera-giorno | da misurare | **< 1** |
| Prove automatiche | 22/22 | ≥ 26/26 |
| Heartbeat Telegram | no | sì |
| Allerte perse per caduta rete | possibile | 0 |

---

# Parte 5 — Mandato per la prossima sessione

> Incolla da qui in poi come primo messaggio, aperto su `C:\Users\Tommaso Pieri\Desktop\VESTA`.

Lavori su **Project VESTA**: rilevamento precoce incendi boschivi da telecamera fissa, per la squadra VAB di C.M.. Leggi `LEGGIMI.md` e `SITREP.md` prima di toccare qualsiasi cosa. Rispondi in italiano. Progetto sotto git (`master`).

**Compito**: eseguire il piano in `MANDATO.md`, nell'ordine indicato. Fase 0 prima di tutto — non toccare il codice finché non hai la baseline.

```
Python        3.12.10 (C:\Users\Tommaso Pieri\AppData\Local\Programs\Python\Python312)
Pesi          C:\Users\Tommaso Pieri\VESTA-dati\pesi\rapid-raccoon\onnx_cpu.tar.gz
FIgLib        C:\Users\Tommaso Pieri\VESTA-dati\figlib\
Database      C:\Users\Tommaso Pieri\VESTA-dati\vesta.db
CPU budget    0,20s (raw) — 0,61s (tiled 720p) — 5,0s (tiled 4K) su 60s disponibili
```

---

*Documento prodotto da analisi esterna indipendente basata su: scatola nera completa (1.130 azioni), analisi statica di tutti i sorgenti, confronto con stato dell'arte (PyroNear, ALERTCalifornia 1.200+ cam, SmokeyNet, FIgLib 315 sequenze).*
