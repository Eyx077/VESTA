# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RADICE))

# solo nel processo lanciato: i processi del benchmark reimportano questo file
if __name__ == "__main__":
    from vesta.percorsi import rilancia_in_ambiente
    _codice = rilancia_in_ambiente(RADICE, Path(__file__).resolve(), sys.argv[1:])
    if _codice is not None:
        sys.exit(_codice)

from vesta import temporale  # noqa: E402

# si applica all'import e non in main(): su Windows i processi del benchmark
# partono con spawn e reimportano questo file, e una costante cambiata solo nel
# processo principale non li raggiungerebbe
VARIANTE = {}
for voce in filter(None, os.environ.get("VARIANTE", "").split(",")):
    nome, valore = voce.split(":", 1)
    if not hasattr(temporale, nome):
        raise SystemExit(f"VARIANTE: temporale.{nome} non esiste")
    setattr(temporale, nome, type(getattr(temporale, nome))(valore))
    VARIANTE[nome] = getattr(temporale, nome)


def main(argv) -> int:
    from strumenti.benchmark import main as benchmark, percorso_parametri

    for nome, valore in VARIANTE.items():
        print(f"  variante: temporale.{nome} = {valore}", flush=True)
    uscita = benchmark(argv)
    # il file dei parametri descrive Config, non le costanti del modulo: senza
    # questa chiave una misura salvata non direbbe quale variante l'ha prodotta
    if VARIANTE and "--csv" in argv:
        file = percorso_parametri(Path(argv[argv.index("--csv") + 1]))
        if file.exists():
            parametri = json.loads(file.read_text(encoding="utf-8"))
            parametri["variante_temporale"] = VARIANTE
            file.write_text(json.dumps(parametri, indent=2, ensure_ascii=False),
                            encoding="utf-8")
    return uscita


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
