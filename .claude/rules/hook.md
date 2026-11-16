---
paths:
  - ".claude/hooks/**"
  - ".claude/settings.json"
---

# Hook dei commit

- `controlla_commit.py` blocca i commit con file di dati (`VESTA-dati`,
  `VESTA-sviluppo`, `config.json`, `.db`, `.onnx`, archivi dei pesi) e righe
  con un token Telegram o una password RTSP vera. Guarda anche le modifiche non
  aggiunte. `prove/` è escluso.
- Si lancia da `controlla_commit.sh`, che prova `python3`, `python` e `py -3` e
  usa il primo che esegue davvero (l'alias del Microsoft Store non esegue). Senza
  interprete blocca tutti i `git commit`.
- I percorsi in `settings.json` sono tra virgolette (la cartella utente può
  avere spazi) e i `.sh` sono LF (`.gitattributes`): con CRLF bash si ferma.
