#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import os
import re
import platform
import shutil
import socket
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CARTELLA_DATI = Path(os.environ.get("VESTA_DATI", Path.home() / "VESTA-dati"))
FILE_CONFIG = CARTELLA_DATI / "config.json"
CARTELLA_PESI = CARTELLA_DATI / "pesi"
CARTELLA_EVIDENZE = CARTELLA_DATI / "evidenze"
FILE_DB = CARTELLA_DATI / "vesta.db"
FILE_LOG = CARTELLA_DATI / "vesta.log"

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


# senza, su Windows la console resta in cp1252 e un accento fa saltare la stampa
def forza_utf8() -> None:
    for flusso in (sys.stdout, sys.stderr):
        try:
            flusso.reconfigure(encoding="utf-8", errors="replace",  # type: ignore[union-attr]
                               line_buffering=True)
        except Exception:
            pass


def maschera_credenziali(url: str) -> str:
    if "://" not in url or "@" not in url:
        return url
    schema, resto = url.split("://", 1)
    credenziali, indirizzo = resto.rsplit("@", 1)
    if ":" not in credenziali:
        return url
    utente = credenziali.split(":", 1)[0]
    return f"{schema}://{utente}:***@{indirizzo}"


_URL_CON_CREDENZIALI = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://)([^\s:/@]+):([^\s/@]+)@")


# ogni percorso che stampa una sorgente o una risposta passa di qui
def maschera_credenziali_ovunque(testo: str) -> str:
    return _URL_CON_CREDENZIALI.sub(lambda m: f"{m.group(1)}{m.group(2)}:***@", testo)


def memoria_gb() -> float:
    try:
        if hasattr(os, "sysconf") and "SC_PAGE_SIZE" in os.sysconf_names:
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3)
    except Exception:
        pass
    try:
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


def memoria_processo_mb() -> float:
    try:
        import ctypes
        class _PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        pmc = _PMC(); pmc.cb = ctypes.sizeof(_PMC)
        k32 = ctypes.windll.kernel32                                  # type: ignore
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        if not k32.K32GetProcessMemoryInfo(ctypes.c_void_p(k32.GetCurrentProcess()),
                                           ctypes.byref(pmc), pmc.cb):
            return 0.0
        return pmc.WorkingSetSize / (1024 ** 2)
    except Exception:
        pass
    try:
        with open("/proc/self/statm", encoding="ascii") as f:
            residenti = int(f.read().split()[1])
        return residenti * os.sysconf("SC_PAGE_SIZE") / (1024 ** 2)
    except Exception:
        return 0.0


def lato_analisi_consigliato() -> int:
    ram = memoria_gb()
    return 640 if (ram and ram < 5.0) else 960


def revisione() -> Optional[str]:
    try:
        radice = Path(__file__).resolve().parent.parent / ".git"
        testa = (radice / "HEAD").read_text(encoding="ascii").strip()
        if testa.startswith("ref: "):
            rif = radice / testa[5:]
            if rif.exists():
                return rif.read_text(encoding="ascii").strip()[:7]
            for riga in (radice / "packed-refs").read_text(encoding="ascii").splitlines():
                if riga.endswith(" " + testa[5:]):
                    return riga.split(" ", 1)[0][:7]
            return None
        return testa[:7] or None
    except Exception:
        return None


def diagnostica() -> Dict[str, Any]:
    from . import __version__
    def _versione(modulo: str) -> Optional[str]:
        try:
            m = __import__(modulo)
            return getattr(m, "__version__", "presente")
        except Exception:
            return None

    return {
        "vesta": __version__,
        "revisione": revisione(),
        "macchina": socket.gethostname(),
        "sistema": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "cpu_nuclei": os.cpu_count(),
        "ram_gb": round(memoria_gb(), 1) or None,
        "moduli": {
            "opencv": _versione("cv2"),
            "numpy": _versione("numpy"),
            "onnxruntime": _versione("onnxruntime"),
            "PySide6": _versione("PySide6"),
        },
        "lato_analisi_consigliato": lato_analisi_consigliato(),
    }


def _numero(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)


LIMITI: Dict[str, Tuple[float, float]] = {
    "intervallo_sec":    (10, 3600),
    "imgsz":             (320, 2048),
    "conf_rilevatore":   (0.01, 0.90),
    "iou":               (0.0, 1.0),
    "tile_lato":         (256, 1536),
    "persistenza_k":     (2, 20),
    "persistenza_n":     (2, 240),
    "soglia_modello_a":  (0.01, 0.99),
    "soglia_verifica_b": (0.0, 1.0),
    "cooldown_minuti":   (0, 720),
    "fov_gradi":         (1.0, 180.0),
    "azimut_centro":     (0.0, 360.0),
    "giorni_diagnostica": (7, 3650),
    "battito_ora":       (0, 23),
}

ETICHETTE: Dict[str, str] = {
    "intervallo_sec":    "Intervallo fra i fotogrammi (secondi)",
    "imgsz":             "Risoluzione data al modello",
    "conf_rilevatore":   "Soglia del singolo fotogramma",
    "iou":               "Sovrapposizione fra riquadri",
    "tile_lato":         "Lato del tassello",
    "tiling":            "Analisi a tasselli",
    "persistenza_k":     "Rilevazioni per confermare (K)",
    "persistenza_n":     "Finestra di conferma in minuti (N)",
    "soglia_modello_a":  "Soglia del rilevatore",
    "soglia_verifica_b": "Soglia della verifica fisica",
    "cooldown_minuti":   "Pausa dopo un'allerta (minuti)",
    "fov_gradi":         "Campo visivo (gradi)",
    "azimut_centro":     "Direzione del centro inquadratura",
    "lato_analisi":      "Lato del buffer di analisi",
    "giorni_diagnostica": "Giorni di diagnostica da conservare",
    "battito_ora":       "Ora del battito quotidiano",
    "battito":           "Battito quotidiano",
}


@dataclass
class Config:
    postazione: str = "VAB sez. C.M. - sede"

    sorgente: str = "0"
    intervallo_sec: int = 60

    pesi: str = PESI_PREDEFINITI
    pesi_personali: str = ""

    imgsz: int = 1024
    conf_rilevatore: float = 0.20
    iou: float = 0.01
    tiling: bool = True
    tile_lato: int = 640
    lato_analisi: int = 0

    persistenza_k: int = 3
    persistenza_n: int = 10
    soglia_modello_a: float = 0.30
    soglia_verifica_b: float = 0.55
    cooldown_minuti: int = 15
    zone_ignorate: List[List[List[float]]] = field(default_factory=list)

    fov_gradi: float = 60.0
    azimut_centro: float = 0.0

    telegram_token: str = ""
    telegram_chat_id: str = ""
    pausa_admin: bool = False
    invio_reale: bool = False

    battito: bool = True
    battito_ora: int = 8

    giorni_diagnostica: int = 60


    @classmethod
    def _da_file(cls, percorso: Path) -> "Config":
        dati = json.loads(percorso.read_text(encoding="utf-8"))
        noti = {c for c in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in dati.items() if k in noti})

    @classmethod
    def carica(cls, percorso: Path = FILE_CONFIG) -> "Config":
        if percorso.exists():
            try:
                config = cls._da_file(percorso)
            except Exception as exc:
                riserva = percorso.with_name(percorso.name + ".bak")
                if riserva.exists():
                    try:
                        config = cls._da_file(riserva)
                        print(f"[config] {percorso.name} illeggibile ({exc}): "
                              f"ripreso da {riserva.name}")
                        config.salva(percorso)
                        return config
                    except Exception:
                        pass
                print(f"[config] {percorso} illeggibile ({exc}) e senza copia "
                      f"valida: riparto dai valori predefiniti. Vanno rimessi "
                      f"telecamera, Telegram e azimut di calibrazione.")
                return cls()
            for riparato in config.ripara():
                print(f"[config] valore fuori scala corretto -- {riparato}")
            return config
        return cls()

    def salva(self, percorso: Path = FILE_CONFIG) -> None:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        testo = json.dumps(asdict(self), indent=2, ensure_ascii=False)
        temporaneo = percorso.with_name(percorso.name + ".tmp")
        with open(temporaneo, "w", encoding="utf-8") as f:
            f.write(testo)
            f.flush()
            os.fsync(f.fileno())
        if percorso.exists():
            try:
                shutil.copy2(percorso, percorso.with_name(percorso.name + ".bak"))
            except OSError:
                pass
        # rinomina atomica: un blackout a meta' non lascia un config.json mozzo
        os.replace(temporaneo, percorso)


    def errori(self) -> List[str]:
        e: List[str] = []
        for campo, (minimo, massimo) in LIMITI.items():
            v = getattr(self, campo)
            if not (minimo <= v <= massimo):
                e.append(f"{ETICHETTE.get(campo, campo)}: {_numero(v)} e' fuori "
                         f"dall'intervallo {_numero(minimo)}-{_numero(massimo)}.")
        if self.lato_analisi and not (320 <= self.lato_analisi <= 2048):
            e.append(f"{ETICHETTE['lato_analisi']}: {self.lato_analisi} non va bene "
                     f"(0 per farlo decidere alla macchina, oppure 320-2048).")
        if self.persistenza_n < self.persistenza_k:
            e.append(f"Servono {self.persistenza_k} rilevazioni entro "
                     f"{self.persistenza_n} minuti: con la finestra piu' corta del "
                     f"numero di conferme non ne arrivano mai abbastanza.")
        minuti_necessari = (self.persistenza_k - 1) * self.intervallo_sec / 60.0
        if minuti_necessari > self.persistenza_n:
            e.append(f"Con un fotogramma ogni {self.intervallo_sec} secondi servono "
                     f"{minuti_necessari:.0f} minuti per raccogliere "
                     f"{self.persistenza_k} rilevazioni, ma la finestra e' di "
                     f"{self.persistenza_n}: nessuna allerta scatterebbe mai. "
                     f"Alza la finestra o accorcia l'intervallo.")
        e += self._errori_zone()
        return e

    def _errori_zone(self) -> List[str]:
        z = self.zone_ignorate
        if not isinstance(z, list):
            return ["Zone da ignorare: forma non riconosciuta."]
        errori: List[str] = []
        for i, poligono in enumerate(z, 1):
            if not isinstance(poligono, (list, tuple)) or len(poligono) < 3:
                errori.append(f"Zona {i}: servono almeno tre punti.")
                continue
            for punto in poligono:
                if (not isinstance(punto, (list, tuple)) or len(punto) != 2
                        or not all(isinstance(c, (int, float))
                                   and not isinstance(c, bool) for c in punto)):
                    errori.append(f"Zona {i}: un punto non e' una coppia di numeri.")
                    break
                if not all(0.0 <= float(c) <= 1.0 for c in punto):
                    errori.append(f"Zona {i}: un punto cade fuori dall'inquadratura "
                                  f"(le coordinate vanno da 0 a 1).")
                    break
        return errori

    def avvertenze(self) -> List[str]:
        a: List[str] = []
        if self.invio_reale and not (self.telegram_token and self.telegram_chat_id):
            a.append("L'invio reale e' acceso ma manca il token o il gruppo Telegram: "
                     "le allerte non partono e nessuno se ne accorge.")
        if not self.invio_reale:
            a.append("L'invio reale e' spento: le allerte restano sul cruscotto e non "
                     "arrivano a nessun telefono.")
        if self.pausa_admin:
            a.append("Le notifiche sono in pausa.")
        if not self.battito:
            a.append("Battito quotidiano spento: se VESTA si ferma, il suo silenzio "
                     "diventa identico a quello di una giornata tranquilla e nessuno "
                     "se ne accorge.")
        if not (0.20 <= self.conf_rilevatore <= 0.30):
            a.append(f"Soglia del singolo fotogramma a {_numero(self.conf_rilevatore)}: "
                     f"la banda giusta e' 0,20-0,30. I falsi allarmi si tolgono con "
                     f"l'aggregazione temporale, non alzando questa.")
        if self.persistenza_k <= 2:
            a.append(f"Bastano {self.persistenza_k} rilevazioni per confermare: "
                     f"piu' allerte premature. Il valore provato e' 3.")
        if self.cooldown_minuti == 0:
            a.append("Nessuna pausa dopo un'allerta: lo stesso incendio manda una "
                     "notifica al minuto finche' si vede.")
        if not self.tiling:
            a.append("Tiling spento: il fumo lontano, che e' quello che interessa, "
                     "diventa pochi pixel e sfugge.")
        return a

    def ripara(self) -> List[str]:
        riparati: List[str] = []
        for campo, (minimo, massimo) in LIMITI.items():
            v = getattr(self, campo)
            nuovo = min(max(v, minimo), massimo)
            if isinstance(v, int) and not isinstance(v, bool):
                nuovo = int(nuovo)
            if nuovo != v:
                setattr(self, campo, nuovo)
                riparati.append(f"{ETICHETTE.get(campo, campo)}: {_numero(v)} "
                                f"-> {_numero(nuovo)}")
        if self.persistenza_n < self.persistenza_k:
            vecchio, self.persistenza_n = self.persistenza_n, self.persistenza_k
            riparati.append(f"{ETICHETTE['persistenza_n']}: {vecchio} -> "
                            f"{self.persistenza_n}")
        return riparati

    def aggiorna(self, dati: Dict[str, Any]) -> List[str]:
        nuovi: Dict[str, Any] = {}
        for chiave, valore in dati.items():
            if chiave not in self.__dataclass_fields__:
                continue
            attuale = getattr(self, chiave)
            try:
                if isinstance(attuale, bool):
                    valore = bool(valore)
                elif isinstance(attuale, int) and not isinstance(attuale, bool):
                    valore = int(valore)
                elif isinstance(attuale, float):
                    valore = float(valore)
                elif isinstance(attuale, str):
                    valore = str(valore)
            except (TypeError, ValueError):
                raise ValueError(f"{ETICHETTE.get(chiave, chiave)}: "
                                 f"'{valore}' non e' un valore valido.")
            if valore != attuale:
                nuovi[chiave] = valore
        if not nuovi:
            return []
        candidata = Config(**{**asdict(self), **nuovi})
        errori = candidata.errori()
        if errori:
            raise ValueError(" ".join(errori))
        for chiave, valore in nuovi.items():
            setattr(self, chiave, valore)
        return sorted(nuovi)

    def lato_analisi_effettivo(self) -> int:
        return self.lato_analisi or lato_analisi_consigliato()

    def pubblica(self) -> Dict[str, Any]:
        d = asdict(self)
        d["telegram_token"] = "***" if self.telegram_token else ""
        d["sorgente"] = maschera_credenziali(self.sorgente)
        d["avvertenze"] = self.avvertenze()
        d["limiti"] = {k: list(v) for k, v in LIMITI.items()}
        return d


def prepara_cartelle() -> None:
    for c in (CARTELLA_DATI, CARTELLA_PESI, CARTELLA_EVIDENZE):
        c.mkdir(parents=True, exist_ok=True)
