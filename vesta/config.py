#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/config.py
Configurazione persistente.

UNA VERSIONE SOLA, SU CPU
-------------------------
A 1 fotogramma al minuto hai 60 secondi di budget per analizzarne uno.
YOLO11s in ONNX su questa macchina ne impiega 0,20 -- e 1,05 anche con il
tiling acceso e due soli thread, cioe' simulando un PC datato. Meno del 2%
del minuto disponibile. (Misurato, non stimato: vedi la tabella sotto.)

La GPU non serve per SORVEGLIARE: serve per ADDESTRARE, che e' un lavoro che
si fa una volta ogni tanto su Colab e non sulla macchina di sede.

Per questo VESTA non ha piu' profili hardware. Ce n'era uno con PyTorch+CUDA
(2,5 GB di dipendenze e la licenza AGPL-3.0 di Ultralytics) e due su CPU che
differivano fra loro per quattro numeri, due dei quali inerti. Adesso c'e'
una configurazione sola, ~70 MB, che gira ovunque -- e con il tiling acceso
per tutti, quindi vede il fumo lontano MEGLIO di quanto facesse il vecchio
profilo leggero.

    misura del 30/08/2026, foto reali 1280x720, pesi rapid-raccoon
        CPU piena (12 thread), senza tiling   0,20 s
        CPU piena, con tiling                 0,61 s
        2 thread (PC datato), senza tiling    0,35 s
        2 thread, con tiling                  1,05 s

    ATTENZIONE: quei numeri valgono a 1280x720. Il tiling ritaglia dal
    fotogramma ORIGINALE, quindi il costo cresce con la risoluzione della
    telecamera. Misurato il 31/08/2026, sempre a CPU piena:
        1280x720     3 tasselli    0,61 s
        1920x1080    8 tasselli    1,8 s
        3840x2160   24 tasselli    5,0 s   (~8,6 s su un PC datato)
    Sta comunque dentro i 60 s del ciclo, ma non citare lo 0,61 s parlando
    di una 4K: non e' il suo numero.

UN SOLO MODO DI FUNZIONARE
--------------------------
Cattura, inferenza e allerta sulla stessa macchina. C'erano anche un modo
"centrale" e un modo "nodo" per distribuire il lavoro su due PC: servivano
quando si pensava che la macchina in sede non ce l'avrebbe fatta, e non e'
vero. Sono stati tolti insieme a tutto il loro corredo -- secondo PC, chiave
condivisa, coda su disco, endpoint di rete aperto.
"""

from __future__ import annotations

import json
import os
import platform
import socket
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

CARTELLA_DATI = Path(os.environ.get("VESTA_DATI", Path.home() / "VESTA-dati"))
FILE_CONFIG = CARTELLA_DATI / "config.json"
CARTELLA_PESI = CARTELLA_DATI / "pesi"
CARTELLA_EVIDENZE = CARTELLA_DATI / "evidenze"
FILE_DB = CARTELLA_DATI / "vesta.db"
FILE_LOG = CARTELLA_DATI / "vesta.log"

# --- Pesi Pyronear (Apache-2.0) ---------------------------------------------
# Rilasci con nome in codice: se ne fissa uno e lo si cambia consapevolmente.
PESI_DISPONIBILI = {
    "rapid-raccoon": {
        "repo": "pyronear/yolo11s_rapid-raccoon_v8.1.0",
        "onnx": "onnx_cpu.tar.gz",
        "imgsz": 1024,
        "nota": "rilascio stabile piu' recente, buon equilibrio",
    },
    "sensitive": {
        "repo": "pyronear/yolo11s_sensitive-detector",
        "onnx": "onnx_cpu.tar.gz",
        "imgsz": 1024,
        "nota": "piu' sensibile e piu' rumoroso: ottimo SE il filtro temporale e' attivo",
    },
    "nimble-narwhal": {
        "repo": "pyronear/yolo11s_nimble-narwhal_v6.0.0",
        "onnx": "onnx_cpu.tar.gz",
        "imgsz": 1024,
        "nota": "rilascio precedente, di riferimento per il modello temporale",
    },
}
PESI_PREDEFINITI = "rapid-raccoon"
DATASET_ADDESTRAMENTO = "pyronear/pyro-sdis"


# =============================================================================
# CONSOLE
# =============================================================================

def forza_utf8() -> None:
    """
    Su Windows, quando l'output non e' una console ma una pipe o un file di
    log, Python usa la codepage ANSI (cp1252) e qualsiasi carattere fuori da
    quella tabella fa esplodere il print. Il messaggio di allerta comincia con
    l'emoji della fiamma: bastava avviare VESTA con un log per far fallire
    l'invio E, a cascata, perdere l'allerta dallo storico (l'eccezione saltava
    _registra). 'chcp 65001' in VESTA.bat non basta: con lo stdout rediretto
    Python non guarda la codepage della console.
    """
    for flusso in (sys.stdout, sys.stderr):
        try:
            flusso.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass


def maschera_credenziali(url: str) -> str:
    """
    'rtsp://mario:segreta@192.168.1.9:554/x' -> 'rtsp://mario:***@192.168.1.9:554/x'

    La password della telecamera finiva in chiaro nell'interfaccia: con
    ascolta_lan acceso la leggeva chiunque fosse sulla rete della sede.
    Chi scrive la configurazione scarta i valori che contengono '***', quindi
    rimandare indietro questa stringa non cancella la password vera.
    """
    if "://" not in url or "@" not in url:
        return url
    schema, resto = url.split("://", 1)
    credenziali, indirizzo = resto.rsplit("@", 1)
    if ":" not in credenziali:
        return url
    utente = credenziali.split(":", 1)[0]
    return f"{schema}://{utente}:***@{indirizzo}"


# =============================================================================
# RILEVAMENTO HARDWARE
# =============================================================================

def memoria_gb() -> float:
    try:
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in os.sysconf_names:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3)
    except Exception:
        pass
    try:  # Windows
        import ctypes
        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        st = _MS(); st.dwLength = ctypes.sizeof(_MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))  # type: ignore
        return st.ullTotalPhys / (1024 ** 3)
    except Exception:
        return 0.0


def lato_analisi_consigliato() -> int:
    """
    Risoluzione del buffer temporale, l'unica cosa che vale la pena adattare
    alla macchina. Il buffer tiene 12 fotogrammi: a 960 px sono ~19 MB, a 640
    ne sono ~8. Su una macchina con poca RAM quegli 11 MB si notano; su tutte
    le altre no, e 960 px vede meglio.
    """
    ram = memoria_gb()
    return 640 if (ram and ram < 5.0) else 960


def diagnostica() -> Dict[str, Any]:
    """Fotografia dell'ambiente, mostrata dall'interfaccia e da setup.py."""
    def _versione(modulo: str) -> Optional[str]:
        try:
            m = __import__(modulo)
            return getattr(m, "__version__", "presente")
        except Exception:
            return None

    return {
        "macchina": socket.gethostname(),
        "sistema": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "cpu_nuclei": os.cpu_count(),
        "ram_gb": round(memoria_gb(), 1) or None,
        "moduli": {
            "opencv": _versione("cv2"),
            "numpy": _versione("numpy"),
            "onnxruntime": _versione("onnxruntime"),
            "fastapi": _versione("fastapi"),
        },
        "lato_analisi_consigliato": lato_analisi_consigliato(),
    }


# =============================================================================
# CONFIGURAZIONE PERSISTENTE
# =============================================================================

@dataclass
class Config:
    # --- identita' -----------------------------------------------------------
    postazione: str = "VAB C.M. - sede"

    # --- sorgente video -----------------------------------------------------
    sorgente: str = "0"                 # RTSP, indice USB, cartella, file video
    intervallo_sec: int = 60            # 1 frame al minuto

    # --- pesi ---------------------------------------------------------------
    pesi: str = PESI_PREDEFINITI
    pesi_personali: str = ""            # percorso a un .onnx tuo (fine-tuning)

    # --- rilevatore ---------------------------------------------------------
    # Erano i "profili hardware". Adesso sono campi normali, uguali per tutti:
    # su CPU un fotogramma costa ~1 secondo anche col tiling, quindi non c'e'
    # piu' niente da adattare all'hardware tranne la memoria del buffer.
    imgsz: int = 1024                   # riscritto dal modello se ha lato fisso
    conf_rilevatore: float = 0.20       # soglia del detector: bassa di proposito
    iou: float = 0.01                   # il fumo produce box molto sovrapposte
    tiling: bool = True                 # analizza a tasselli: vede il fumo lontano
    tile_lato: int = 640
    lato_analisi: int = 0               # 0 = deciso dalla RAM all'avvio

    # --- filtro temporale ---------------------------------------------------
    persistenza_k: int = 3
    persistenza_n: int = 10
    soglia_modello_a: float = 0.30
    soglia_verifica_b: float = 0.55
    cooldown_minuti: int = 15
    zone_ignorate: List[List[List[float]]] = field(default_factory=list)

    # --- geometria ----------------------------------------------------------
    fov_gradi: float = 60.0
    azimut_centro: float = 0.0

    # --- allerta ------------------------------------------------------------
    telegram_token: str = ""
    telegram_chat_id: str = ""
    pausa_admin: bool = False
    invio_reale: bool = False           # False = prova a vuoto, non spedisce

    # --- interfaccia --------------------------------------------------------
    porta: int = 8321
    apri_browser: bool = True
    ascolta_lan: bool = False           # True = raggiungibile dagli altri PC

    # ------------------------------------------------------------------------

    @classmethod
    def carica(cls, percorso: Path = FILE_CONFIG) -> "Config":
        if percorso.exists():
            try:
                dati = json.loads(percorso.read_text(encoding="utf-8"))
                noti = {c for c in cls.__dataclass_fields__}
                return cls(**{k: v for k, v in dati.items() if k in noti})
            except Exception as exc:
                print(f"[config] {percorso} illeggibile ({exc}), uso i valori predefiniti")
        return cls()

    def salva(self, percorso: Path = FILE_CONFIG) -> None:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    def aggiorna(self, dati: Dict[str, Any]) -> List[str]:
        """Applica un dizionario parziale (dall'interfaccia). Ritorna i campi cambiati."""
        cambiati = []
        for chiave, valore in dati.items():
            if chiave not in self.__dataclass_fields__:
                continue
            attuale = getattr(self, chiave)
            if isinstance(attuale, bool):
                valore = bool(valore)
            elif isinstance(attuale, int) and not isinstance(attuale, bool):
                valore = int(valore)
            elif isinstance(attuale, float):
                valore = float(valore)
            elif isinstance(attuale, str):
                valore = str(valore)
            if valore != attuale:
                setattr(self, chiave, valore)
                cambiati.append(chiave)
        return cambiati

    def lato_analisi_effettivo(self) -> int:
        """Il valore scelto a mano, oppure quello deciso dalla RAM."""
        return self.lato_analisi or lato_analisi_consigliato()

    def pubblica(self) -> Dict[str, Any]:
        """Come sopra ma senza segreti: e' cio' che finisce nell'interfaccia."""
        d = asdict(self)
        d["telegram_token"] = "***" if self.telegram_token else ""
        d["sorgente"] = maschera_credenziali(self.sorgente)
        return d


def prepara_cartelle() -> None:
    for c in (CARTELLA_DATI, CARTELLA_PESI, CARTELLA_EVIDENZE):
        c.mkdir(parents=True, exist_ok=True)
