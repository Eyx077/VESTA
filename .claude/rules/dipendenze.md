---
paths:
  - ".github/**"
  - "requisiti*"
  - "vesta.py"
  - "strumenti/sviluppo.py"
---

# Dipendenze e CI

- La CI ha tre job: `prove` (Windows, Python 3.12, installa il lock),
  `prove-linux` (Python 3.11 come il cloud, installa le versioni più recenti
  ammesse da `requisiti.txt`, più `pip-audit` sul lock) e `pacchetto`. Il job
  Linux può diventare rosso senza modifiche al codice, per una vulnerabilità
  nuova.
- `requisiti-windows.lock.txt` fissa con gli hash le librerie del pacchetto.
  Dopo una modifica agli intervalli si rigenera con il comando
  nell'intestazione; una prova controlla che rispetti gli intervalli.
- Dependabot usa `increase-if-necessary`: aggiorna il lock e alza un limite di
  `requisiti.txt` solo se la versione nuova ne resta fuori. Alzare i minimi
  all'ultima versione escludeva Python 3.11.
- In `setup-python` serve `cache-dependency-path`, altrimenti il job fallisce.
- PySide6 resta sotto la 6.12: su Linux la 6.12.0 fa uscire le prove con codice
  134 dopo che sono passate tutte. Chi alza il limite guarda il codice di
  uscita, non il conteggio. Dependabot esclude PySide6 dalla 6.12 in su, con
  `pyside6-essentials`, `pyside6-addons` e `shiboken6`.
- Un'uscita 134 con `terminate called without an active exception` è
  un'inferenza ONNX ancora in corso alla chiusura: una prova con i pesi veri
  ferma il `Supervisore` con un'attesa lunga.
- `opencv-python` e `opencv-python-headless` non possono coesistere: si usa la
  headless.
- `strumenti/sviluppo.py` importa solo la libreria standard e `vesta.percorsi`.
  Dopo `sviluppo`, `vesta.py` e gli script delle skill si rilanciano nella
  `.venv` (`percorsi.rilancia_in_ambiente()`, protetto da
  `VESTA_AMBIENTE_ATTIVO`). Il processo che rilancia ignora Ctrl+C e aspetta il
  figlio, perché ne giri i `finally`. `sviluppo` non si rilancia.
