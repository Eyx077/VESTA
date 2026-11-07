---
paths:
  - ".claude/hooks/**"
  - ".claude/settings.json"
---

# Hook dei commit

**Un hook di Claude Code blocca i commit con dati o credenziali**
(`.claude/hooks/controlla_commit.py`, registrato in `.claude/settings.json`):
file di `VESTA-dati` e `VESTA-sviluppo`, `config.json`, `.db`, `.onnx`, archivi dei pesi, e righe
nuove con un token Telegram o una password RTSP diversa dai segnaposto. Guarda
anche le modifiche non ancora aggiunte, perché scatta prima di un `git add` nella
stessa riga. `prove/` è escluso: contiene credenziali finte di proposito.
**Su Windows `python3` di solito non esiste**, e un hook che non parte non blocca
niente. Per questo lo si lancia con `controlla_commit.sh`:
- prova `python3`, `python` e `py -3`, e usa il primo che esegue davvero un
  comando (l'alias del Microsoft Store esiste ma non esegue niente);
- senza nessun interprete, blocca i soli `git commit`.

Claude Code esegue gli hook con Git Bash. I percorsi in `settings.json` sono tra
virgolette, perché la cartella utente può contenere spazi. `.gitattributes`
impone LF ai `.sh`, perché con CRLF bash si ferma alla prima riga. Una prova
esegue il lanciatore con bash, e su Windows con Git Bash.
