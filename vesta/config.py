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
from typing import Any, Dict, List, Optional, Tuple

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

def _numero(v: Any) -> str:
    """Numeri come li scriverebbe un italiano: 0,25 e non 0.25."""
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)


# I limiti dentro cui una configurazione ha senso. Non sono gusto personale:
# fuori di qui il sistema o non parte, o parte disarmato fingendo di vigilare.
# Il caso che ci ha fatto scrivere questa tabella e' persistenza_k=1, che
# spegne l'aggregazione temporale -- l'unica cosa che distingue VESTA da un
# rilevatore che urla a ogni nuvola -- senza che niente lo dica.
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
    "porta":             (1024, 65535),
    "giorni_diagnostica": (7, 3650),
}

# I messaggi d'errore li legge un volontario, non un programmatore.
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
    "porta":             "Porta dell'interfaccia",
    "lato_analisi":      "Lato del buffer di analisi",
    "chiave_accesso":    "Chiave di accesso",
    "giorni_diagnostica": "Giorni di diagnostica da conservare",
}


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

    # --- quanto tenere ------------------------------------------------------
    # Le allerte non si cancellano mai: sono il verbale di cosa ha visto VESTA e
    # quando, ed e' l'unica cosa che si va a rileggere se qualcuno chiede conto
    # di un intervento. Questo numero riguarda solo il resto -- i minuti in cui
    # non c'era niente -- che a 1440 fotogrammi al giorno cresce per sempre.
    giorni_diagnostica: int = 60

    # --- interfaccia --------------------------------------------------------
    porta: int = 8321
    apri_browser: bool = True
    ascolta_lan: bool = False           # True = raggiungibile dagli altri PC
    chiave_accesso: str = ""            # serve per comandare VESTA dalla rete

    # ------------------------------------------------------------------------

    @classmethod
    def carica(cls, percorso: Path = FILE_CONFIG) -> "Config":
        if percorso.exists():
            try:
                dati = json.loads(percorso.read_text(encoding="utf-8"))
                noti = {c for c in cls.__dataclass_fields__}
                config = cls(**{k: v for k, v in dati.items() if k in noti})
            except Exception as exc:
                print(f"[config] {percorso} illeggibile ({exc}), uso i valori predefiniti")
                return cls()
            # Il file lo puo' aver scritto a mano qualcuno, o puo' venire da una
            # versione precedente. Un valore fuori scala non deve poter far
            # partire VESTA disarmata in silenzio: si riporta dentro i limiti e
            # si dice ad alta voce cosa e' stato toccato.
            for riparato in config.ripara():
                print(f"[config] valore fuori scala corretto -- {riparato}")
            return config
        return cls()

    def salva(self, percorso: Path = FILE_CONFIG) -> None:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        percorso.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    # -- validazione ---------------------------------------------------------

    def errori(self) -> List[str]:
        """
        Quello che rende la configurazione impossibile, non solo discutibile.
        Vuoto = si puo' applicare.
        """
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
        # Il conto che nessuno fa: le K rilevazioni arrivano una per ciclo.
        # Con un fotogramma ogni cinque minuti e K=3 servono dieci minuti solo
        # per raccoglierle, e con N=10 si sfiora sempre il limite: l'allerta
        # non scatta mai e il sistema sembra semplicemente "tranquillo".
        minuti_necessari = (self.persistenza_k - 1) * self.intervallo_sec / 60.0
        if minuti_necessari > self.persistenza_n:
            e.append(f"Con un fotogramma ogni {self.intervallo_sec} secondi servono "
                     f"{minuti_necessari:.0f} minuti per raccogliere "
                     f"{self.persistenza_k} rilevazioni, ma la finestra e' di "
                     f"{self.persistenza_n}: nessuna allerta scatterebbe mai. "
                     f"Alza la finestra o accorcia l'intervallo.")
        return e

    def avvertenze(self) -> List[str]:
        """
        Quello che e' legale ma probabilmente non e' quello che volevi.
        L'interfaccia le mostra; non bloccano niente.
        """
        a: List[str] = []
        if self.invio_reale and not (self.telegram_token and self.telegram_chat_id):
            a.append("L'invio reale e' acceso ma manca il token o il gruppo Telegram: "
                     "le allerte non partono e nessuno se ne accorge.")
        if not self.invio_reale:
            a.append("L'invio reale e' spento: le allerte restano sul cruscotto e non "
                     "arrivano a nessun telefono.")
        if self.pausa_admin:
            a.append("Le notifiche sono in pausa.")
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
        if self.ascolta_lan and not self.chiave_accesso:
            a.append("VESTA e' in rete senza chiave d'accesso: dagli altri computer si "
                     "vede lo stato, ma i comandi e le impostazioni sono bloccati.")
        return a

    def ripara(self) -> List[str]:
        """
        Riporta dentro i limiti i valori fuori scala, e dice cosa ha toccato.

        Serve all'avvio: un `config.json` scritto a mano con persistenza_k=1
        spegneva il filtro temporale in silenzio, e VESTA continuava a
        sembrare sana allertando su ogni nuvola. Meglio un sistema che si
        corregge e lo dice, che uno che parte disarmato senza dirlo.
        """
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
        """
        Applica un dizionario parziale (dall'interfaccia). Ritorna i campi
        cambiati.

        Se il risultato sarebbe una configurazione impossibile solleva
        ValueError e **non tocca niente**: una configurazione applicata a
        meta' e' peggio di una rifiutata, perche' nessuno sa piu' in che
        stato e' il sistema.
        """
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
        """Il valore scelto a mano, oppure quello deciso dalla RAM."""
        return self.lato_analisi or lato_analisi_consigliato()

    def pubblica(self) -> Dict[str, Any]:
        """Come sopra ma senza segreti: e' cio' che finisce nell'interfaccia."""
        d = asdict(self)
        d["telegram_token"] = "***" if self.telegram_token else ""
        d["chiave_accesso"] = "***" if self.chiave_accesso else ""
        d["sorgente"] = maschera_credenziali(self.sorgente)
        d["avvertenze"] = self.avvertenze()
        # I limiti viaggiano insieme alla configurazione: l'interfaccia ci
        # scrive i min/max dei campi invece di tenerne una copia sua. Erano gia'
        # divergenti -- il modulo accettava K=1, che qui non esiste piu' -- e due
        # tabelle di limiti che si allontanano sono il modo classico di
        # ritrovarsi con un campo che il motore rifiuta e nessuno sa perche'.
        d["limiti"] = {k: list(v) for k, v in LIMITI.items()}
        return d


def prepara_cartelle() -> None:
    for c in (CARTELLA_DATI, CARTELLA_PESI, CARTELLA_EVIDENZE):
        c.mkdir(parents=True, exist_ok=True)
