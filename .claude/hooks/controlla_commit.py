#!/usr/bin/env python3
# Blocca un 'git commit' che porterebbe nel repository dati della postazione o
# credenziali: config.json contiene il token Telegram e le password RTSP, e un
# commit su GitHub resta nella cronologia anche dopo averlo cancellato.
import json
import re
import subprocess
import sys

NOMI_VIETATI = re.compile(
    r"(^|/)(VESTA-dati|VESTA-sviluppo|fotogrammi|cache-rilevatore)(/|$)"
    r"|(^|/)config\.json(\.bak)?$|\.db$|\.onnx$|\.tar\.gz$|_revisione_build\.py$")
TOKEN_TELEGRAM = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b")
CREDENZIALI_RTSP = re.compile(r"rtsp://[^:/\s@\"'<>]+:([^@\s\"'<>]+)@")
SEGNAPOSTO = {"password", "***", "...", "PASSWORD"}


def git(*argomenti: str) -> str:
    return subprocess.run(["git", *argomenti], capture_output=True, text=True,
                          errors="replace").stdout


def _righe_nuove() -> list:
    # l'hook scatta prima di tutto il comando, quindi prima di un 'git add' nella
    # stessa riga: si guardano anche le modifiche non ancora aggiunte e i file
    # nuovi, a costo di segnalare qualcosa che poi non sarebbe stato aggiunto
    righe = git("diff", "HEAD", "--unified=0").splitlines()
    for nome in git("ls-files", "--others", "--exclude-standard").splitlines():
        righe.append(f"+++ b/{nome}")
        try:
            with open(nome, encoding="utf-8", errors="replace") as f:
                righe += ["+" + r for r in f.read(2_000_000).splitlines()]
        except OSError:
            pass
    return righe


def problemi() -> list:
    nomi = set(git("diff", "HEAD", "--name-only").splitlines())
    nomi |= set(git("ls-files", "--others", "--exclude-standard").splitlines())
    trovati = [f"file da non committare: {nome}" for nome in sorted(nomi)
               if NOMI_VIETATI.search(nome)]
    file_corrente = ""
    for riga in _righe_nuove():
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


def main() -> int:
    try:
        richiesta = json.load(sys.stdin)
    except ValueError:
        return 0
    comando = (richiesta.get("tool_input") or {}).get("command") or ""
    if not re.search(r"(^|[;&|(]\s*)git(\s+-C\s+\S+)?\s+commit\b", comando, re.MULTILINE):
        return 0
    trovati = problemi()
    if not trovati:
        return 0
    print("Commit bloccato: " + "; ".join(sorted(set(trovati)))
          + ". Togli questi file o righe dall'area di staging (git restore --staged).",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
