# -*- mode: python ; coding: utf-8 -*-
# si lancia SOLO con:  python vesta.py impacchetta   (strumenti/impacchetta.py)

import os
from pathlib import Path

# chiamare "pyinstaller VESTA.spec" a mano riuscirebbe lo stesso e produrrebbe
# un pacchetto senza rete neurale e con le risorse cercate nella cartella
# corrente: un VESTA che sembra sorvegliare e non sorveglia. I controlli sui
# pesi, l'incisione della revisione e la prova del pacchetto finito stanno
# tutti in impacchetta.py, e senza queste due variabili sono stati saltati
MANCANTI = [n for n in ("VESTA_RADICE", "VESTA_PESI") if not os.environ.get(n)]
if MANCANTI:
    raise SystemExit(f"VESTA.spec: manca {', '.join(MANCANTI)}. "
                     "Non si compila a mano:  python vesta.py impacchetta")

RADICE = Path(os.environ["VESTA_RADICE"]).resolve()
PESI = os.environ["VESTA_PESI"]

dati = [(str(RADICE / "vesta" / "nativa" / "risorse"), "vesta/nativa/risorse"),
        (PESI, "pesi")]

# PySide6 installato pesa 663 MB e VESTA importa QtCore, QtGui e QtWidgets:
# senza queste esclusioni la cartella finita arriva a piu' di un gigabyte
ESCLUSI = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQml", "PySide6.Qt3DCore",
    "PySide6.Qt3DRender", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtBluetooth",
    "PySide6.QtPositioning", "PySide6.QtWebSockets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "tkinter", "torch", "torchvision", "matplotlib", "scipy", "pandas",
    "IPython", "notebook", "pytest", "setuptools._distutils",
    # huggingface_hub serve a SCARICARE i pesi, e nel pacchetto i pesi ci sono
    # gia': si porta dietro pyarrow, pydantic e PIL per 110 MB che non girano
    # mai. Se un domani un comando congelato scarica qualcosa, vanno rimessi
    "huggingface_hub", "pyarrow", "hf_xet", "pydantic", "pydantic_core", "PIL",
    "datasets", "onnx",
]

analisi = Analysis(
    [str(RADICE / "vesta.py")],
    pathex=[str(RADICE)],
    binaries=[],
    datas=dati,
    hiddenimports=["vesta._inciso"],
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
    # niente console: VESTA la lancia il compito pianificato, e una finestra
    # nera che si apre da sola al logon sembra un guasto. "diagnostica" scrive
    # il suo esito in un file apposta, perche' qui non c'e' nessuno stdout
    console=False,
    icon=str(RADICE / "vesta" / "nativa" / "risorse" / "icona.ico")
        if (RADICE / "vesta" / "nativa" / "risorse" / "icona.ico").exists() else None,
)

# onedir e non onefile: il file unico si scompatta a ogni avvio ed e' quello che
# gli antivirus mettono in quarantena piu' spesso. Su un PC che sorveglia da
# solo, una quarantena e' un guasto silenzioso
COLLECT(
    exe,
    analisi.binaries,
    analisi.datas,
    strip=False,
    upx=False,
    name="VESTA",
)
