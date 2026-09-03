# VESTA

Contesto, numeri misurati e scelte di progetto: `README.md`.
Qui c'è solo quello che serve per lavorarci dentro.

## Lingua

**Tutto in italiano**: risposte, commenti, docstring, testo a schermo,
messaggi di commit.

## Comandi

```bash
python vesta.py prove             # la suite -- secondi
python vesta.py prove --lento     # aggiunge la catena su un incendio vero -- minuti
python vesta.py diagnostica       # cosa c'è sulla macchina e cosa manca
python strumenti/anteprima_ui.py  # rende le pagine Qt in PNG senza aprire finestre
```

Niente pytest, niente lint, niente typecheck. `prove/test_vesta.py` è una
suite scritta a mano con un decoratore `@prova`, e **le prove girano al
momento dell'import**. Sono l'unica verifica che conta: mai dichiarare fatto
senza il loro output vero.

## Dipendenze

`pip install -r requisiti.txt`. Niente PyTorch, niente ultralytics: solo
`onnxruntime`. **`opencv-python` e `opencv-python-headless` non possono
convivere** — forniscono lo stesso modulo `cv2`.

## Dove stanno le cose

| | |
|---|---|
| motore, pipeline, rilevatori | `vesta/` |
| interfaccia PySide6 | `vesta/nativa/` |
| strumenti da riga di comando | `strumenti/` |
| dati di esercizio | `~/VESTA-dati/` — **mai** nel repository |

`~/VESTA-dati` contiene `config.json` (token Telegram, password RTSP),
`vesta.db`, `evidenze/` e i pesi. Non committarla, non stamparne il contenuto.

## Trappole

**Spazi di coordinate.** Dentro `PipelineTemporale` le bbox vivono nello
spazio del buffer ridotto (`lato_analisi`, 960 px): lì lavorano `cella_di`,
la maschera e il filtro di persistenza. `_esito` le riporta allo spazio del
fotogramma pieno prima di restituirle, perché fuori le usa solo chi disegna.
Confondere i due spazi disegna il riquadro al 47% della posizione vera — è
successo, ed è la stessa bbox che finisce nella foto su Telegram.
Coperto da `_bbox_coordinate` in `prove/test_vesta.py`.

**Segreti nei log.** `maschera_credenziali_ovunque` (`vesta/config.py`)
esiste perché password RTSP e token Telegram non compaiano mai in una riga
di registro. Ogni percorso nuovo che stampa una sorgente o una risposta ci
deve passare. Due prove lo verificano.

**Il motore non deve poter mentire.** Se il ciclo si pianta, la fascia di
stato non deve continuare a dire CALMO: `stato_operativo` guarda `fermo_da`
apposta. Ogni nuovo stato "va tutto bene" va scritto sapendo che qualcuno lo
leggerà alle 3 di notte per decidere se uscire.

**File .bat.** `VESTA.bat` vuole fine riga CRLF e solo ASCII. Con LF `cmd`
spezza i blocchi fra parentesi; con gli accenti li taglia a metà.

**Qt e sandbox.** Tutto ciò che apre Qt (`anteprima_ui.py`, `vesta.py avvia`)
va lanciato con la sandbox disattivata, altrimenti il processo grafico viene
ucciso senza spiegazioni.
