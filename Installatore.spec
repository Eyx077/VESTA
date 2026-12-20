# -*- mode: python ; coding: utf-8 -*-
# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
# si lancia SOLO con:  python vesta.py compila   (strumenti/compila.py)

import os
from pathlib import Path

# l'archivio è dist/VESTA compresso, già verificato da compila: manualmente si
# rischia di includere una cartella vecchia o una build che non si avvia
MANCANTI = [n for n in ("VESTA_RADICE", "VESTA_ARCHIVIO", "VESTA_NOME_INSTALLATORE")
            if not os.environ.get(n)]
if MANCANTI:
    raise SystemExit(f"Installatore.spec: manca {', '.join(MANCANTI)}. "
                     "Non si compila manualmente:  python vesta.py compila")

RADICE = Path(os.environ["VESTA_RADICE"]).resolve()
ARCHIVIO_PROGRAMMA = os.environ["VESTA_ARCHIVIO"]
RISORSE = RADICE / "vesta" / "nativa" / "risorse"

# l'installatore mostra una finestra ed estrae uno zip: tutto quello che
# serve alla sorveglianza resta fuori, ed è già contenuto nell'archivio
ESCLUSI = [
    "numpy", "cv2", "onnxruntime", "requests", "urllib3", "certifi", "charset_normalizer",
    "idna", "sqlite3", "huggingface_hub", "pyarrow", "pydantic", "pydantic_core", "PIL",
    "torch", "torchvision", "matplotlib", "scipy", "pandas", "IPython", "notebook",
    "pytest", "onnx", "datasets", "tkinter",
    "PySide6.QtNetwork", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvg",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQml", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtBluetooth",
    "PySide6.QtPositioning", "PySide6.QtWebSockets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
]

analisi = Analysis(
    [str(RADICE / "strumenti" / "installatore.py")],
    pathex=[str(RADICE)],
    binaries=[],
    datas=[(str(RISORSE), "vesta/nativa/risorse"), (ARCHIVIO_PROGRAMMA, "programma")]
    + [(str(RADICE / n), ".") for n in
       ("LICENSE", "ECCEZIONE_AGPL.md", "THIRD_PARTY_NOTICES.md", "TRADEMARKS.md")],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=ESCLUSI,
    noarchive=False,
)

pyz = PYZ(analisi.pure)

# il file unico si estrae in %TEMP% prima di mostrare qualunque finestra: con
# 150 MB sono diversi secondi senza riscontro, e chi non vede nulla fa doppio
# clic un'altra volta. Lo splash compare subito e lo chiude la finestra di installazione
splash = Splash(
    str(RISORSE / "icona.png"),
    binaries=analisi.binaries,
    datas=analisi.datas,
    text_pos=None,
    minify_script=True,
    always_on_top=False,
)

exe = EXE(
    pyz,
    analisi.scripts,
    splash,
    splash.binaries,
    analisi.binaries,
    analisi.datas,
    [],
    name=os.environ["VESTA_NOME_INSTALLATORE"],
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    icon=str(RISORSE / "icona.ico") if (RISORSE / "icona.ico").exists() else None,
)
