# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
# Blocca un 'git commit' che porterebbe nel repository dati della postazione o
# credenziali: config.json contiene il token Telegram e le password RTSP, e un
# commit su GitHub resta nella cronologia anche dopo averlo cancellato.
import json
import os
import re
import subprocess
import sys

NOMI_VIETATI = re.compile(
    r"(^|/)(VESTA-dati|VESTA-sviluppo|fotogrammi|cache-rilevatore)(/|$)"
    r"|(^|/)config\.json(\.bak)?$|\.db$|\.onnx$|\.tar\.gz$|_revisione_build\.py$")
TOKEN_TELEGRAM = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")
CREDENZIALI_RTSP = re.compile(r"rtsp://[^:/\s@\"'<>]+:([^@\s\"'<>]+)@")
SEGNAPOSTO = {"password", "***", "...", "PASSWORD"}

# un pezzo di un comando di bash o di PowerShell: tra apici, tra virgolette,
# spazio (anche una riga continuata con \ o `), separatore, testo
PEZZI = re.compile(r"""
    '(?P<apici>[^']*)'?
  | "(?P<virgolette>(?:\\.|`.|[^"\\`])*)"?
  | (?P<spazio>[^\S\n]*[\\`]\r?\n|[^\S\n]+)
  | (?P<separatore>[;&|(){}\n`])
  | (?P<testo>(?:[^\s;&|(){}'"`\\]|\\(?!\r?\n))+)
""", re.VERBOSE | re.DOTALL)
ASSEGNAZIONE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# opzioni di git, prima del sottocomando, con il valore nella parola successiva
OPZIONI_CON_VALORE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                      "--config-env", "--super-prefix", "--attr-source"}
SOTTOCOMANDI_COMMIT = {"commit", "commit-tree"}
# git non lascia ridefinire i propri comandi con un alias: per questi non si
# consulta la configurazione
ALTRI_SOTTOCOMANDI = {
    "add", "am", "apply", "archive", "bisect", "blame", "branch", "bundle", "cat-file",
    "check-ignore", "checkout", "cherry", "cherry-pick", "clean", "clone", "commit-graph",
    "config", "describe", "diff", "diff-files", "diff-index", "diff-tree", "fetch",
    "for-each-ref", "format-patch", "fsck", "gc", "grep", "hash-object", "help", "init",
    "log", "ls-files", "ls-remote", "ls-tree", "merge", "merge-base", "mv", "notes",
    "pull", "push", "range-diff", "rebase", "reflog", "remote", "reset", "restore",
    "rev-list", "rev-parse", "revert", "rm", "shortlog", "show", "show-ref",
    "sparse-checkout", "stash", "status", "submodule", "switch", "symbolic-ref", "tag",
    "update-index", "update-ref", "var", "version", "worktree", "write-tree"}
# comandi che ne eseguono un altro, scritto dopo di loro o in una stringa
INVOLUCRI = {"env", "command", "exec", "nohup", "time", "sudo", "nice", "timeout",
             "xargs", "builtin", "if", "then", "else", "elif", "do", "while", "until",
             "!", "bash", "sh", "zsh", "eval", "cmd", "powershell", "pwsh",
             "invoke-expression", "iex"}
CAMBIO_CARTELLA = {"cd", "chdir", "pushd", "set-location", "sl", "push-location"}


def git(*argomenti: str, cartella: str = None) -> str:
    try:
        return subprocess.run(["git", "-c", "core.quotepath=off", *argomenti], cwd=cartella,
                              capture_output=True, encoding="utf-8", errors="replace").stdout
    except OSError:
        return ""


def _comandi_semplici(testo: str) -> list:
    comandi, parole, parola = [], [], None
    for pezzo in PEZZI.finditer(testo):
        tipo, valore = pezzo.lastgroup, pezzo.group(pezzo.lastgroup)
        if tipo in ("spazio", "separatore"):
            if parola is not None:
                parole.append(parola)
                parola = None
            if tipo == "separatore" and parole:
                comandi.append(parole)
                parole = []
            continue
        # "$(git commit)" e "`git commit`" eseguono il comando anche tra virgolette
        interno = re.search(r"\$\(|`", valore) if tipo == "virgolette" else None
        if interno:
            comandi += _comandi_semplici(valore[interno.end():])
        parola = (parola or "") + valore
    if parola is not None:
        parole.append(parola)
    if parole:
        comandi.append(parole)
    return comandi


def _nome(parola: str) -> str:
    nome = re.split(r"[\\/]", parola)[-1].lower()
    return nome[:-4] if nome.endswith(".exe") else nome


def _unisci(cartella: str, destinazione: str) -> str:
    destinazione = os.path.expanduser(os.path.expandvars(destinazione))
    if os.name == "nt":
        # i percorsi di Git Bash: /c/Users vuol dire C:/Users
        destinazione = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:/", destinazione)
    return os.path.normpath(os.path.join(cartella, destinazione))


def _commit_di_git(argomenti: list, cartella: str, profondita: int) -> list:
    alias = {}
    i = 0
    while i < len(argomenti) and argomenti[i].startswith("-"):
        if argomenti[i] in OPZIONI_CON_VALORE and i + 1 < len(argomenti):
            opzione, valore = argomenti[i], argomenti[i + 1]
            if opzione == "-C":
                cartella = _unisci(cartella, valore)
            elif opzione == "-c" and valore.lower().startswith("alias."):
                nome, _, testo = valore[6:].partition("=")
                alias[nome.lower()] = testo
            i += 1
        i += 1
    if i >= len(argomenti):
        return []
    sottocomando = argomenti[i].lower()
    if sottocomando in SOTTOCOMANDI_COMMIT:
        return [cartella]
    if sottocomando in ALTRI_SOTTOCOMANDI or profondita > 5:
        return []
    testo = alias.get(sottocomando)
    if testo is None:
        testo = git("config", "--get", f"alias.{sottocomando}", cartella=cartella).strip()
    if testo.startswith("!"):
        return cartelle_dei_commit(testo[1:], cartella, profondita + 1)
    espansione = _comandi_semplici(testo)
    if not espansione:
        return []
    return _commit_di_git(espansione[0] + argomenti[i + 1:], cartella, profondita + 1)


def cartelle_dei_commit(comando: str, cartella: str, profondita: int = 0) -> list:
    # le cartelle in cui il comando farebbe un commit, seguendo cd e git -C
    trovate = []
    for parole in _comandi_semplici(comando):
        while parole and ASSEGNAZIONE.match(parole[0]):
            parole = parole[1:]
        if not parole:
            continue
        nome = _nome(parole[0])
        if nome in CAMBIO_CARTELLA:
            destinazioni = [p for p in parole[1:] if not p.startswith("-")]
            if destinazioni:
                cartella = _unisci(cartella, destinazioni[-1])
        elif nome == "git":
            trovate += _commit_di_git(parole[1:], cartella, profondita)
        elif nome in INVOLUCRI:
            for parola in parole[1:]:
                if re.search(r"[\s;&|]", parola):
                    trovate += cartelle_dei_commit(parola, cartella, profondita)
            for posizione, parola in enumerate(parole[1:], 2):
                if _nome(parola) == "git":
                    trovate += _commit_di_git(parole[posizione:], cartella, profondita)
                    break
    return trovate


def _righe_nuove(radice: str, non_tracciati: list) -> list:
    # l'hook scatta prima di tutto il comando, quindi prima di un 'git add' nella
    # stessa riga: si guardano anche le modifiche non ancora aggiunte e i file
    # nuovi, a costo di segnalare qualcosa che poi non sarebbe stato aggiunto
    righe = git("diff", "HEAD", "--unified=0", cartella=radice).splitlines()
    for nome in non_tracciati:
        righe.append(f"+++ b/{nome}")
        try:
            with open(os.path.join(radice, nome), encoding="utf-8", errors="replace") as f:
                righe += ["+" + r for r in f.read(2_000_000).splitlines()]
        except OSError:
            pass
    return righe


def problemi(cartella: str = ".") -> list:
    # dalla radice: ls-files elenca solo la cartella in cui è lanciato
    radice = git("rev-parse", "--show-toplevel", cartella=cartella).strip()
    if not radice:
        return []
    non_tracciati = git("ls-files", "--others", "--exclude-standard",
                        cartella=radice).splitlines()
    nomi = set(git("diff", "HEAD", "--name-only", cartella=radice).splitlines())
    nomi |= set(non_tracciati)
    trovati = [f"file da non committare: {nome}" for nome in sorted(nomi)
               if NOMI_VIETATI.search(nome)]
    file_corrente = ""
    for riga in _righe_nuove(radice, non_tracciati):
        if riga.startswith("+++ "):
            file_corrente = riga[6:] if riga.startswith("+++ b/") else ""
            continue
        # le prove contengono di proposito credenziali finte, per verificare
        # che il mascheramento le nasconda; questo file contiene i modelli
        if (not riga.startswith("+") or file_corrente.startswith("prove/")
                or file_corrente.startswith(".claude/hooks/")):
            continue
        if TOKEN_TELEGRAM.search(riga):
            trovati.append(f"token Telegram in {file_corrente}")
        for password in CREDENZIALI_RTSP.findall(riga):
            if password not in SEGNAPOSTO:
                trovati.append(f"password RTSP in {file_corrente}")
    return trovati


def controlla(richiesta: dict) -> list:
    comando = (richiesta.get("tool_input") or {}).get("command") or ""
    partenza = richiesta.get("cwd") or os.getcwd()
    try:
        cartelle = cartelle_dei_commit(comando, partenza)
    except Exception:
        # un difetto del riconoscimento non deve far passare un commit senza controllo
        cartelle = [partenza] if "commit" in comando.lower() else []
    trovati = set()
    for cartella in dict.fromkeys(map(os.path.normpath, cartelle)):
        trovati.update(problemi(cartella if os.path.isdir(cartella) else partenza))
    return sorted(trovati)


def main() -> int:
    try:
        richiesta = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except ValueError:
        return 0
    trovati = controlla(richiesta)
    if not trovati:
        return 0
    print("Commit bloccato: " + "; ".join(trovati)
          + ". Togli questi file o righe dall'area di staging (git restore --staged).",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
