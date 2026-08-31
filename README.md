# 🔥 Project VESTA

**Rilevamento precoce di incendi boschivi da telecamera fissa.**

Un fotogramma al minuto · Verifica temporale su più minuti · Allerta su Telegram

---

## Cos'è

VESTA sorveglia il panorama da una telecamera fissa, riconosce colonne di fumo
con una rete neurale (YOLO/Pyronear) e avvisa su Telegram — ma solo dopo aver
verificato che il rilevamento persista nella stessa zona per più minuti,
eliminando i falsi allarmi che rendono inutile qualsiasi sistema di allerta.

Pensato per la squadra **VAB di C.M.**.

## Caratteristiche

| | |
|---|---|
| 🖥️ **Solo CPU** | ONNX Runtime, niente GPU. ~70 MB di dipendenze |
| ⏱️ **Budget enorme** | 0,20 s per fotogramma su i5-12400F — il 99,7% del minuto resta libero |
| 🧠 **Doppia verifica** | Rete neurale + analisi temporale (errori scorrelati) |
| 🎯 **Filtro di persistenza** | K rilevazioni su N minuti nella stessa zona (default: 3/10) |
| 🧭 **Azimut** | Ogni allerta riporta la direzione bussola della colonna |
| 📱 **Telegram** | Foto annotata + coordinate + direzione |
| 🪟 **App desktop** | Finestra nativa (Edge WebView2), nessun browser |
| 🌐 **Zero internet** | Nessuna CDN, nessuna risorsa esterna |

## Avvio rapido

```
doppio clic su VESTA.bat
```

```
  1. Avvia VESTA
  2. Installa o aggiorna
  3. Scarica i pesi
  4. Collauda (misura ritardo e falsi allarmi)
  5. Diagnostica: cosa c'è e cosa manca
  6. Prove automatiche
```

La prima volta: **2** → **1**. Da terminale: `python vesta.py <comando>`.

## Come decide

```
  dorme
    │
    ▼  allo scoccare del minuto
  cattura un fotogramma ─────────── watchdog se la telecamera tace
    │
    ▼
  Modello A — rete neurale (YOLO11s Pyronear), soglia bassa di proposito
    │
    ▼
  FILTRO DI PERSISTENZA — K rilevazioni su N minuti nella stessa zona
    │
    ▼
  Modello B — verifica temporale: cresce? sale? bordi morbidi?
    │
    ▼
  storico (sempre) → pausa admin → Telegram → cooldown
```

## Struttura

```
VESTA.bat                   menu a numeri, doppio clic
vesta.py                    instradatore sottocomandi
avvia.py                    avvia la sorveglianza
vesta/
  config.py                 configurazione persistente
  rilevatori.py             ONNX su CPU
  sorgenti.py               RTSP, USB, cartella, video, sintetica
  temporale.py              buffer, filtro di persistenza, Modello B
  motore.py                 ciclo, storico SQLite, evidenze
  notifiche.py              Telegram
  server.py                 API locale + interfaccia desktop
  web/                      interfaccia (nessuna risorsa da internet)
strumenti/
  setup.py                  verifica ambiente, scarica pesi
  collauda.py               ritardo di rilevazione e falsi allarmi
prove/
  test_vesta.py             prove automatiche
```

I dati, i pesi, lo storico e le evidenze vanno in `~/VESTA-dati`.

## Pesi

I pesi vengono da [Pyronear](https://pyronear.org) (Apache-2.0), addestrati su
fumo ripreso da torri di avvistamento — telecamera fissa, pennacchio lontano,
incendio nascente. Esattamente questo caso d'uso.

## Licenze

Codice VESTA: libero. Pesi Pyronear: Apache-2.0.
OpenCV: BSD. ONNX Runtime: MIT. FastAPI: MIT.
**Nessuna dipendenza copyleft.**

---

📖 Documentazione completa → [`LEGGIMI.md`](LEGGIMI.md)
