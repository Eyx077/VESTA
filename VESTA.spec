# -*- mode: python ; coding: utf-8 -*-
# si lancia SOLO con:  python vesta.py compila   (strumenti/compila.py)

import os
from pathlib import Path

# eseguire "pyinstaller VESTA.spec" manualmente riuscirebbe comunque e produrrebbe
# un pacchetto senza modello e con le risorse cercate nella cartella
# corrente: una VESTA che sembra sorvegliare e non sorveglia. I controlli sui
# pesi, la scrittura della revisione e la verifica del pacchetto compilato
# stanno tutti in compila.py, e senza queste due variabili sono stati saltati
MANCANTI = [n for n in ("VESTA_RADICE", "VESTA_PESI") if not os.environ.get(n)]
if MANCANTI:
    raise SystemExit(f"VESTA.spec: manca {', '.join(MANCANTI)}. "
                     "Non si compila manualmente:  python vesta.py compila")

RADICE = Path(os.environ["VESTA_RADICE"]).resolve()
PESI = os.environ["VESTA_PESI"]

dati = [(str(RADICE / "vesta" / "nativa" / "risorse"), "vesta/nativa/risorse"),
        (PESI, "pesi")]

# PySide6 installato pesa 663 MB e VESTA importa QtCore, QtGui e QtWidgets:
# senza queste esclusioni la cartella finita arriva a più di un gigabyte
ESCLUSI = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQml", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtBluetooth",
    "PySide6.QtPositioning", "PySide6.QtWebSockets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "tkinter", "torch", "torchvision", "matplotlib", "scipy", "pandas",
    "IPython", "notebook", "pytest", "setuptools._distutils",
    # huggingface_hub serve a SCARICARE i pesi, e nel pacchetto i pesi sono già
    # inclusi: porterebbe con sé pyarrow, pydantic e PIL per 110 MB mai usati.
    # Se un comando dell'eseguibile dovrà scaricare qualcosa, vanno reinclusi
    "huggingface_hub", "pyarrow", "hf_xet", "pydantic", "pydantic_core", "PIL",
    "datasets", "onnx",
]

analisi = Analysis(
    [str(RADICE / "vesta.py")],
    pathex=[str(RADICE)],
    binaries=[],
    datas=dati,
    hiddenimports=["vesta._revisione_build"],
    hookspath=[],
    runtime_hooks=[],
    excludes=ESCLUSI,
    noarchive=False,
)

pyz = PYZ(analisi.pure)

exe = EXE(
    pyz,
    analisi.scripts,
    [],
    exclude_binaries=True,
    name="VESTA",
    debug=False,
    strip=False,
    upx=False,
    # nessuna console: VESTA la avvia l'attivita' pianificata, e una finestra
    # nera che si apre da sola all'accesso sembra un guasto. "diagnostica" scrive
    # il suo esito in un file apposta, perché qui non c'è stdout
    console=False,
    icon=str(RADICE / "vesta" / "nativa" / "risorse" / "icona.ico")
        if (RADICE / "vesta" / "nativa" / "risorse" / "icona.ico").exists() else None,
)

# onedir e non onefile: il file unico si estrae a ogni avvio ed è il formato che
# gli antivirus mettono in quarantena più spesso. Su un PC che sorveglia senza
# presidio, una quarantena è un guasto silenzioso
COLLECT(
    exe,
    analisi.binaries,
    analisi.datas,
    strip=False,
    upx=False,
    name="VESTA",
)
