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
- Riconosce un commit in ogni comando semplice di bash o PowerShell (separati da
  `;`, `&&`, `||`, `|`, `&`, parentesi, a capo), compresi:
  - `git` o `git.exe`, anche come percorso e tra virgolette
    (`& 'C:\Program Files\Git\cmd\git.exe' commit`);
  - assegnazioni prima del comando (`GIT_AUTHOR_NAME=a git commit`);
  - opzioni di git prima del sottocomando (`-c k=v`, `-C dir`, `--no-pager`,
    `--git-dir`, `--work-tree`, con o senza `=`);
  - `commit` e `commit-tree`, anche da un alias (`-c alias.ci=commit ci`, o
    definito nella configurazione);
  - comandi dentro `bash -c "..."`, `powershell -Command "..."`, `cmd /c`, `env`,
    `sudo`, `xargs`, `if ... then`, `"$(...)"`, e righe continuate con `\` o `` ` ``.
- Non blocca chi nomina `commit` senza farlo: `git log --grep commit`,
  `echo "git commit"`, `git commit-graph`, `git help commit`.
- Controlla il repository dove avverrebbe il commit: la `cwd` della richiesta,
  poi `cd`, `Set-Location` e `git -C` nello stesso comando. Se il riconoscimento
  va in errore controlla comunque la cartella di partenza.
- Anche da una sessione in un worktree, Claude Code lancia la copia dell'hook
  nella cartella principale (`$CLAUDE_PROJECT_DIR`), con quella come cartella
  corrente: per questo il repository si prende dalla `cwd` della richiesta, e
  un hook modificato vale solo quando la cartella principale è aggiornata.
- Si lancia da `controlla_commit.sh`, che prova `python3`, `python` e `py -3` e
  usa il primo che esegue davvero (l'alias del Microsoft Store non esegue). Senza
  interprete blocca ogni comando in cui `git` precede la parola `commit`.
- I percorsi in `settings.json` sono tra virgolette (la cartella utente può
  avere spazi) e i `.sh` sono LF (`.gitattributes`): con CRLF bash si ferma.
