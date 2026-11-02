#!/bin/bash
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

if [[ $entrata =~ git[[:space:]]+(-C[[:space:]]+[^[:space:]]+[[:space:]]+)?commit ]]; then
  echo "Commit bloccato: nessun interprete Python per controllare dati e credenziali (.claude/hooks/controlla_commit.py)." >&2
  exit 2
fi
exit 0
