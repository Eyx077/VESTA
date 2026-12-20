#!/bin/bash
# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
# Su Windows gli hook girano in Git Bash, dove 'python3' spesso non esiste o e'
# l'alias del Microsoft Store: un hook che non parte non blocca niente, e il
# commit passerebbe senza controllo. Fino alla scelta dell'interprete si usano
# solo comandi interni di bash, perche' una prova lo esegue con un PATH vuoto.
# su Windows il percorso puo' arrivare con le barre rovesciate
cartella=${0%[/\\]*}
[[ $cartella == "$0" ]] && cartella=.
IFS= read -r -d '' entrata

for interprete in "python3" "python" "py -3"; do
  # l'alias dello Store esiste ma non esegue niente: si prova davvero
  if $interprete -c "import sys" >/dev/null 2>&1; then
    printf '%s' "$entrata" | $interprete "$cartella/controlla_commit.py"
    exit $?
  fi
done

# senza Python non si distinguono le opzioni dal sottocomando: si ferma ogni
# comando in cui git o git.exe precede la parola commit, anche 'git log --grep commit'
modello='(^|[^[:alnum:]_.-])git(\.exe)?[^[:alnum:][:space:]]*[[:space:]]([^;&|]*[[:space:]])?[^[:alnum:][:space:]]*commit'
if [[ $entrata =~ $modello ]]; then
  echo "Commit bloccato: nessun interprete Python per controllare dati e credenziali (.claude/hooks/controlla_commit.py)." >&2
  exit 2
fi
exit 0
