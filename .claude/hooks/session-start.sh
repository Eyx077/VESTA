#!/bin/bash
# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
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

# 'python3 -m pip' e non 'pip': nell'immagine del cloud pip appartiene a un
# altro interprete (3.13 contro il 3.11 di python3), e le dipendenze finivano
# dove VESTA non le cerca
python3 -m pip install --break-system-packages --quiet --requirement requisiti.txt

# PySide6 importa libEGL anche senza schermo: senza queste librerie cinque prove
# dell'interfaccia falliscono con ImportError. Senza 'apt-get update' i pacchetti
# indicizzati nell'immagine non esistono piu' sui mirror e il download va in 404
if ! dpkg -s libegl1 >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
fi

# esce con 1 se HuggingFace non risponde: la sessione parte lo stesso
python3 vesta.py scarica --pesi >/dev/null || echo "Pesi non scaricati: python3 vesta.py scarica --pesi"

echo "Ambiente pronto: python3 vesta.py prove"
echo "Sequenze FIgLib (2 GB), non incluse: python3 vesta.py scarica --figlib"
