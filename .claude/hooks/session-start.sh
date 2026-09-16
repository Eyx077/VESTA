#!/bin/bash
# Prepara una sessione di Claude Code sul cloud: da sorgente VESTA richiede
# dipendenze Python, librerie Qt di sistema e i pesi del rilevatore, e il
# container riparte vuoto a ogni sessione.
set -euo pipefail

# sul computer della postazione l'ambiente lo prepara 'python vesta.py installa':
# qui si installerebbero pacchetti di sistema su Windows
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"

pip install --break-system-packages --quiet --requirement requisiti.txt

# PySide6 importa libEGL anche senza schermo: senza queste librerie cinque prove
# dell'interfaccia falliscono con ImportError. Senza 'apt-get update' i pacchetti
# indicizzati nell'immagine non esistono piu' sui mirror e il download va in 404
if ! dpkg -s libegl1 >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
fi

python3 vesta.py scarica --pesi >/dev/null

echo "Ambiente pronto: python3 vesta.py prove"
echo "Sequenze FIgLib (2 GB), non incluse: python3 vesta.py scarica --figlib"
