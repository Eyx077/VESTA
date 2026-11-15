---
paths:
  - "*.spec"
  - "strumenti/compila.py"
  - "strumenti/installatore.py"
  - "vesta/installatore.py"
  - "vesta/nativa/installatore.py"
  - "vesta/percorsi.py"
---

# Programma compilato e installazione

- Il programma compilato non ha console, `.git` né l'albero del repository.
  Ogni file accanto al sorgente passa da `vesta/percorsi.py`: `compilato()`,
  `risorsa()`, `pesi_inclusi()`, `cartella_eseguibile()` (lì
  `sys.executable` è `VESTA.exe`).
- La build scrive `vesta/_revisione_build.py` e `compila` lo elimina in un
  `finally`: da sorgente non deve esistere. La revisione ha `-dirty` con
  modifiche tracciate non committate.
- `VESTA.spec` rifiuta di partire senza `VESTA_RADICE` e `VESTA_PESI`.
- Il pacchetto esclude `huggingface_hub`, pyarrow, pydantic e PIL. Un comando
  compilato che scarica dati deve togliere l'esclusione.
- Ogni processo figlio dell'installatore passa da `ambiente_figlio()`
  (`PYINSTALLER_RESET_ENVIRONMENT=1`). L'avvio automatico lo registra la VESTA
  appena installata, non l'installatore.
- L'installatore elimina solo cartelle con `installazione.json`
  (`motivo_rifiuto_cartella()`) e si ferma se VESTA è aperta da quella
  cartella, cercando i processi per percorso.
- Il programma installato resta una cartella, non un file unico: gli antivirus
  mettono in quarantena più spesso i file unici.
