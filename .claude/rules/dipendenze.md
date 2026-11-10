---
paths:
  - ".github/**"
  - "requisiti*"
  - "vesta.py"
  - "strumenti/sviluppo.py"
---

# Dipendenze e CI

**La CI gira su `windows-latest` e su `ubuntu-latest`.** Il job Windows prova
quello che gira sulla postazione (`schtasks`, `pythonw`, `kernel32`,
`os.replace`) e il pacchetto compilato; il job Linux, con Python 3.11 come le
sessioni cloud, controlla il codice di uscita, che il crash di PySide6 6.12
rendeva diverso da zero dopo un conteggio tutto superato. Il job Windows esegue
anche `ruff --select E9,F63,F7,F82` e `compileall`: errori di sintassi e nomi non
definiti, non lo stile. In `setup-python` serve `cache-dependency-path`:
senza, l'azione cerca `requirements.txt` e il job fallisce.
Dependabot propone gli aggiornamenti di pip e delle azioni, PySide6 escluso dalla
6.12 in su: l'esclusione elenca anche `pyside6-essentials`, `pyside6-addons` e
`shiboken6`, che nel lock sono pacchetti separati.

**I job Windows installano il lock, quello Linux gli intervalli.**
`requisiti-windows.lock.txt` (Python 3.12, Windows, con gli hash) fissa le 37
librerie del pacchetto, PyInstaller compreso: due compilazioni dello stesso commit
non possono più contenere versioni diverse di onnxruntime o OpenCV.
`requisiti.txt` e `requisiti-compilazione.txt` restano gli intervalli scritti a
mano, con i commenti che motivano i limiti. Il job Linux installa invece le
versioni più recenti ammesse, di proposito: vede una libreria nuova prima che
entri nel lock. Lo stesso job esegue `pip-audit` sul lock, e può diventare rosso
senza modifiche al codice per una vulnerabilità appena pubblicata. Dopo una
modifica agli intervalli il lock si rigenera con il comando scritto nella sua
intestazione (`uv pip compile ... --upgrade`); una prova verifica che ogni
versione del lock rispetti gli intervalli. `vesta.py installa` e la sessione cloud
usano ancora `requisiti.txt`.

**PySide6 6.12.0 su Linux fa terminare le prove con un crash.** Nelle sessioni
cloud (Python 3.11) tutte le prove passano, poi l'interprete esce con "Fatal
Python error: bool_dealloc" (codice 134). Misurato il 01/11/2026: tre esecuzioni
pulite con la 6.11.3, il crash a ogni esecuzione con la 6.12.0. Su Windows la
CI con la 6.12.0 era verde (93 superate, uscita 0): `requisiti.txt` resta sotto
la 6.12 per avere la stessa versione ovunque. Chi alza il limite deve ripetere
le prove su Linux fino in fondo e guardare il codice di uscita, non solo il
conteggio. Un'uscita 134 con un errore di onnxruntime (`terminate called
without an active exception`) è un'altra cosa: un'inferenza ancora in corso alla
chiusura dell'interprete, su un computer carico. Una prova che avvia un
`Supervisore` con i pesi veri deve fermarlo con un'attesa lunga. Le altre librerie hanno un limite alla versione principale successiva.

**`opencv-python` e `opencv-python-headless` non possono coesistere**: forniscono
lo stesso modulo `cv2`. Il requisito è la variante headless, e
`vesta.py installa` disinstalla l'altra.

**`vesta.py sviluppo` parte prima di qualsiasi libreria.** `strumenti/sviluppo.py`
importa solo la libreria standard e `vesta.percorsi`, e una prova lo verifica. Sul
PC installa il lock con gli hash nella `.venv`, altrove `requisiti.txt`. Da quel
momento `vesta.py` e gli script delle skill, avviati con un altro Python, si
rilanciano con quello della `.venv` (`percorsi.rilancia_in_ambiente()`): chi scrive
`python vesta.py`, persona o Claude, userebbe il Python di sistema senza librerie.
`VESTA_AMBIENTE_ATTIVO` impedisce di rilanciarsi due volte. Il processo che
rilancia ignora Ctrl+C e aspetta: con `subprocess.call` il processo vero verrebbe
ucciso dopo un quarto di secondo, senza i suoi `finally` (`compila` lascerebbe
`_revisione_build.py`). `sviluppo` non si rilancia: una `.venv` di un altro Python
lo sostituirebbe, e il passo ambiente la rifiuta confrontando `pyvenv.cfg`. Il job
Windows della CI esegue `vesta.py sviluppo --senza-pesi` in una cartella pulita,
quindi un passo che si rompe per chi prepara il PC si rompe prima in CI.
