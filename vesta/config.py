# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import getpass
import json
import os
import re
import platform
import shutil
import socket
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import percorsi

CARTELLA_DATI = percorsi.cartella_dati()
FILE_CONFIG = CARTELLA_DATI / "config.json"
CARTELLA_PESI = CARTELLA_DATI / "pesi"
CARTELLA_IMMAGINI = CARTELLA_DATI / "immagini"
FILE_DB = CARTELLA_DATI / "vesta.db"
CARTELLA_COPIE = CARTELLA_DATI / "copie"
FILE_LOG = CARTELLA_DATI / "vesta.log"
FILE_MODIFICHE = CARTELLA_DATI / "modifiche.jsonl"
DIMENSIONE_MASSIMA_MODIFICHE = 1_000_000

# revisione e sha256 fissano i pesi misurati: un repository Hugging Face si
# aggiorna sul posto
PESI_DISPONIBILI = {
    "rapid-raccoon": {
        "repo": "pyronear/yolo11s_rapid-raccoon_v8.1.0",
        "revisione": "ca8bc8e730387e131f8ff246f4ed2985831f4ce5",
        "sha256": "77bb91413277893ff70c2e57df3aad5e6d2cf40d989bea689f6b7b252b705976",
        "onnx": "onnx_cpu.tar.gz",
        "risoluzione_inferenza": 1024,
        "nota": "rilascio stabile più recente, buon equilibrio",
    },
    "sensitive": {
        "repo": "pyronear/yolo11s_sensitive-detector",
        "revisione": "3df695158beed0a34e2f5a48245773fd9855ddd6",
        "sha256": "4c9f243705a301abf76ef62803e158c8c47bf932f0c7f942816bef72660a6b40",
        "onnx": "onnx_cpu.tar.gz",
        "risoluzione_inferenza": 1024,
        "nota": "più sensibile, con più falsi positivi: adatto solo con la conferma temporale attiva",
    },
    "nimble-narwhal": {
        "repo": "pyronear/yolo11s_nimble-narwhal_v6.0.0",
        "onnx": "onnx_cpu.tar.gz",
        "risoluzione_inferenza": 1024,
        "nota": "rilascio precedente; dal 01/11/2026 il repository non è più accessibile",
    },
}
PESI_PREDEFINITI = "rapid-raccoon"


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


# l'errore di rete di requests riporta l'URL intero, e l'URL delle API di
# Telegram contiene il token del bot: /bot123456:AA.../sendMessage
_TOKEN_TELEGRAM = re.compile(r"bot\d+:[A-Za-z0-9_-]+")


# ogni percorso che stampa una sorgente o una risposta passa di qui
def maschera_credenziali_nel_testo(testo: str) -> str:
    testo = _URL_CON_CREDENZIALI.sub(lambda m: f"{m.group(1)}{m.group(2)}:***@", testo)
    return _TOKEN_TELEGRAM.sub("bot***", testo)


def ram_totale_gb() -> float:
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


def avvio_sistema() -> Optional[datetime]:
    try:
        import ctypes
        k32 = ctypes.windll.kernel32                                  # type: ignore
        k32.GetTickCount64.restype = ctypes.c_uint64
        return datetime.now() - timedelta(milliseconds=k32.GetTickCount64())
    except Exception:
        pass
    try:
        with open("/proc/uptime", encoding="ascii") as f:
            return datetime.now() - timedelta(seconds=float(f.read().split()[0]))
    except Exception:
        return None


def larghezza_analisi_consigliata() -> int:
    # la larghezza cambia gli incendi confermati, non solo la RAM (docs/MISURE.md):
    # dodici fotogrammi a 2048 px occupano fino a 100 MB per telecamera
    ram = ram_totale_gb()
    if not ram:
        return 960
    if ram < 5.0:
        return 640
    return 960 if ram < 7.5 else 2048


def revisione() -> Optional[str]:
    # nell'eseguibile non c'è nessuna .git: la build scrive vesta/_revisione_build.py,
    # e senza quel file la cronologia non saprebbe dire quale VESTA ha prodotto un evento
    try:
        from ._revisione_build import REVISIONE
        if REVISIONE:
            return REVISIONE
    except Exception:
        pass
    return revisione_da_git(Path(__file__).resolve().parent.parent)


def revisione_da_git(radice: Path) -> Optional[str]:
    try:
        cartella = radice / ".git"
        if cartella.is_file():
            # in un git worktree .git è un file "gitdir: <percorso>"; i rami stanno
            # nella cartella comune indicata da commondir, HEAD resta nel worktree
            riga = cartella.read_text(encoding="utf-8").splitlines()[0]
            if not riga.startswith("gitdir:"):
                return None
            cartella = radice / riga[len("gitdir:"):].strip()
        comune = cartella
        if (cartella / "commondir").is_file():
            comune = cartella / (cartella / "commondir").read_text(encoding="utf-8").strip()
        testa = (cartella / "HEAD").read_text(encoding="utf-8").strip()
        if testa.startswith("ref: "):
            nome = testa[5:]
            rif = comune / nome
            if rif.is_file():
                return rif.read_text(encoding="utf-8").strip()[:7] or None
            for riga in (comune / "packed-refs").read_text(encoding="utf-8").splitlines():
                if riga.endswith(" " + nome):
                    return riga.split(" ", 1)[0][:7]
            return None
        return testa[:7] or None
    except Exception:
        return None


def percorso_pesi_configurati(config: "Config") -> Optional[Path]:
    if config.pesi_personalizzati:
        p = Path(config.pesi_personalizzati)
        if p.exists():
            return p
    voce = PESI_DISPONIBILI.get(config.pesi, {})
    nome = voce.get("onnx")
    if not nome:
        return None
    candidato = CARTELLA_PESI / config.pesi / nome
    if candidato.exists():
        return candidato
    for p in sorted(CARTELLA_PESI.glob("**/*")):
        if percorsi.file_di_pesi(p):
            return p
    # ultimi di proposito: chi riaddestra il modello non deve ricompilare niente,
    # e i pesi nel pacchetto sono la riserva dell'exe: senza, il rilevatore
    # diventa simulato e la finestra sembra sorvegliare
    return percorsi.pesi_inclusi()


def rimedio_pesi_mancanti() -> str:
    if percorsi.compilato():
        return "Reinstallare VESTA: i pesi sono inclusi nel programma di installazione."
    return "Scaricare i pesi con <code>vesta.py scarica --pesi</code>."


def diagnostica(config: Optional["Config"] = None) -> Dict[str, Any]:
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
        "computer": socket.gethostname(),
        "sistema": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "cpu_core": os.cpu_count(),
        "ram_gb": round(ram_totale_gb(), 1) or None,
        "moduli": {
            "opencv": _versione("cv2"),
            "numpy": _versione("numpy"),
            "onnxruntime": _versione("onnxruntime"),
            "PySide6": _versione("PySide6"),
            # non serve ad analizzare ma a spedire: senza, l'allerta non parte
            # e nel pacchetto compilato è una libreria che si può escludere
            # per sbaglio
            "requests": _versione("requests"),
        },
        "larghezza_analisi_consigliata": larghezza_analisi_consigliata(),
        # i pesi che verranno caricati, non i file sul disco: nel pacchetto
        # compilato non stanno in VESTA-dati
        "pesi": str(_pesi_in_uso(config) or ""),
        "accesso_automatico": _accesso_automatico(),
    }


def _accesso_automatico() -> Optional[str]:
    # su Windows senza accesso automatico l'avvio automatico non basta: dopo
    # un'interruzione di corrente il PC resta alla password e VESTA non parte
    from .accesso_automatico import stato_corrente
    try:
        stato = stato_corrente()
    except Exception as exc:
        return f"non leggibile: {type(exc).__name__}"
    return stato.descrizione() if stato is not None else None


def _pesi_in_uso(config: Optional["Config"]) -> Optional[Path]:
    # chi ha già una Config la passa: Config.carica() non è in sola lettura,
    # se il config.json è rotto e c'è un .bak lo riscrive. Va bene da riga di
    # comando, non da una pagina dell'interfaccia che voleva solo guardare
    try:
        return percorso_pesi_configurati(config if config is not None else Config.carica())
    except Exception:
        return None


def _formatta_numero(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:g}".replace(".", ",")
    return str(v)


LIMITI: Dict[str, Tuple[float, float]] = {
    "intervallo_secondi":       (10, 3600),
    "risoluzione_inferenza":    (320, 2048),
    "soglia_inferenza":         (0.01, 0.90),
    "soglia_iou":               (0.0, 1.0),
    "lato_tassello":            (256, 1536),
    "persistenza_k":            (2, 20),
    "persistenza_n":            (2, 240),
    "soglia_rilevamento":       (0.01, 0.99),
    "soglia_verifica":          (0.0, 1.0),
    "scadenza_verifica":        (0, 60),
    "pausa_allerte_minuti":     (0, 720),
    "giorni_conservazione":     (7, 3650),
    "ora_rapporto_giornaliero": (0, 23),
}

# la verifica temporale non è solo attiva o spenta: su una telecamera dove non
# rileva variazioni (bianco e nero, pennacchio chiaro nella foschia) il veto
# 'statico' non scade mai, e sono i due modi non predefiniti a scavalcarlo
MODI_VERIFICA: Dict[str, str] = {
    "richiesta": "richiesta: l'allerta parte solo se la verifica conferma, "
                 "o se scade dopo aver misurato una variazione",
    "scadenza_anche_statico": "la scadenza vale anche quando la verifica non "
                              "rileva variazioni",
    "disattivata": "disattivata: basta la persistenza",
}

LIMITI_TELECAMERA: Dict[str, Tuple[float, float]] = {
    "campo_visivo_gradi": (1.0, 180.0),
    "azimut_centro":      (0.0, 360.0),
}

ETICHETTE: Dict[str, str] = {
    "intervallo_secondi":       "Intervallo fra i fotogrammi (secondi)",
    "risoluzione_inferenza":    "Risoluzione di inferenza (px)",
    "soglia_inferenza":         "Soglia di inferenza",
    "soglia_iou":               "Soglia IoU",
    "lato_tassello":            "Lato del tassello (px)",
    "analisi_a_tasselli":       "Analisi a tasselli",
    "persistenza_k":            "Rilevamenti per la conferma (K)",
    "persistenza_n":            "Finestra di conferma in minuti (N)",
    "soglia_rilevamento":       "Soglia di rilevamento",
    "soglia_verifica":          "Soglia della verifica temporale",
    "scadenza_verifica":        "Scadenza della verifica temporale (minuti)",
    "modo_verifica":            "Verifica temporale",
    "pausa_allerte_minuti":     "Pausa dopo un'allerta (minuti)",
    "campo_visivo_gradi":       "Campo visivo (gradi)",
    "azimut_centro":            "Azimut del centro dell'inquadratura (gradi)",
    "latitudine":               "Latitudine della telecamera",
    "longitudine":              "Longitudine della telecamera",
    "larghezza_analisi":        "Larghezza di analisi (px)",
    "giorni_conservazione":     "Giorni di conservazione",
    "ora_rapporto_giornaliero": "Ora del rapporto giornaliero",
    "rapporto_giornaliero":     "Rapporto giornaliero",
}


# misurate su 30 incendi FIgLib (docs/MISURE.md): l'interfaccia le tiene chiuse
# sotto Avanzate, chiede conferma prima di salvarle e il rapporto giornaliero ne
# segnala ogni modifica. Un parametro nuovo che cambia il rilevamento va qui
CHIAVI_AVANZATE = (
    "intervallo_secondi", "analisi_a_tasselli", "lato_tassello", "risoluzione_inferenza",
    "soglia_inferenza", "soglia_iou", "persistenza_k", "persistenza_n",
    "soglia_rilevamento", "soglia_verifica", "scadenza_verifica", "modo_verifica",
    "pausa_allerte_minuti", "larghezza_analisi", "pesi", "pesi_personalizzati",
)
CHIAVI_AVANZATE_TELECAMERA = ("modo_verifica", "intervallo_secondi", "allerte_sospese_al_buio")
CHIAVI_SEGRETE = ("telegram_token", "url_controllo_esterno")

NOMI_LEGGIBILI: Dict[str, str] = {
    **ETICHETTE,
    "postazione": "Nome della postazione",
    "telegram_token": "Token del bot Telegram",
    "telegram_chat_id": "Chat ID Telegram",
    "invio_attivo": "Invio delle allerte su Telegram",
    "notifiche_sospese": "Notifiche sospese",
    "url_controllo_esterno": "Indirizzo del controllo esterno",
    "pesi": "Pesi del modello",
    "pesi_personalizzati": "Pesi personalizzati",
    "nome": "Nome",
    "sorgente": "Sorgente",
    "attiva": "Attiva",
    "zone_escluse": "Zone escluse",
    "allerte_sospese_al_buio": "Allerte sospese con il buio",
    "telecamera": "Telecamera",
}


# nomi usati fino alla 2.0.10: senza questa tabella un config.json scritto
# prima dell'aggiornamento torna ai valori di serie su soglie, Telegram e
# calibrazione, e nessuno se ne accorge
CHIAVI_TELECAMERA_RINOMINATE: Dict[str, str] = {
    "fov_gradi": "campo_visivo_gradi",
    "zone_ignorate": "zone_escluse",
}

CHIAVI_RINOMINATE: Dict[str, str] = {
    "intervallo_sec": "intervallo_secondi",
    "imgsz": "risoluzione_inferenza",
    "conf_rilevatore": "soglia_inferenza",
    "iou": "soglia_iou",
    "tiling": "analisi_a_tasselli",
    "tile_lato": "lato_tassello",
    "lato_analisi": "larghezza_analisi",
    "soglia_modello_a": "soglia_rilevamento",
    "soglia_verifica_b": "soglia_verifica",
    "scadenza_verifica_b": "scadenza_verifica",
    "cooldown_minuti": "pausa_allerte_minuti",
    "pausa_admin": "notifiche_sospese",
    "invio_reale": "invio_attivo",
    "battito": "rapporto_giornaliero",
    "battito_ora": "ora_rapporto_giornaliero",
    "giorni_diagnostica": "giorni_conservazione",
    "pesi_personali": "pesi_personalizzati",
    **CHIAVI_TELECAMERA_RINOMINATE,
}


def rinomina_chiavi(dati: Dict[str, Any], mappa: Dict[str, str]) -> Dict[str, Any]:
    # se un file ha sia il nome vecchio sia il nuovo vince il nuovo: è quello
    # che l'interfaccia ha scritto per ultimo
    nuovi = dict(dati)
    for vecchia, nuova in mappa.items():
        if vecchia in nuovi:
            valore = nuovi.pop(vecchia)
            nuovi.setdefault(nuova, valore)
    return nuovi


MAX_TELECAMERE = 6


@dataclass
class Telecamera:
    nome: str = "Telecamera 1"
    sorgente: str = "0"
    attiva: bool = True
    campo_visivo_gradi: float = 60.0
    azimut_centro: float = 0.0
    # None, non 0.0: (0, 0) è un punto vero in mezzo all'Atlantico, e una
    # telecamera non calibrata manderebbe la squadra lì
    latitudine: Optional[float] = None
    longitudine: Optional[float] = None
    zone_escluse: List[List[List[float]]] = field(default_factory=list)
    allerte_sospese_al_buio: bool = False
    # None vale "come l'impostazione generale": un config.json scritto prima
    # resta identico, e su una postazione con due telecamere spegnere la verifica
    # su un preset FireWeb non la spegne anche sulla telecamera della sede
    modo_verifica: Optional[str] = None
    intervallo_secondi: Optional[int] = None

    def posizione(self) -> Optional[Tuple[float, float]]:
        if self.latitudine is None or self.longitudine is None:
            return None
        return (float(self.latitudine), float(self.longitudine))

    @classmethod
    def da_dizionario(cls, dati: Any) -> "Telecamera":
        if isinstance(dati, Telecamera):
            return dati
        if not isinstance(dati, dict):
            return cls()
        dati = rinomina_chiavi(dati, CHIAVI_TELECAMERA_RINOMINATE)
        noti = {c for c in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in dati.items() if k in noti})

    def dati_mascherati(self) -> Dict[str, Any]:
        d = asdict(self)
        d["sorgente"] = maschera_credenziali(self.sorgente)
        return d


@dataclass
class Config:
    postazione: str = "VAB sez. C.M. - sede"

    telecamere: List[Telecamera] = field(default_factory=lambda: [Telecamera()])
    intervallo_secondi: int = 60

    pesi: str = PESI_PREDEFINITI
    pesi_personalizzati: str = ""

    risoluzione_inferenza: int = 1024
    soglia_inferenza: float = 0.20
    soglia_iou: float = 0.01
    analisi_a_tasselli: bool = False
    lato_tassello: int = 640
    larghezza_analisi: int = 0

    persistenza_k: int = 3
    persistenza_n: int = 10
    soglia_rilevamento: float = 0.30
    soglia_verifica: float = 0.55
    scadenza_verifica: int = 5
    modo_verifica: str = "richiesta"
    pausa_allerte_minuti: int = 15

    telegram_token: str = ""
    telegram_chat_id: str = ""
    notifiche_sospese: bool = False
    invio_attivo: bool = False

    rapporto_giornaliero: bool = True
    ora_rapporto_giornaliero: int = 8
    # indirizzo di controllo di un servizio esterno (Healthchecks.io): chi lo
    # conosce può far risultare VESTA viva o guasta, quindi si tratta come il token
    url_controllo_esterno: str = ""

    giorni_conservazione: int = 60

    # la scrive la configurazione guidata. Da sola non basta: un config.json di
    # prima non la contiene e ha già una telecamera, vedi da_configurare()
    configurazione_completata: bool = False


    def __post_init__(self) -> None:
        self.telecamere = [Telecamera.da_dizionario(t) for t in (self.telecamere or [])]
        if not self.telecamere:
            self.telecamere = [Telecamera()]

    def telecamere_attive(self) -> List[Telecamera]:
        return [t for t in self.telecamere if t.attiva]

    def telecamera(self, nome: str) -> Optional[Telecamera]:
        for t in self.telecamere:
            if t.nome == nome:
                return t
        return None

    @classmethod
    def _da_file(cls, percorso: Path) -> "Config":
        dati = json.loads(percorso.read_text(encoding="utf-8"))
        if isinstance(dati, dict):
            dati = rinomina_chiavi(dati, CHIAVI_RINOMINATE)
        noti = {c for c in cls.__dataclass_fields__}
        campi = {k: v for k, v in dati.items() if k in noti}
        # un config.json scritto prima delle più telecamere ha i campi piatti e
        # nessuna lista: senza questa migrazione l'utente perde la telecamera,
        # l'azimut di calibrazione e le zone che aveva già tarato
        grezze = dati.get("telecamere")
        if not isinstance(grezze, list) or not grezze:
            grezze = [{k: dati[k] for k in
                       ("sorgente", "campo_visivo_gradi", "azimut_centro", "zone_escluse")
                       if k in dati}]
        campi["telecamere"] = [Telecamera.da_dizionario(t) for t in grezze] or [Telecamera()]
        return cls(**campi)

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
                        print(f"[config] {percorso.name} non leggibile ({exc}): "
                              f"ripristinato da {riserva.name}")
                        config.salva(percorso)
                        return config
                    except Exception:
                        pass
                print(f"[config] {percorso} non leggibile ({exc}) e nessuna copia "
                      f"valida: si usano i valori predefiniti. Vanno reinseriti "
                      f"telecamere, Telegram e calibrazione.")
                return cls()
            for corretto in config.correggi_fuori_scala():
                print(f"[config] valore fuori scala corretto: {corretto}")
            return config
        return cls()

    def salva(self, percorso: Path = FILE_CONFIG, origine: str = "") -> None:
        modifiche = self._modifiche_rispetto_al_file(percorso)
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
        # rinomina atomica: un blackout a metà non lascia un config.json mozzo
        os.replace(temporaneo, percorso)
        if modifiche:
            registra_modifiche(percorso.with_name(FILE_MODIFICHE.name), modifiche, origine)

    def _modifiche_rispetto_al_file(self, percorso: Path) -> List[Dict[str, Any]]:
        # il confronto è con il file e non con la Config in memoria: così il
        # registro vale per ogni punto che salva, anche quelli che modificano la
        # Config sul posto, come Sospendi notifiche
        if not percorso.exists():
            return []
        try:
            return differenze(Config._da_file(percorso), self)
        except Exception as exc:
            print(f"[config] modifiche non confrontabili con {percorso.name}: {exc}")
            return []


    def errori(self) -> List[str]:
        e: List[str] = []
        for campo, (minimo, massimo) in LIMITI.items():
            v = getattr(self, campo)
            if not (minimo <= v <= massimo):
                e.append(f"{ETICHETTE.get(campo, campo)}: {_formatta_numero(v)} è fuori "
                         f"dall'intervallo {_formatta_numero(minimo)}-{_formatta_numero(massimo)}.")
        if self.larghezza_analisi and not (320 <= self.larghezza_analisi <= 2048):
            e.append(f"{ETICHETTE['larghezza_analisi']}: {self.larghezza_analisi} non è valida "
                     f"(0 per la scelta automatica in base alla RAM, oppure 320-2048).")
        if self.persistenza_n < self.persistenza_k:
            e.append(f"Richiesti {self.persistenza_k} rilevamenti entro "
                     f"{self.persistenza_n} minuti: la finestra è più corta del "
                     f"numero di conferme e nessuna allerta può scattare.")
        for t in self.telecamere:
            v = t.intervallo_secondi
            minimo, massimo = LIMITI["intervallo_secondi"]
            if v is not None and not (minimo <= v <= massimo):
                e.append(f"{t.nome}: {ETICHETTE['intervallo_secondi'].lower()} {v} è "
                         f"fuori dall'intervallo {minimo}-{massimo}.")
        for intervallo in sorted({self.intervallo_di(t) for t in self.telecamere}
                                 | {self.intervallo_secondi}):
            minuti_necessari = (self.persistenza_k - 1) * intervallo / 60.0
            if minuti_necessari > self.persistenza_n:
                e.append(f"Con un fotogramma ogni {intervallo} secondi servono "
                         f"{minuti_necessari:.0f} minuti per raccogliere "
                         f"{self.persistenza_k} rilevamenti, ma la finestra è di "
                         f"{self.persistenza_n}: nessuna allerta può scattare. "
                         f"Allungare la finestra o ridurre l'intervallo.")
        modi = [("", self.modo_verifica)] + [(f"{t.nome}: ", t.modo_verifica)
                                             for t in self.telecamere if t.modo_verifica]
        for prefisso, modo in modi:
            if modo not in MODI_VERIFICA:
                e.append(f"{prefisso}{ETICHETTE['modo_verifica']}: '{modo}' non è un "
                         f"valore valido ({', '.join(MODI_VERIFICA)}).")
            # senza la verifica temporale l'unica difesa dal cespuglio è lo scarto
            # dell'oggetto fermo, che valuta da tre riquadri in su: a K=2 la
            # persistenza conferma prima, e un riquadro immobile genera un'allerta
            elif modo != "richiesta" and self.persistenza_k < 3:
                e.append(f"{prefisso}{ETICHETTE['modo_verifica']} '{modo}' con "
                         f"{ETICHETTE['persistenza_k'].lower()} a {self.persistenza_k}: "
                         f"servono almeno 3 rilevamenti, altrimenti lo scarto degli "
                         f"oggetti fermi non fa in tempo a intervenire e un cespuglio "
                         f"genera un'allerta.")
        e += self._errori_telecamere()
        return e

    def _errori_telecamere(self) -> List[str]:
        e: List[str] = []
        if not self.telecamere:
            return ["Nessuna telecamera configurata."]
        if len(self.telecamere) > MAX_TELECAMERE:
            e.append(f"Telecamere: {len(self.telecamere)} configurate, il massimo "
                     f"è {MAX_TELECAMERE}.")
        visti: Dict[str, int] = {}
        for i, t in enumerate(self.telecamere, 1):
            etichetta = t.nome or f"Telecamera {i}"
            if not (t.nome or "").strip():
                e.append(f"Telecamera {i}: nome mancante. Il nome identifica la "
                         f"telecamera nelle allerte.")
            if not (t.sorgente or "").strip():
                e.append(f"{etichetta}: sorgente mancante.")
            visti[t.nome] = visti.get(t.nome, 0) + 1
            for campo, (minimo, massimo) in LIMITI_TELECAMERA.items():
                v = getattr(t, campo)
                if not (minimo <= v <= massimo):
                    e.append(f"{etichetta}, {ETICHETTE.get(campo, campo)}: "
                             f"{_formatta_numero(v)} è fuori dall'intervallo "
                             f"{_formatta_numero(minimo)}-{_formatta_numero(massimo)}.")
            e += [f"{etichetta}: {riga}" for riga in _errori_zone(t.zone_escluse)]
            e += [f"{etichetta}: {riga}" for riga in _errori_posizione(t)]
        for nome, quante in visti.items():
            if quante > 1:
                e.append(f"Il nome '{nome}' è usato da {quante} telecamere: nelle "
                         f"allerte e nello storico non si distinguerebbero.")
        if not self.telecamere_attive():
            e.append("Nessuna telecamera attiva.")
        return e

    def avvertenze(self) -> List[str]:
        a: List[str] = []
        if self.invio_attivo and not (self.telegram_token and self.telegram_chat_id):
            a.append("Invio attivo ma token o chat Telegram mancanti: le allerte non "
                     "vengono recapitate.")
        if not self.invio_attivo:
            a.append("Invio disattivato: le allerte restano nell'interfaccia e non "
                     "vengono inviate su Telegram.")
        if self.notifiche_sospese:
            a.append("Notifiche sospese.")
        if not self.rapporto_giornaliero:
            a.append("Rapporto giornaliero disattivato: se VESTA si ferma, l'assenza "
                     "di messaggi non si distingue da una giornata senza allerte.")
        if not (0.20 <= self.soglia_inferenza <= 0.30):
            a.append(f"Soglia di inferenza a {_formatta_numero(self.soglia_inferenza)}: "
                     f"l'intervallo consigliato è 0,20-0,30. I falsi allarmi si "
                     f"riducono con la conferma temporale, non alzando questa soglia.")
        if self.soglia_rilevamento < 0.20:
            a.append(f"Soglia di rilevamento a {_formatta_numero(self.soglia_rilevamento)}: "
                     f"sotto 0,20 quasi ogni sasso diventa un rilevamento, e su un "
                     f"oggetto fermo la persistenza finisce per confermarlo. "
                     f"Il valore predefinito è 0,30.")
        if self.persistenza_k <= 2:
            a.append(f"Conferma con {self.persistenza_k} rilevamenti: aumentano le "
                     f"allerte premature. Il valore predefinito è 3.")
        if self.pausa_allerte_minuti == 0:
            a.append("Pausa dopo l'allerta a zero: lo stesso incendio genera una "
                     "notifica al minuto finché resta visibile.")
        def dove(modo: str) -> str:
            nomi = [t.nome for t in self.telecamere if self.modo_verifica_di(t) == modo]
            if len(nomi) == len(self.telecamere):
                return ""
            return f" (telecamere: {', '.join(nomi)})"
        modi = {self.modo_verifica_di(t) for t in self.telecamere} or {self.modo_verifica}
        if "disattivata" in modi:
            a.append(f"Verifica temporale disattivata{dove('disattivata')}: l'allerta parte appena la "
                     "persistenza conferma. Restano il filtro K di N e lo scarto "
                     "degli oggetti fermi, non il controllo che la regione cresca "
                     "e salga. Da usare solo dove la verifica non può funzionare, "
                     "e con i falsi allarmi misurati sulle immagini della "
                     "postazione.")
        if "scadenza_anche_statico" in modi:
            a.append(f"La scadenza della verifica temporale{dove('scadenza_anche_statico')} "
                     "vale anche quando la verifica non rileva variazioni: un cespuglio o un tetto "
                     "confermati dalla persistenza generano un'allerta dopo "
                     f"{self.scadenza_verifica} cicli.")
        if self.analisi_a_tasselli:
            a.append("Analisi a tasselli attiva: alla soglia predefinita, su 30 incendi "
                     "FIgLib ne rileva 19 invece di 22, con 2,7 volte i falsi positivi "
                     "del rilevatore su cielo sereno e 13 volte il calcolo. Dal "
                     "02/11/2026 è spenta per impostazione predefinita.")
        return a

    def correggi_fuori_scala(self) -> List[str]:
        corretti: List[str] = []
        for campo, (minimo, massimo) in LIMITI.items():
            v = getattr(self, campo)
            nuovo = min(max(v, minimo), massimo)
            if isinstance(v, int) and not isinstance(v, bool):
                nuovo = int(nuovo)
            if nuovo != v:
                setattr(self, campo, nuovo)
                corretti.append(f"{ETICHETTE.get(campo, campo)}: {_formatta_numero(v)} "
                                f"-> {_formatta_numero(nuovo)}")
        if self.persistenza_n < self.persistenza_k:
            vecchio, self.persistenza_n = self.persistenza_n, self.persistenza_k
            corretti.append(f"{ETICHETTE['persistenza_n']}: {vecchio} -> "
                            f"{self.persistenza_n}")
        for i, t in enumerate(self.telecamere, 1):
            etichetta = t.nome or f"Telecamera {i}"
            for campo, (minimo, massimo) in LIMITI_TELECAMERA.items():
                v = getattr(t, campo)
                nuovo = min(max(v, minimo), massimo)
                if nuovo != v:
                    setattr(t, campo, nuovo)
                    corretti.append(f"{etichetta}, {ETICHETTE.get(campo, campo)}: "
                                    f"{_formatta_numero(v)} -> {_formatta_numero(nuovo)}")
        return corretti

    def aggiorna(self, dati: Dict[str, Any]) -> List[str]:
        nuovi: Dict[str, Any] = {}
        for chiave, valore in dati.items():
            if chiave not in self.__dataclass_fields__:
                continue
            attuale = getattr(self, chiave)
            if chiave == "telecamere":
                elenco = [Telecamera.da_dizionario(t) for t in (valore or [])]
                if elenco != attuale:
                    nuovi[chiave] = elenco
                continue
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
                                 f"'{valore}' non è un valore valido.")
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

    def modo_verifica_di(self, telecamera: Optional["Telecamera"]) -> str:
        if telecamera is not None and telecamera.modo_verifica:
            return telecamera.modo_verifica
        return self.modo_verifica

    def intervallo_di(self, telecamera: Optional["Telecamera"]) -> int:
        if telecamera is not None and telecamera.intervallo_secondi:
            return int(telecamera.intervallo_secondi)
        return self.intervallo_secondi

    def larghezza_analisi_effettiva(self) -> int:
        return self.larghezza_analisi or larghezza_analisi_consigliata()

    def dati_mascherati(self) -> Dict[str, Any]:
        d = asdict(self)
        d["telegram_token"] = "***" if self.telegram_token else ""
        d["url_controllo_esterno"] = "***" if self.url_controllo_esterno else ""
        d["telecamere"] = [t.dati_mascherati() for t in self.telecamere]
        d["avvertenze"] = self.avvertenze()
        d["limiti"] = {k: list(v) for k, v in {**LIMITI, **LIMITI_TELECAMERA}.items()}
        return d


def _valore_registrato(chiave: str, valore: Any) -> Any:
    if chiave == "sorgente":
        return maschera_credenziali(str(valore))
    if chiave == "zone_escluse":
        return len(valore or [])
    return valore


def differenze(prima: Config, dopo: Config) -> List[Dict[str, Any]]:
    voci: List[Dict[str, Any]] = []
    for chiave in dopo.__dataclass_fields__:
        if chiave in ("telecamere", "configurazione_completata"):
            continue
        a, b = getattr(prima, chiave), getattr(dopo, chiave)
        if a == b:
            continue
        if chiave in CHIAVI_SEGRETE:
            a, b = ("impostato" if a else "vuoto"), ("cambiato" if a and b else
                                                     "impostato" if b else "cancellato")
        voci.append({"chiave": chiave, "prima": a, "dopo": b,
                     "avanzata": chiave in CHIAVI_AVANZATE})
    vecchie = {t.nome: t for t in prima.telecamere}
    nuove = {t.nome: t for t in dopo.telecamere}
    for nome in vecchie.keys() - nuove.keys():
        voci.append({"chiave": "telecamera", "telecamera": nome, "prima": "presente",
                     "dopo": "rimossa", "avanzata": False})
    for nome, t in nuove.items():
        if nome not in vecchie:
            voci.append({"chiave": "telecamera", "telecamera": nome, "prima": "assente",
                         "dopo": f"aggiunta ({maschera_credenziali(t.sorgente)})",
                         "avanzata": False})
            continue
        a, b = asdict(vecchie[nome]), asdict(t)
        for campo in b:
            if campo != "nome" and a.get(campo) != b[campo]:
                voci.append({"chiave": campo, "telecamera": nome,
                             "prima": _valore_registrato(campo, a.get(campo)),
                             "dopo": _valore_registrato(campo, b[campo]),
                             "avanzata": campo in CHIAVI_AVANZATE_TELECAMERA})
    return voci


def registra_modifiche(percorso: Path, modifiche: List[Dict[str, Any]], origine: str = "") -> None:
    # un registro che non si scrive non deve impedire di salvare le impostazioni:
    # la configurazione è già sul disco quando si arriva qui
    try:
        try:
            utente = getpass.getuser()
        except Exception:
            utente = ""
        voce = {"istante": datetime.now().isoformat(timespec="seconds"), "utente": utente,
                "computer": socket.gethostname(), "origine": origine,
                "modifiche": modifiche}
        with open(percorso, "a", encoding="utf-8") as f:
            f.write(json.dumps(voce, ensure_ascii=False, default=str) + "\n")
        if percorso.stat().st_size > DIMENSIONE_MASSIMA_MODIFICHE:
            righe = percorso.read_text(encoding="utf-8").splitlines()
            temporaneo = percorso.with_name(percorso.name + ".tmp")
            temporaneo.write_text("\n".join(righe[len(righe) // 2:]) + "\n", encoding="utf-8")
            os.replace(temporaneo, percorso)
    except Exception as exc:
        print(f"[config] registro delle modifiche non scritto: {exc}")


def leggi_modifiche(dal: Optional[datetime] = None, al: Optional[datetime] = None,
                    percorso: Optional[Path] = None) -> List[Dict[str, Any]]:
    percorso = percorso or FILE_MODIFICHE
    try:
        righe = percorso.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    voci = []
    for riga in righe:
        try:
            voce = json.loads(riga)
            istante = datetime.fromisoformat(voce["istante"])
        except (ValueError, KeyError, TypeError):
            continue
        if (dal is None or istante >= dal) and (al is None or istante < al):
            voci.append(voce)
    return voci


def _valore_leggibile(valore: Any) -> str:
    if isinstance(valore, bool):
        return "sì" if valore else "no"
    if valore is None:
        return "come l'impostazione generale"
    if valore == "":
        return "vuoto"
    return _formatta_numero(valore)


def descrivi_modifica(modifica: Dict[str, Any]) -> str:
    chiave = str(modifica.get("chiave"))
    telecamera = modifica.get("telecamera")
    prima, dopo = modifica.get("prima"), modifica.get("dopo")
    if chiave == "telecamera":
        return f"{telecamera}: {dopo}"
    nome = NOMI_LEGGIBILI.get(chiave, chiave.replace("_", " "))
    if chiave in CHIAVI_SEGRETE:
        testo = f"{nome} {dopo}"
    elif chiave == "zone_escluse":
        testo = f"{nome}: {prima} → {dopo}"
    else:
        testo = f"{nome}: {_valore_leggibile(prima)} → {_valore_leggibile(dopo)}"
    return f"{telecamera}, {testo[0].lower()}{testo[1:]}" if telecamera else testo


# la telecamera predefinita è la webcam "0": al primo avvio VESTA sorvegliava
# quella del portatile, o andava in GUASTO dove non c'è. Chi ha scelto davvero
# la webcam nella configurazione guidata ha la stessa telecamera, per questo
# serve anche configurazione_completata
def da_configurare(config: Config) -> bool:
    return not config.configurazione_completata and config.telecamere == [Telecamera()]


def _errori_posizione(t: "Telecamera") -> List[str]:
    quante = sum(1 for v in (t.latitudine, t.longitudine) if v is not None)
    if quante == 0:
        return []
    if quante == 1:
        return ["latitudine e longitudine vanno indicate entrambe."]
    e: List[str] = []
    for campo, limite in (("latitudine", 90.0), ("longitudine", 180.0)):
        v = float(getattr(t, campo))
        if not (-limite <= v <= limite):
            e.append(f"{ETICHETTE[campo]}: {_formatta_numero(v)} è fuori "
                     f"da -{_formatta_numero(limite)}..{_formatta_numero(limite)}.")
    return e


def _errori_zone(z: Any) -> List[str]:
    if not isinstance(z, list):
        return ["Zone escluse: formato non valido."]
    errori: List[str] = []
    for i, poligono in enumerate(z, 1):
        if not isinstance(poligono, (list, tuple)) or len(poligono) < 3:
            errori.append(f"Zona {i}: servono almeno tre punti.")
            continue
        for punto in poligono:
            if (not isinstance(punto, (list, tuple)) or len(punto) != 2
                    or not all(isinstance(c, (int, float))
                               and not isinstance(c, bool) for c in punto)):
                errori.append(f"Zona {i}: un punto non è una coppia di coordinate.")
                break
            if not all(0.0 <= float(c) <= 1.0 for c in punto):
                errori.append(f"Zona {i}: un punto è fuori dall'inquadratura "
                              f"(le coordinate vanno da 0 a 1).")
                break
    return errori


def percorso_immagine(registrato: Optional[str]) -> Optional[Path]:
    # lo storico scritto fino alla 2.0.10 punta a VESTA-dati/evidenze, che
    # crea_cartelle() rinomina: il file è lo stesso, cambia solo la cartella
    if not registrato:
        return None
    percorso = Path(registrato)
    if percorso.exists():
        return percorso
    spostato = CARTELLA_IMMAGINI / percorso.name
    return spostato if spostato.exists() else percorso


def crea_cartelle() -> None:
    # fino alla 2.0.10 la cartella si chiamava "evidenze": se il rinomino non
    # riesce (un file aperto) resta dov'è, e lo storico continua a trovarla
    # perché Storico riscrive i percorsi solo quando la vecchia è sparita
    vecchia = CARTELLA_DATI / "evidenze"
    if vecchia.is_dir() and not CARTELLA_IMMAGINI.exists():
        try:
            vecchia.rename(CARTELLA_IMMAGINI)
        except OSError:
            pass
    for c in (CARTELLA_DATI, CARTELLA_PESI, CARTELLA_IMMAGINI):
        c.mkdir(parents=True, exist_ok=True)
