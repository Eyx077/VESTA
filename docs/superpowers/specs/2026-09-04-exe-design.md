# VESTA come programma Windows -- progetto

Data: 2026-09-04. Stato: approvato l'approccio, in attesa del piano di attuazione.

## Il problema

Oggi VESTA si installa: Python, `pip install -r requisiti.txt`, `vesta.py dati`.
Chi la deve accendere in sede non fa niente di tutto questo. Serve una cartella
che si copia e un programma che si apre.

Il risultato atteso e' `dist/VESTA/`, con `VESTA.exe` dentro, che parte su un PC
Windows dove non c'e' Python.

## Le decisioni gia' prese

| Cosa | Scelta | Perche' |
|---|---|---|
| Strumento | PyInstaller `--onedir` | hook ufficiali per PySide6, numpy, cv2 e onnxruntime; build in 1-2 minuti; il `.spec` e' Python leggibile |
| Formato | cartella, non file unico | il file unico si scompatta a ogni avvio ed e' quello che gli antivirus mettono in quarantena piu' spesso. Su un PC che sorveglia da solo, una quarantena e' un guasto silenzioso |
| Pesi | dentro il pacchetto | vedi "Il rischio che l'exe menta"; Apache-2.0, quindi ridistribuirli e' lecito |
| Comandi | `avvia`, `avvio`, `diagnostica` | gli altri sette servono a chi sviluppa |

Scartati: Nuitka (serve un compilatore C, build 10-20 minuti, `onnxruntime` poco
battuto, e gli errori arrivano dal linker invece che da un traceback) e Python
embeddable con lanciatore (evita tre trappole su quattro, ma spedisce una cartella
di sviluppo invece di un programma).

## Il rischio che l'exe menta

`rilevatori.py:264`: se i pesi non si trovano, VESTA non si ferma -- costruisce
`RilevatoreFinto()` e lo annuncia con un `print`. Da sorgente lo si legge nella
console. Congelata e avviata dal compito pianificato **non c'e' nessuna console**:
quel `print` va nel vuoto, e la finestra mostra una VESTA che sembra sorvegliare
e non sorveglia.

Due rimedi, entrambi nello scopo:

1. i pesi stanno dentro il pacchetto, quindi nel build congelato ci sono sempre;
2. `stato_operativo()` (`nativa/stato.py`) sa dire quando il rilevatore e' finto,
   e la fascia lo scrive invece di dire CALMO.

Il secondo vale a prescindere dall'exe: e' la stessa regola per cui
`stato_operativo()` controlla gia' `fermo_da` e `anteprima_ora`.

## Le quattro trappole del congelamento

Nessuna delle 43 prove attuali le vede: si manifestano solo dopo il congelamento.

| Dove | Cosa si rompe |
|---|---|
| `vesta/nativa/stile.py:13` | `CARTELLA_RISORSE = Path(__file__).parent / "risorse"` -- congelata quella cartella non esiste; l'interfaccia parte senza icona ne' frecce |
| `vesta/config.py:133` | `revisione()` legge `.git/HEAD`; senza `.git` restituisce `None`, e quel `None` finisce nella scatola nera -- che esiste per dire quale VESTA fosse |
| `strumenti/avvio_automatico.py:19` | cerca `pythonw.exe` accanto a `sys.executable`; congelata `sys.executable` **e' gia'** VESTA.exe |
| `vesta.py:142` | `subprocess.call([sys.executable, "-m", "pip", ...])` -- in un exe quel `-m` non esiste, quindi `installa` non puo' funzionare |

## Il progetto

### `vesta/percorsi.py` (nuovo)

Tre moduli calcolano percorsi da `Path(__file__)`. Un posto solo che sa la verita':

```
congelato()     -> bool          getattr(sys, "frozen", False)
risorsa(rel)    -> Path          _MEIPASS quando congelato, l'albero sorgente altrimenti
pesi_inclusi()  -> Path | None   best.onnx dentro il pacchetto, None da sorgente
```

Non dipende da niente di VESTA: si importa anche da `vesta.py` prima degli import
pesanti.

### Chi cambia

- `nativa/stile.py:13` -> `CARTELLA_RISORSE = risorsa("nativa/risorse")`.
- `config.py:133` -> `revisione()` prova per primo `vesta/_inciso.py` (generato
  dalla build, in `.gitignore`) e ricade su `.git` in sviluppo. Il ramo esistente,
  con `ref:` e `packed-refs`, non si tocca.
- `motore.py:708` `percorso_pesi_configurati()` guadagna un **ultimo** ramo:
  personali -> `~/VESTA-dati/pesi/` -> inclusi. L'ordine conta: chi rialleni la
  rete non deve ricompilare niente, e i pesi inclusi sono la rete di sicurezza.
- `avvio_automatico.py` -> ramo congelato: comando = l'exe stesso, argomenti =
  `avvia`, cartella = quella dell'exe. `prove/test_vesta.py:671` oggi pretende
  `pythonw.exe`/`python.exe`: va allargato.
- `vesta.py` `COMANDI` -> congelata si riduce a tre voci. Gli altri sette restano
  nell'elenco con la riga che dice perche' non ci sono, invece di far rispondere
  "Comando sconosciuto" a un comando che esiste.
- `nativa/stato.py` -> il rilevatore finto diventa uno stato visibile.

### `VESTA.spec` e `strumenti/impacchetta.py` (nuovi)

Lo script verifica i presupposti, incide la revisione, chiama PyInstaller.

`.gitignore` contiene `*.onnx`: **i pesi non sono nel repository e non possono
esserci**. La macchina che compila deve averli gia' presi con `vesta.py dati`;
lo script lo verifica prima di partire, invece di produrre un pacchetto vuoto in
silenzio.

Il taglio grosso e' Qt: sono installati 663 MB di PySide6, ma VESTA importa solo
`QtCore`, `QtGui`, `QtWidgets`. Si escludono WebEngine, Quick, 3D, Charts,
Multimedia, e `tkinter`, `torch`, `matplotlib` che entrano di rimbalzo.

Stima della cartella finita: **200-260 MB**, `best.onnx` (38,5 MB) compreso.

## Come si verifica

`python vesta.py prove` copre i passi che toccano il sorgente. Riferimento
attuale: `43 superate, 0 fallite, 1 saltate`. Prove nuove:

- `percorsi.risorsa()` restituisce un percorso esistente da sorgente, e legge
  `_MEIPASS` quando c'e';
- `revisione()` preferisce la revisione incisa quando esiste;
- `percorso_pesi_configurati()` sceglie i pesi inclusi **solo** dopo gli altri due;
- l'avvio automatico accetta anche un eseguibile congelato;
- lo stato dice che il rilevatore e' finto quando lo e'.

Le trappole del congelamento, pero', **nessuna prova sul sorgente le vede**. Un
secondo job su `windows-latest` compila e lancia:

```
dist\VESTA\VESTA.exe diagnostica
```

e verifica che la risposta contenga la revisione incisa e i pesi trovati. Costa
il download dei pesi (~38 MB, in cache) e qualche minuto. E' l'unico modo di
accorgersi che la build e' morta senza aprirla a mano.

## Fuori scopo

- **Firma del codice.** Senza certificato, SmartScreen avvisa al primo avvio su
  ogni macchina nuova. Un certificato si compra; e' una decisione separata.
- **Installatore** (Inno Setup) al posto dello ZIP.
- **Aggiornamento automatico.**
