# VESTA come programma Windows: progetto

Data: 2026-09-04. Stato: approccio approvato, piano di attuazione da scrivere.

## Problema

Oggi VESTA richiede un'installazione da sorgente: Python,
`pip install -r requisiti.txt`, `vesta.py scarica`. Chi la avvia in sede non
esegue questi passaggi: serve una cartella da copiare e un programma da aprire.

Risultato atteso: `dist/VESTA/`, con `VESTA.exe`, che si avvia su un computer
Windows senza Python.

## Decisioni

| Tema | Scelta | Motivo |
|---|---|---|
| Strumento | PyInstaller `--onedir` | hook ufficiali per PySide6, numpy, cv2 e onnxruntime; build in 1-2 minuti; il `.spec` è codice Python leggibile |
| Formato | cartella, non file unico | il file unico si estrae a ogni avvio e gli antivirus lo mettono in quarantena più spesso. Su un computer che sorveglia senza operatore, una quarantena ferma la sorveglianza senza segnalarlo |
| Pesi | inclusi nel pacchetto | vedi "Rilevatore simulato nel programma compilato"; licenza Apache-2.0, ridistribuzione consentita |
| Comandi | `avvia`, `avvio-automatico`, `diagnostica` | gli altri sette servono solo allo sviluppo |

Scartati: Nuitka (richiede un compilatore C, build di 10-20 minuti, supporto a
`onnxruntime` poco collaudato, errori dal linker invece che da un traceback) e
Python embeddable con un lanciatore (evita tre problemi su quattro, ma
distribuisce una cartella di sviluppo invece di un programma).

## Rilevatore simulato nel programma compilato

Se i pesi mancano, `costruisci_rilevatore()` (`rilevatori.py`) non interrompe
VESTA: crea un `RilevatoreSimulato()` e lo segnala con un `print`. Da sorgente
il messaggio compare nella console. Nel programma compilato, avviato
dall'attività pianificata, **non esiste una console**: il messaggio si perde e
la finestra mostra una VESTA apparentemente attiva che non sorveglia.

Due rimedi, entrambi nel perimetro del progetto:

1. i pesi sono inclusi nel pacchetto, quindi il programma compilato li trova
   sempre;
2. `stato_operativo()` (`nativa/stato.py`) riconosce il rilevatore simulato e la
   barra di stato lo segnala invece di mostrare NORMALE.

Il secondo rimedio vale anche da sorgente: segue la stessa regola per cui
`stato_operativo()` controlla già `secondi_senza_ciclo` e `anteprima_ora`.

## Problemi specifici del programma compilato

Nessuna delle 43 prove attuali li rileva: emergono solo dopo la compilazione.

| Posizione | Problema |
|---|---|
| `vesta/nativa/stile.py`, `CARTELLA_RISORSE` | `Path(__file__).parent / "risorse"` non esiste nel programma compilato; l'interfaccia parte senza icona né frecce |
| `vesta/config.py`, `revisione()` | legge `.git/HEAD`; senza `.git` restituisce `None`, e la cronologia dello sviluppo non può indicare quale versione ha prodotto un evento |
| `strumenti/avvio_automatico.py` | cerca `pythonw.exe` accanto a `sys.executable`; nel programma compilato `sys.executable` **è** VESTA.exe |
| `vesta.py`, `_installa` | `subprocess.call([sys.executable, "-m", "pip", ...])`: in un eseguibile `-m` non esiste, quindi `installa` non può funzionare |

## Progetto

### `vesta/percorsi.py` (nuovo)

Tre moduli calcolano percorsi a partire da `Path(__file__)`. Un modulo unico li
centralizza:

```
compilato()     -> bool          getattr(sys, "frozen", False)
risorsa(rel)    -> Path          _MEIPASS nel programma compilato, l'albero sorgente altrimenti
pesi_inclusi()  -> Path | None   best.onnx nel pacchetto, None da sorgente
```

Non dipende da altri moduli di VESTA: `vesta.py` lo può importare prima degli
import pesanti.

### Modifiche

- `nativa/stile.py`: `CARTELLA_RISORSE = risorsa("nativa/risorse")`.
- `config.py`: `revisione()` legge prima `vesta/_revisione_build.py` (generato
  dalla build, in `.gitignore`) e in sviluppo usa `.git`. Il ramo esistente, con
  `ref:` e `packed-refs`, resta invariato.
- `percorso_pesi_configurati()` aggiunge un **ultimo** ramo: pesi
  personalizzati, poi `~/VESTA-dati/pesi/`, poi pesi inclusi. L'ordine è
  importante: chi riaddestra il modello non deve ricompilare, e i pesi inclusi
  servono solo come ultima alternativa.
- `avvio_automatico.py`: nel programma compilato il comando è l'eseguibile
  stesso, gli argomenti sono `avvia` e la cartella è quella dell'eseguibile. La
  prova esistente in `prove/test_vesta.py` richiede `pythonw.exe`/`python.exe`
  e va estesa.
- `vesta.py`, `COMANDI`: nel programma compilato l'elenco si riduce a tre voci.
  Gli altri sette comandi restano elencati con il motivo dell'assenza, invece di
  rispondere "Comando sconosciuto" a un comando esistente.
- `nativa/stato.py`: il rilevatore simulato diventa uno stato visibile.

### `VESTA.spec` e `strumenti/compila.py` (nuovi)

Lo script verifica i prerequisiti, scrive la revisione e avvia PyInstaller.

`.gitignore` contiene `*.onnx`: **i pesi non sono nel repository e non possono
esserci**. Il computer che compila deve averli scaricati con `vesta.py scarica`;
lo script lo verifica prima di iniziare, invece di produrre un pacchetto senza
modello.

La riduzione principale riguarda Qt: PySide6 installato occupa 663 MB, ma VESTA
importa solo `QtCore`, `QtGui` e `QtWidgets`. Si escludono WebEngine, Quick, 3D,
Charts, Multimedia, e `tkinter`, `torch`, `matplotlib`, che entrerebbero come
dipendenze indirette.

Dimensione stimata della cartella: **200-260 MB**, `best.onnx` (38,5 MB)
compreso.

## Verifica

`python vesta.py prove` copre le modifiche al sorgente. Riferimento attuale:
`43 superate, 0 fallite, 1 saltate`. Nuove prove:

- `percorsi.risorsa()` restituisce un percorso esistente da sorgente e legge
  `_MEIPASS` quando è presente;
- `revisione()` preferisce la revisione scritta dalla build quando esiste;
- `percorso_pesi_configurati()` sceglie i pesi inclusi **solo** dopo gli altri
  due;
- l'avvio automatico accetta anche un eseguibile compilato;
- lo stato segnala il rilevatore simulato.

**Le prove sul sorgente non rilevano i problemi del programma compilato.** Un
secondo job su `windows-latest` compila ed esegue:

```
dist\VESTA\VESTA.exe diagnostica
```

e verifica che la risposta contenga la revisione scritta dalla build e i pesi.
Richiede il download dei pesi (circa 38 MB, in cache) e qualche minuto, ed è
l'unico controllo che rileva una build difettosa senza avviarla manualmente.

## Fuori dal perimetro

- **Firma del codice.** Senza certificato SmartScreen mostra un avviso al primo
  avvio su ogni computer. Il certificato è a pagamento: decisione separata.
- **Programma di installazione** (Inno Setup) al posto dello ZIP.
- **Aggiornamento automatico.**
