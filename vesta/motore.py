# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
from datetime import date, datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from . import config as cfgmod
from .config import (Config, Telecamera, CARTELLA_IMMAGINI, FILE_DB, FILE_LOG,
                     percorso_immagine, percorso_pesi_configurati,
                     maschera_credenziali, maschera_credenziali_nel_testo,
                     memoria_processo_mb, avvio_sistema, da_configurare,
                     descrivi_modifica, leggi_modifiche)
from .accesso_automatico import stato_corrente as stato_accesso_automatico
from .notifiche import REINVIO_ENTRO, CodaInvio, NotificatoreTelegram
from .rilevatori import Rilevatore, costruisci_rilevatore
from .sorgenti import FrameNonDisponibile, SorgenteFrame, costruisci_sorgente
from .temporale import (FINESTRA_MINUTI, ZoneEscluse, PipelineTemporale,
                        RilevatoreATasselli, azimut_da_x)

log = logging.getLogger("vesta")

WATCHDOG_CICLI_AVVISO = 3
WATCHDOG_CICLI_PROMEMORIA = 360
MAX_EVENTI_MEMORIA = 300

INTERVALLO_FOTO_SCARTI_MINUTI = 10

# nomi usati fino alla 2.0.10, rinominati all'apertura dello storico
COLONNE_RINOMINATE = {
    "confidenza_a": "confidenza_rilevatore",
    "punteggio_b": "punteggio_verifica",
    "evidenza": "immagine",
}
# il servizio esterno va configurato con un periodo di 5 minuti e un margine di
# almeno 10: un ciclo FireWeb lento non deve bastare a dichiarare VESTA ferma
CONTROLLO_ESTERNO_SECONDI = 300

# oltre questo intervallo dall'avvio di Windows l'avvio di VESTA è manuale,
# non una ripartenza dopo un'interruzione
RIPARTENZA_ENTRO = timedelta(minutes=15)
COPIE_CONSERVATE = 7
REINVIO_OGNI_SECONDI = 120
REINVII_PER_GIRO = 20
_NOME_COPIA = re.compile(r"\d{4}-\d{2}-\d{2}")

STATI_RINOMINATI = {
    "scartato_da_B": "scartato_verifica",
    "mascherato": "zona_esclusa",
    "in_cooldown": "in_pausa",
    "sospeso_admin": "notifica_sospesa",
    "camera_offline": "telecamera_offline",
    "watchdog_allerta": "avviso_watchdog",
    "battito": "rapporto_giornaliero",
}


class Storico:
    def __init__(self, percorso: Path = FILE_DB) -> None:
        self.percorso = Path(percorso)
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._riepilogo_cache: Optional[Tuple[int, float, Dict[str, Any]]] = None
        # con il disco pieno o lo storico bloccato l'esito resta qui: senza, un
        # messaggio già arrivato ripartirebbe ogni due minuti
        self._esiti_da_scrivere: Dict[int, Tuple[Optional[int], Optional[str]]] = {}
        self._crea()

    def _connetti(self) -> sqlite3.Connection:
        c = sqlite3.connect(str(self.percorso), timeout=15)
        c.row_factory = sqlite3.Row
        return c

    def _crea(self) -> None:
        with self._lock, self._connetti() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS eventi (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    istante       TEXT    NOT NULL,
                    stato         TEXT    NOT NULL,
                    allerta       INTEGER NOT NULL DEFAULT 0,
                    confidenza_rilevatore REAL,
                    punteggio_verifica    REAL,
                    conteggio     INTEGER,
                    minuti        REAL,
                    azimut        REAL,
                    bbox          TEXT,
                    metriche      TEXT,
                    immagine      TEXT,
                    consegnato    INTEGER,
                    dettaglio     TEXT,
                    telecamera    TEXT,
                    messaggio     TEXT
                )""")
            # un database scritto da una versione precedente ha colonne con altri
            # nomi o in meno: si rinominano e si aggiungono, non si ricrea la
            # tabella, o si perde lo storico della postazione
            colonne = {r["name"] for r in c.execute("PRAGMA table_info(eventi)")}
            if any(vecchia in colonne for vecchia in COLONNE_RINOMINATE):
                for vecchia, nuova in COLONNE_RINOMINATE.items():
                    if vecchia in colonne and nuova not in colonne:
                        c.execute(f"ALTER TABLE eventi RENAME COLUMN {vecchia} TO {nuova}")
                c.executemany("UPDATE eventi SET stato = ? WHERE stato = ?",
                              [(nuovo, vecchio) for vecchio, nuovo in STATI_RINOMINATI.items()])
            if "telecamera" not in colonne:
                c.execute("ALTER TABLE eventi ADD COLUMN telecamera TEXT")
            # consegnato: 1 consegnato, 0 da consegnare (con il messaggio da
            # ricomporre), NULL nessun messaggio dovuto. Le righe scritte prima
            # non hanno il messaggio e non si reinviano
            if "messaggio" not in colonne:
                c.execute("ALTER TABLE eventi ADD COLUMN messaggio TEXT")
            c.execute("CREATE INDEX IF NOT EXISTS idx_istante ON eventi(istante)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_allerta ON eventi(allerta)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_telecamera ON eventi(telecamera)")

    def registra(self, evento: Dict[str, Any],
                 messaggio: Optional[Dict[str, Any]] = None) -> int:
        istante = evento.get("istante")
        testo_messaggio = None
        if messaggio is not None:
            messaggio.setdefault("creato_il", datetime.now())
            testo_messaggio = json.dumps(
                {k: v for k, v in _serializza(messaggio).items() if k != "id"},
                default=str)
        with self._lock, self._connetti() as c:
            cur = c.execute(
                """INSERT INTO eventi (istante, stato, allerta, confidenza_rilevatore, punteggio_verifica,
                                       conteggio, minuti, azimut, bbox, metriche,
                                       immagine, consegnato, dettaglio, telecamera, messaggio)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    (istante.isoformat() if isinstance(istante, datetime) else str(istante)),
                    evento.get("stato", "?"),
                    1 if evento.get("allerta") else 0,
                    float(evento.get("confidenza_rilevatore") or 0.0),
                    float(evento.get("punteggio_verifica") or 0.0),
                    int(evento.get("conteggio") or 0),
                    float(evento.get("minuti_persistenza") or 0.0),
                    evento.get("azimut"),
                    json.dumps(evento.get("bbox")) if evento.get("bbox") else None,
                    json.dumps(evento.get("metriche_verifica") or {}),
                    evento.get("immagine"),
                    0 if messaggio is not None else None,
                    evento.get("dettaglio"),
                    evento.get("telecamera"),
                    testo_messaggio,
                ),
            )
            self._riepilogo_cache = None
            return int(cur.lastrowid)

    def aggiorna_consegna(self, evento_id: int, consegnato: Optional[bool],
                          dettaglio: Optional[str]) -> None:
        # None lascia il valore che c'è
        valore = None if consegnato is None else (1 if consegnato else 0)
        with self._lock:
            self._esiti_da_scrivere[int(evento_id)] = (valore, dettaglio)
            self._scrivi_esiti()

    def _scrivi_esiti(self) -> None:
        if not self._esiti_da_scrivere:
            return
        with self._connetti() as c:
            c.executemany(
                "UPDATE eventi SET consegnato = COALESCE(?, consegnato), "
                "dettaglio = COALESCE(?, dettaglio) WHERE id = ?",
                [(v, d, i) for i, (v, d) in self._esiti_da_scrivere.items()])
        self._esiti_da_scrivere.clear()

    def da_reinviare(self, dal: datetime, limite: int = REINVII_PER_GIRO) -> List[Dict[str, Any]]:
        with self._lock:
            try:
                self._scrivi_esiti()
            except sqlite3.Error:
                pass
            arrivati = {i for i, (v, _) in self._esiti_da_scrivere.items() if v}
            with self._connetti() as c:
                righe = c.execute(
                    "SELECT id, immagine, messaggio FROM eventi WHERE istante >= ? "
                    "AND consegnato = 0 AND messaggio IS NOT NULL ORDER BY id LIMIT ?",
                    (dal.isoformat(), int(limite))).fetchall()
            righe = [r for r in righe if r["id"] not in arrivati]
        messaggi = []
        for riga in righe:
            try:
                messaggio = json.loads(riga["messaggio"])
            except ValueError:
                continue
            for chiave in ("istante", "creato_il"):
                try:
                    messaggio[chiave] = datetime.fromisoformat(str(messaggio[chiave]))
                except (KeyError, ValueError):
                    pass
            messaggio["id"] = int(riga["id"])
            messaggi.append(messaggio)
        return messaggi

    def non_consegnate(self, dal: datetime, al: datetime = datetime.max) -> int:
        with self._lock, self._connetti() as c:
            return int(c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND istante < ? "
                "AND allerta = 1 AND consegnato = 0 AND messaggio IS NOT NULL",
                (dal.isoformat(), al.isoformat())).fetchone()["n"])

    def ultimo_istante(self, stato: str, consegnato: bool = False) -> Optional[datetime]:
        with self._lock, self._connetti() as c:
            riga = c.execute(
                "SELECT istante FROM eventi WHERE stato = ? "
                + ("AND consegnato = 1 " if consegnato else "")
                + "ORDER BY id DESC LIMIT 1", (stato,)).fetchone()
        if not riga:
            return None
        try:
            return datetime.fromisoformat(str(riga["istante"]))
        except ValueError:
            return None

    def ultimo_istante_prima(self, limite: datetime) -> Optional[datetime]:
        with self._lock, self._connetti() as c:
            riga = c.execute(
                "SELECT istante FROM eventi WHERE istante < ? "
                "ORDER BY istante DESC LIMIT 1", (limite.isoformat(),)).fetchone()
        if not riga:
            return None
        try:
            return datetime.fromisoformat(str(riga["istante"]))
        except ValueError:
            return None

    def per_id(self, evento_id: int) -> Optional[Dict[str, Any]]:
        with self._lock, self._connetti() as c:
            riga = c.execute(
                "SELECT * FROM eventi WHERE id = ?", (int(evento_id),)
            ).fetchone()
        return dict(riga) if riga else None

    def elimina_scaduti(self, giorni: int) -> Dict[str, int]:
        limite = (datetime.now() - timedelta(days=int(giorni))).isoformat()
        with self._lock, self._connetti() as c:
            # i nomi dei file si leggono prima della DELETE: dopo non ci sono più
            da_eliminare = {r["immagine"] for r in c.execute(
                "SELECT immagine FROM eventi "
                "WHERE istante < ? AND allerta = 0 AND immagine IS NOT NULL",
                (limite,)) if r["immagine"]}
            righe = c.execute("DELETE FROM eventi WHERE istante < ? AND allerta = 0",
                              (limite,)).rowcount
            # per nome di file e non per percorso: le righe scritte fino alla
            # 2.0.10 puntano alla cartella "evidenze", e confrontando i percorsi
            # le foto delle allerte vecchie finirebbero cancellate come orfane
            conservate = {Path(r["immagine"]).name for r in c.execute(
                "SELECT immagine FROM eventi WHERE immagine IS NOT NULL") if r["immagine"]}
            self._riepilogo_cache = None
        da_eliminare = {p for p in da_eliminare if Path(p).name not in conservate}

        scadenza = time.time() - int(giorni) * 86400
        if CARTELLA_IMMAGINI.is_dir():
            for f in CARTELLA_IMMAGINI.glob("*.jpg"):
                if f.name not in conservate and f.stat().st_mtime < scadenza:
                    da_eliminare.add(str(f))

        file_eliminati = byte = 0
        for nome in da_eliminare:
            try:
                f = percorso_immagine(nome)
                dimensione = f.stat().st_size
                f.unlink()
            except OSError:
                continue
            file_eliminati += 1
            byte += dimensione

        return {"righe": max(0, righe), "file": file_eliminati, "byte": byte}

    def ultimi(self, limite: int = 100, solo_allerte: bool = False,
               telecamera: Optional[str] = None) -> List[Dict[str, Any]]:
        condizioni, valori = [], []
        if solo_allerte:
            condizioni.append("allerta = 1")
        if telecamera:
            condizioni.append("telecamera = ?")
            valori.append(telecamera)
        dove = ("WHERE " + " AND ".join(condizioni)) if condizioni else ""
        with self._lock, self._connetti() as c:
            righe = c.execute(
                f"SELECT * FROM eventi {dove} ORDER BY id DESC LIMIT ?",
                (*valori, int(limite))).fetchall()
        return [dict(r) for r in righe]

    def telecamere_registrate(self) -> List[str]:
        with self._lock, self._connetti() as c:
            righe = c.execute("SELECT DISTINCT telecamera FROM eventi "
                              "WHERE telecamera IS NOT NULL ORDER BY telecamera")
            return [str(r["telecamera"]) for r in righe]

    def copia_coerente(self, destinazione: Path) -> None:
        # copiare il file mentre un motore scrive può dare un database incoerente:
        # l'API di backup di SQLite ne copia una fotografia valida
        sorgente = self._connetti()
        copia = sqlite3.connect(str(destinazione))
        try:
            sorgente.backup(copia)
        finally:
            copia.close()
            sorgente.close()

    def riepilogo(self, giorni: int = 7) -> Dict[str, Any]:
        cache = self._riepilogo_cache
        if cache and cache[0] == giorni and (time.monotonic() - cache[1]) < 60.0:
            return cache[2]
        da = (datetime.now() - timedelta(days=giorni)).isoformat()
        with self._lock, self._connetti() as c:
            tot = c.execute("SELECT COUNT(*) n FROM eventi WHERE istante >= ?", (da,)).fetchone()["n"]
            allerte = c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND allerta = 1", (da,)).fetchone()["n"]
            scartati = c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND stato = 'scartato_verifica'", (da,)).fetchone()["n"]
            # LIKE e non json_extract: JSON1 non è garantito in ogni sqlite3
            criterio = c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND metriche LIKE ?",
                (da, '%"inizio_allerta_criterio_luminosita": true%')).fetchone()["n"]
            totale_storico = c.execute("SELECT COUNT(*) n FROM eventi").fetchone()["n"]
        riepilogo = {
            "giorni": giorni, "cicli": tot, "allerte": allerte,
            "scartati_verifica": scartati, "totale_storico": totale_storico,
            "allerte_criterio_luminosita": criterio,
            "allerte_al_giorno": round(allerte / max(1, giorni), 2),
        }
        self._riepilogo_cache = (giorni, time.monotonic(), riepilogo)
        return riepilogo


# le chiavi che impongono un riavvio del motore: toccano sorgente, pesi o analisi.
# una prova controlla che siano ancora campi di Config: una chiave rimossa dal
# dataclass resterebbe qui senza causare nessun riavvio
CHIAVI_RIAVVIO = {"telecamere", "pesi", "pesi_personalizzati", "intervallo_secondi",
                  "analisi_a_tasselli", "lato_tassello", "risoluzione_inferenza",
                  "soglia_inferenza", "soglia_iou",
                  "larghezza_analisi"}


class MotoreTelecamera:
    def __init__(self, config: Config, telecamera: Optional[Telecamera] = None,
                 storico: Optional[Storico] = None,
                 coda: Optional[CodaInvio] = None,
                 notificatore: Optional[NotificatoreTelegram] = None,
                 rilevatore: Optional[Rilevatore] = None,
                 lock_rilevatore: Optional[threading.Lock] = None) -> None:
        self.config = config
        self.telecamera = telecamera or (config.telecamere[0] if config.telecamere
                                         else Telecamera())
        self.storico = storico or Storico()
        self.notificatore = notificatore or NotificatoreTelegram(
            token=config.telegram_token, chat_id=config.telegram_chat_id,
            invio_attivo=config.invio_attivo, postazione=config.postazione,
        )
        self.coda = coda or CodaInvio(self.notificatore)
        # con più motori la coda è una sola: chi consegna avvisa tutti, e ognuno
        # riconosce i propri eventi dall'identificativo
        self._coda_condivisa = coda is not None
        if not self._coda_condivisa:
            self.coda.al_termine_consegna = self._consegna_conclusa

        self.sorgente: Optional[SorgenteFrame] = None
        self.rilevatore: Optional[Rilevatore] = rilevatore
        self._rilevatore_condiviso = rilevatore is not None
        self._lock_rilevatore = lock_rilevatore or threading.Lock()
        self.pipeline: Optional[PipelineTemporale] = None

        self._thread: Optional[threading.Thread] = None
        self._evento_stop = threading.Event()
        self._evento_ciclo_immediato = threading.Event()
        self._lock = threading.RLock()

        self.stato = "fermo"
        self.avviato_il: Optional[datetime] = None
        self.cicli = 0
        self._ultimo_ciclo: Optional[float] = None
        self._ultima_foto_scarto: Optional[datetime] = None
        self.memoria_mb = 0.0
        self._memoria_riferimento = 0.0
        self._sorgente_dimostrazione: Optional[str] = None
        self._giorno_memoria: Optional[date] = None
        self.errori_consecutivi = 0
        self.ultimo_errore = None
        self.ultimo_evento: Optional[Dict[str, Any]] = None
        self.eventi_recenti: List[Dict[str, Any]] = []
        self.pausa_allerte_fino: Optional[datetime] = None
        self._ultima_pulizia: Optional[float] = None
        self.istante_corrente: Optional[datetime] = None
        self.prossimo_ciclo: Optional[datetime] = None
        self.ultimo_jpeg: Optional[bytes] = None
        self.ultimo_jpeg_ora: Optional[datetime] = None
        self.ultimo_jpeg_senza_riquadro: Optional[bytes] = None
        self.anteprime_fallite = 0
        self.millisecondi_inferenza = 0.0
        self.allerta_in_corso = False

    @property
    def ultimo_errore(self) -> Optional[str]:
        return self._ultimo_errore

    @ultimo_errore.setter
    def ultimo_errore(self, valore: Optional[str]) -> None:
        self._ultimo_errore = maschera_credenziali_nel_testo(valore) if valore else valore


    def prepara(self) -> None:
        cfgmod.crea_cartelle()

        quale = self._sorgente_dimostrazione or self.telecamera.sorgente
        self.sorgente = costruisci_sorgente(quale, self.config.intervallo_di(self.telecamera))
        try:
            self.sorgente.apri()
        except Exception as exc:
            log.warning("sorgente non disponibile all'avvio: %s",
                        maschera_credenziali_nel_testo(f"{exc}"))

        if not self._rilevatore_condiviso:
            base = costruisci_rilevatore(self.config, percorso_pesi_configurati(self.config))
            base.carica()
            self.rilevatore = (RilevatoreATasselli(base, lato=self.config.lato_tassello)
                               if self.config.analisi_a_tasselli else base)

        self.pipeline = PipelineTemporale(
            soglia_rilevamento=self.config.soglia_rilevamento,
            soglia_verifica=self.config.soglia_verifica,
            scadenza_verifica=self.config.scadenza_verifica,
            modo_verifica=self.config.modo_verifica_di(self.telecamera),
            k=self.config.persistenza_k,
            n=self.config.persistenza_n,
            zone_escluse=ZoneEscluse(self.telecamera.zone_escluse),
            campo_visivo_gradi=self.telecamera.campo_visivo_gradi,
            azimut_centro=self.telecamera.azimut_centro,
            larghezza_analisi=self.config.larghezza_analisi_effettiva(),
            sospendi_al_buio=self.telecamera.allerte_sospese_al_buio,
        )
        log.info("motore pronto [%s]: tasselli=%s analisi=%dpx sorgente=%s",
                 self.telecamera.nome, self.config.analisi_a_tasselli,
                 self.config.larghezza_analisi_effettiva(), self.sorgente.nome)


    def avvia(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.prepara()
        self._evento_stop.clear()
        if not self._coda_condivisa:
            self.coda.avvia()
        self.avviato_il = datetime.now()
        self._thread = threading.Thread(target=self._ciclo_principale,
                                        name=f"vesta-motore-{self.telecamera.nome}",
                                        daemon=True)
        self._thread.start()
        self.stato = "attivo"

    def dimostrazione(self, cartella: Optional[str]) -> None:
        era_attivo = self.attivo
        if era_attivo:
            self.ferma()
        # solo in RAM, mai in config.json: non deve sopravvivere a un riavvio
        self._sorgente_dimostrazione = str(cartella) if cartella else None
        log.info("dimostrazione: %s", cartella or "terminata, ripristino della telecamera")
        self.avvia()
        if not era_attivo:
            log.info("motore avviato per la dimostrazione")

    def ferma(self, attesa: float = 5.0) -> None:
        self._evento_stop.set()
        self._evento_ciclo_immediato.set()
        if self._thread:
            self._thread.join(timeout=attesa)
        if not self._coda_condivisa:
            self.coda.ferma(attesa=min(3.0, attesa))
        if self.sorgente:
            self.sorgente.chiudi()
        self.stato = "fermo"

    @property
    def attivo(self) -> bool:
        # is_alive() non basta: una lettura RTSP bloccata resta viva per sempre
        return bool(self._thread and self._thread.is_alive())

    def secondi_dall_ultimo_ciclo(self) -> Optional[float]:
        if self._ultimo_ciclo is None:
            return None
        return time.monotonic() - self._ultimo_ciclo

    def esegui_ciclo_subito(self) -> None:
        self._evento_ciclo_immediato.set()


    def _ciclo_principale(self) -> None:
        tempo_virtuale = datetime.now()
        simulato = getattr(self.sorgente, "tempo_simulato", False)

        while not self._evento_stop.is_set():
            adesso = tempo_virtuale if simulato else datetime.now()
            self.istante_corrente = adesso
            try:
                self._esegui_ciclo(adesso)
            except Exception as exc:
                self.ultimo_errore = f"{type(exc).__name__}: {exc}"
                log.exception("errore nel ciclo")
                self.stato = "errore"

            self.cicli += 1
            self._ultimo_ciclo = time.monotonic()
            self.memoria_mb = memoria_processo_mb()

            if simulato:
                tempo_virtuale += timedelta(seconds=self.config.intervallo_di(self.telecamera))
                self.prossimo_ciclo = tempo_virtuale
                attesa = 0.35 if not self._evento_stop.is_set() else 0.0
            else:
                attesa = self._secondi_al_prossimo_minuto()
                self.prossimo_ciclo = datetime.now() + timedelta(seconds=attesa)
            self.stato = "in attesa" if not self._evento_stop.is_set() else "fermo"
            self._evento_ciclo_immediato.wait(timeout=attesa)
            self._evento_ciclo_immediato.clear()

    def _secondi_al_prossimo_minuto(self) -> float:
        intervallo = max(5, int(self.config.intervallo_di(self.telecamera)))
        adesso = time.time()
        return max(1.0, intervallo - (adesso % intervallo))

    def _esegui_ciclo(self, adesso: datetime) -> None:
        self.stato = "acquisizione"
        try:
            frame = self.sorgente.leggi(adesso)
            self.errori_consecutivi = 0
        except FrameNonDisponibile as exc:
            self._telecamera_non_raggiungibile(adesso, str(exc))
            return

        self._aggiorna_anteprima(frame, None, adesso)

        self.stato = "analisi"
        # un solo rilevatore ONNX per tutte le telecamere: la sessione non è
        # rientrante e la RAM non va moltiplicata per il numero di motori
        with self._lock_rilevatore:
            risultato = self.rilevatore.analizza(frame)
        if risultato is None:
            risultato = type("V", (), {"confidenza": 0.0, "rilevamenti": [], "errore": None})()
        self.millisecondi_inferenza = float(getattr(risultato, "millisecondi", 0.0) or 0.0)
        if getattr(risultato, "errore", None):
            self.ultimo_errore = risultato.errore
            log.error("inferenza non riuscita: %s", risultato.errore)

        esito = self.pipeline.elabora(adesso, frame, risultato)
        self._aggiorna_anteprima(frame, esito.get("bbox"), adesso)

        in_pausa = bool(self.pausa_allerte_fino and adesso < self.pausa_allerte_fino)
        if esito["allerta"] and in_pausa:
            esito["stato"] = "in_pausa"
            esito["allerta"] = False
            self.allerta_in_corso = True
        elif not esito["allerta"]:
            if self.pausa_allerte_fino and adesso >= self.pausa_allerte_fino:
                self.pausa_allerte_fino = None
            self.allerta_in_corso = False

        immagine = None
        if self._immagine_dovuta(esito, adesso):
            immagine = self._salva_immagine(frame, esito, adesso)
            esito["immagine"] = immagine

        if esito["allerta"]:
            if self.config.notifiche_sospese:
                esito["stato"] = "notifica_sospesa"
                esito["dettaglio"] = "notifiche sospese dall'operatore"
                self.stato = "allerta (notifiche sospese)"
            else:
                self.stato = "allerta"
                esito["allerta_ripetuta"] = self.allerta_in_corso
                esito["soglia_rilevamento"] = self.config.soglia_rilevamento
                esito["soglia_verifica"] = self.config.soglia_verifica
                esito["consegnato"] = False
                esito["dettaglio"] = "in consegna"
                self.pausa_allerte_fino = adesso + timedelta(minutes=self.config.pausa_allerte_minuti)
                self.allerta_in_corso = True
                self._registra_e_accoda(esito, immagine)
                return

        self._registra(esito)


    def _telecamera_non_raggiungibile(self, adesso: datetime, motivo: str) -> None:
        self.errori_consecutivi += 1
        self.ultimo_errore = motivo
        self.stato = "telecamera non raggiungibile"
        evento = {
            "istante": adesso, "stato": "telecamera_offline", "allerta": False,
            "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0, "conteggio": 0,
            "dettaglio": motivo,
        }
        n = self.errori_consecutivi
        oltre = n - WATCHDOG_CICLI_AVVISO
        if oltre >= 0 and oltre % WATCHDOG_CICLI_PROMEMORIA == 0:
            log.error("watchdog: %d cicli senza fotogramma (%s)", self.errori_consecutivi, motivo)
            if not self.config.notifiche_sospese:
                self.coda.accoda({
                    "istante": adesso, "azimut": None, "conteggio": 0, "minuti_persistenza": 0,
                    "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0,
                    "telecamera": self.telecamera.nome,
                    "avviso_tecnico": f"Telecamera non raggiungibile da {self.errori_consecutivi} cicli: {motivo}",
                })
            evento["stato"] = "avviso_watchdog"
        self._registra(evento)


    def _consegna_conclusa(self, evento: Dict[str, Any], invio) -> None:
        evento["consegnato"] = invio.consegnato
        evento["dettaglio"] = invio.dettaglio
        identificativo = evento.get("id")
        if identificativo:
            _scrivi_esito_consegna(self.storico, evento, invio)
        with self._lock:
            for riga in self.eventi_recenti:
                if riga.get("id") == identificativo:
                    riga["consegnato"] = invio.consegnato
                    riga["dettaglio"] = invio.dettaglio
                    break
        # un reinvio fallito si ripete ogni due minuti: nel registro basta il primo
        if not invio.consegnato and not invio.simulato and not evento.get("reinvio"):
            log.error("messaggio Telegram non consegnato: %s", invio.dettaglio)

    def _registra_e_accoda(self, evento: Dict[str, Any], immagine: Optional[str]) -> None:
        # si decide qui se è da reinviare: più tardi la dimostrazione può essere chiusa
        # e l'invio riacceso, e l'allerta partirebbe come un incendio vero
        dovuto = (self.notificatore.invio_attivo and self.notificatore.configurato
                  and not getattr(self.sorgente, "tempo_simulato", False))
        with self.coda.prenotazione:
            self._registra(evento, da_consegnare=dovuto)
            self.coda.accoda(evento, Path(immagine) if immagine else None)

    def _registra(self, evento: Dict[str, Any], da_consegnare: bool = False) -> None:
        evento.setdefault("telecamera", self.telecamera.nome)
        posizione = self.telecamera.posizione()
        if posizione and evento.get("azimut") is not None:
            evento.setdefault("posizione", posizione)
        try:
            evento["id"] = self.storico.registra(evento, evento if da_consegnare else None)
        except Exception as exc:
            log.error("storico non scrivibile: %s", exc)
        with self._lock:
            self.ultimo_evento = evento
            self.eventi_recenti.insert(0, _serializza(evento))
            del self.eventi_recenti[MAX_EVENTI_MEMORIA:]

    def _immagine_dovuta(self, esito: Dict[str, Any], adesso: datetime) -> bool:
        if esito["stato"] in {"allerta", "allerta_per_scadenza", "allerta_senza_verifica",
                              "in_pausa", "allerta_sospesa_buio"}:
            return True
        # l'immagine serve a giudicare il criterio prima di adottarlo: si salva
        # anche dentro il limite delle foto degli scarti
        if (esito.get("metriche_verifica") or {}).get("inizio_allerta_criterio_luminosita"):
            esito["dettaglio"] = ("il criterio della luminosità, in prova, avrebbe dato "
                                  "un'allerta: nessuna notifica")
            return True
        return self._salva_foto_scarto_se_dovuta(esito, adesso)

    def _salva_foto_scarto_se_dovuta(self, esito: Dict[str, Any], adesso: datetime) -> bool:
        if esito["stato"] not in ("scartato_verifica", "oggetto_fermo"):
            return False
        ultima = self._ultima_foto_scarto
        if ultima and (adesso - ultima) < timedelta(minutes=INTERVALLO_FOTO_SCARTI_MINUTI):
            esito["dettaglio"] = (esito.get("dettaglio") or "") + \
                f" (foto non salvata: una ogni {INTERVALLO_FOTO_SCARTI_MINUTI} min)"
            return False
        self._ultima_foto_scarto = adesso
        return True

    def _salva_immagine(self, frame, esito: Dict[str, Any], adesso: datetime) -> Optional[str]:
        try:
            CARTELLA_IMMAGINI.mkdir(parents=True, exist_ok=True)
            nome = (f"{adesso:%Y%m%d_%H%M%S}_{_nome_file_sicuro(self.telecamera.nome)}"
                    f"_{esito['stato']}.jpg")
            percorso = CARTELLA_IMMAGINI / nome
            cv2.imwrite(str(percorso), _disegna_riquadro(frame, esito), [cv2.IMWRITE_JPEG_QUALITY, 88])
            return str(percorso)
        except Exception as exc:
            log.error("immagine non salvata: %s", exc)
            return None

    def _aggiorna_anteprima(self, frame, bbox, adesso: datetime) -> None:
        try:
            piccolo = frame
            if frame.shape[1] > 1024:
                k = 1024 / frame.shape[1]
                piccolo = cv2.resize(frame, (1024, int(frame.shape[0] * k)))
                if bbox:
                    bbox = tuple(int(v * k) for v in bbox)
            disegnato = _disegna_riquadro(piccolo, {"bbox": bbox}) if bbox else piccolo
            ok, buf = cv2.imencode(".jpg", disegnato, [cv2.IMWRITE_JPEG_QUALITY, 78])
            if not ok:
                raise RuntimeError("imencode ha rifiutato il fotogramma")
        except Exception as exc:
            # l'ora non avanza: altrimenti la finestra data un'immagine vecchia come fresca
            self.anteprime_fallite += 1
            log.error("anteprima non aggiornata (%d di fila): %s",
                      self.anteprime_fallite, maschera_credenziali_nel_testo(f"{type(exc).__name__}: {exc}"))
            return
        self.ultimo_jpeg = buf.tobytes()
        self.ultimo_jpeg_ora = adesso
        self.anteprime_fallite = 0
        if bbox is None:
            # la chiamata senza bbox arriva sempre per prima nel ciclo: costa zero
            # tenersela, e la segnalazione manuale non deve disegnare sopra il
            # riquadro già tracciato dal rilevatore
            self.ultimo_jpeg_senza_riquadro = self.ultimo_jpeg


    def segnalazione_manuale(self, bbox_normalizzata, jpeg: Optional[bytes] = None,
                             nota: str = "") -> str:
        immagine = jpeg or self.ultimo_jpeg_senza_riquadro or self.ultimo_jpeg
        if not immagine:
            raise RuntimeError("nessun fotogramma disponibile da segnalare")
        frame = cv2.imdecode(np.frombuffer(immagine, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError("il fotogramma da segnalare non è leggibile")

        alta, larga = frame.shape[:2]
        x1, y1, x2, y2 = (float(v) for v in bbox_normalizzata)
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        riquadro = (int(round(max(0.0, x1) * larga)), int(round(max(0.0, y1) * alta)),
                    int(round(min(1.0, x2) * larga)), int(round(min(1.0, y2) * alta)))
        if riquadro[2] - riquadro[0] < 4 or riquadro[3] - riquadro[1] < 4:
            raise RuntimeError("il riquadro è troppo piccolo: tracciarne uno più ampio")

        adesso = self.istante_corrente or datetime.now()
        evento: Dict[str, Any] = {
            "istante": adesso,
            "stato": "allerta_manuale",
            "allerta": True,
            "manuale": True,
            "bbox": riquadro,
            "azimut": round(azimut_da_x(
                (riquadro[0] + riquadro[2]) / 2.0, larga,
                self.telecamera.campo_visivo_gradi, self.telecamera.azimut_centro), 1),
            "azimut_min": round(azimut_da_x(
                riquadro[0], larga, self.telecamera.campo_visivo_gradi,
                self.telecamera.azimut_centro), 1),
            "azimut_max": round(azimut_da_x(
                riquadro[2], larga, self.telecamera.campo_visivo_gradi,
                self.telecamera.azimut_centro), 1),
            "confidenza_rilevatore": 0.0,
            "punteggio_verifica": 0.0,
            "conteggio": 0,
            "minuti_persistenza": 0,
            "consegnato": False,
            "dettaglio": (nota or "segnalazione manuale dell'operatore") + ", in consegna",
        }
        immagine = self._salva_immagine(frame, evento, adesso)
        evento["immagine"] = immagine

        # la sospensione delle notifiche e la pausa dopo l'allerta frenano il sistema
        # automatico perché non si ripeta da solo; qui a premere è una persona
        self.pausa_allerte_fino = adesso + timedelta(minutes=self.config.pausa_allerte_minuti)
        self.allerta_in_corso = True
        self._registra_e_accoda(evento, immagine)
        return "segnalazione manuale inviata"

    def istantanea(self) -> Dict[str, Any]:
        with self._lock:
            eventi = list(self.eventi_recenti[:40])
        sorgente = self.sorgente.stato() if self.sorgente else {}
        if sorgente.get("sorgente"):
            sorgente = {**sorgente,
                        "sorgente": maschera_credenziali(str(sorgente["sorgente"]))}
        return {
            "attivo": self.attivo,
            "stato": self.stato,
            "postazione": self.config.postazione,
            "telecamera": self.telecamera.nome,
            "analisi_a_tasselli": self.config.analisi_a_tasselli,
            "intervallo_secondi": self.config.intervallo_di(self.telecamera),
            "larghezza_analisi": self.config.larghezza_analisi_effettiva(),
            "modello": getattr(self.rilevatore, "nome", "?"),
            "simulato": bool(getattr(self.rilevatore, "simulato", False)),
            "avviato_il": self.avviato_il.isoformat() if self.avviato_il else None,
            "cicli": self.cicli,
            "secondi_senza_ciclo": (lambda s: None if s is None else round(s, 1))(
                self.secondi_dall_ultimo_ciclo()),
            "ms_inferenza": round(self.millisecondi_inferenza),
            "memoria_mb": round(self.memoria_mb) or None,
            "dimostrazione": (Path(self._sorgente_dimostrazione).name
                              if self._sorgente_dimostrazione else None),
            "sorgente": sorgente,
            "errori_consecutivi": self.errori_consecutivi,
            "ultimo_errore": self.ultimo_errore,
            "notifiche_sospese": self.config.notifiche_sospese,
            "invio_attivo": self.config.invio_attivo,
            "telegram": {**self.notificatore.diagnostica(),
                         "in_consegna": self.coda.in_attesa},
            "adesso": (self.istante_corrente or datetime.now()).isoformat(),
            "tempo_simulato": bool(getattr(self.sorgente, "tempo_simulato", False)),
            "pausa_allerte_fino": self.pausa_allerte_fino.isoformat() if self.pausa_allerte_fino else None,
            "prossimo_ciclo": self.prossimo_ciclo.isoformat() if self.prossimo_ciclo else None,
            "anteprima_ora": self.ultimo_jpeg_ora.isoformat() if self.ultimo_jpeg_ora else None,
            "anteprime_fallite": self.anteprime_fallite,
            "ultimo_evento": _serializza(self.ultimo_evento) if self.ultimo_evento else None,
            "eventi": eventi,
            "riepilogo": self.storico.riepilogo(),
            "soglie": {
                "rilevamento": self.config.soglia_rilevamento,
                "verifica": self.config.soglia_verifica,
                "modo_verifica": self.config.modo_verifica_di(self.telecamera),
                "k": self.config.persistenza_k,
                "n": self.config.persistenza_n,
                "pausa_allerte": self.config.pausa_allerte_minuti,
            },
        }

    def applica_config(self, config: Config,
                       telecamera: Optional[Telecamera] = None) -> List[str]:
        cambiati = [c for c in config.__dataclass_fields__ if getattr(config, c) != getattr(self.config, c)]
        self.config = config
        self.notificatore.token = config.telegram_token
        self.notificatore.chat_id = config.telegram_chat_id
        self.notificatore.invio_attivo = config.invio_attivo
        self.notificatore.postazione = config.postazione
        if telecamera is not None:
            self.telecamera = telecamera
        if self.pipeline:
            self.pipeline.soglia_rilevamento = config.soglia_rilevamento
            self.pipeline.soglia_verifica = config.soglia_verifica
            self.pipeline.scadenza_verifica = config.scadenza_verifica
            self.pipeline.modo_verifica = config.modo_verifica_di(self.telecamera)
            self.pipeline.filtro.k = config.persistenza_k
            self.pipeline.filtro.n = config.persistenza_n
            self.pipeline.zone_escluse = ZoneEscluse(self.telecamera.zone_escluse)
            self.pipeline.campo_visivo_gradi = self.telecamera.campo_visivo_gradi
            self.pipeline.azimut_centro = self.telecamera.azimut_centro
        return [c for c in cambiati if c in CHIAVI_RIAVVIO]


class Supervisore:
    # attributi di classe e non di istanza: le prove sostituiscono le due
    # letture del sistema operativo senza dover passare da __init__
    avvio_sistema = staticmethod(avvio_sistema)
    stato_accesso_automatico = staticmethod(stato_accesso_automatico)
    leggi_modifiche = staticmethod(leggi_modifiche)
    esito_copia: Optional[str] = None
    _giorno_copia: Optional[date] = None

    def __init__(self, config: Config) -> None:
        self._config = config
        self.storico = Storico()
        self.notificatore = NotificatoreTelegram(
            token=config.telegram_token, chat_id=config.telegram_chat_id,
            invio_attivo=config.invio_attivo, postazione=config.postazione,
        )
        self.coda = CodaInvio(self.notificatore)
        self.coda.al_termine_consegna = self._consegna_conclusa
        self.coda.reinvio_ammesso = self._invio_dovuto

        self.rilevatore: Optional[Rilevatore] = None
        self._lock_rilevatore = threading.Lock()
        self.motori: Dict[str, MotoreTelecamera] = {}
        self._telecamera_selezionata: Optional[str] = None

        self.avviato_il: Optional[datetime] = None
        self.memoria_mb = 0.0
        self._memoria_riferimento = 0.0
        self._giorno_memoria: Optional[date] = None
        self._ultima_pulizia: Optional[float] = None
        self._evento_stop = threading.Event()
        self._thread_manutenzione: Optional[threading.Thread] = None
        self._ripartenza_controllata = False
        self._ultimo_controllo_esterno: Optional[float] = None
        self.esito_controllo_esterno: Optional[str] = None
        self._ultimo_reinvio: Optional[float] = None

    @property
    def config(self) -> Config:
        return self._config

    @property
    def telecamera_selezionata(self) -> Optional[str]:
        if self._telecamera_selezionata in self.motori:
            return self._telecamera_selezionata
        return next(iter(self.motori), None)

    @telecamera_selezionata.setter
    def telecamera_selezionata(self, nome: Optional[str]) -> None:
        self._telecamera_selezionata = nome

    @property
    def motore(self) -> Optional[MotoreTelecamera]:
        nome = self.telecamera_selezionata
        return self.motori.get(nome) if nome else None

    @property
    def attivo(self) -> bool:
        return any(m.attivo for m in self.motori.values())

    @property
    def ultimo_jpeg(self) -> Optional[bytes]:
        m = self.motore
        return m.ultimo_jpeg if m else None

    @property
    def ultimo_jpeg_senza_riquadro(self) -> Optional[bytes]:
        m = self.motore
        return m.ultimo_jpeg_senza_riquadro if m else None

    def ultimo_jpeg_di(self, nome: Optional[str]) -> Optional[bytes]:
        motore = self.motori.get(nome) if nome else None
        return motore.ultimo_jpeg if motore else None

    def _prepara_rilevatore(self) -> None:
        if self.rilevatore is not None:
            return
        base = costruisci_rilevatore(self._config, percorso_pesi_configurati(self._config))
        base.carica()
        self.rilevatore = (RilevatoreATasselli(base, lato=self._config.lato_tassello)
                           if self._config.analisi_a_tasselli else base)

    def avvia(self) -> None:
        cfgmod.crea_cartelle()
        self._prepara_rilevatore()
        self._evento_stop.clear()
        self.coda.avvia()
        self.avviato_il = datetime.now()
        attive = {t.nome for t in self._config.telecamere_attive()}
        # una telecamera spenta o rinominata nelle impostazioni non deve
        # restare a girare: il motore vecchio continuerebbe a scrivere eventi
        for nome in [n for n in self.motori if n not in attive]:
            self.motori.pop(nome).ferma(attesa=2.0)
        for telecamera in self._config.telecamere_attive():
            motore = self.motori.get(telecamera.nome)
            if motore is None:
                motore = MotoreTelecamera(
                    self._config, telecamera, storico=self.storico, coda=self.coda,
                    notificatore=self.notificatore, rilevatore=self.rilevatore,
                    lock_rilevatore=self._lock_rilevatore)
                self.motori[telecamera.nome] = motore
            try:
                motore.avvia()
            except Exception:
                # una telecamera che non parte non ne deve fermare altre
                log.exception("telecamera %s non avviata, le altre proseguono",
                              telecamera.nome)
        if self._telecamera_selezionata not in self.motori:
            self._telecamera_selezionata = next(iter(self.motori), None)
        # una volta per processo, non a ogni riavvio dei motori dalle impostazioni
        if not self._ripartenza_controllata:
            self._ripartenza_controllata = True
            try:
                self._segnala_ripartenza_se_dovuta(self.avviato_il)
            except Exception:
                log.exception("controllo della ripartenza dopo un riavvio non riuscito")
        if self._thread_manutenzione is None or not self._thread_manutenzione.is_alive():
            self._thread_manutenzione = threading.Thread(target=self._ciclo_manutenzione,
                                                         name="vesta-manutenzione", daemon=True)
            self._thread_manutenzione.start()
        log.info("supervisore avviato: %d telecamere", len(self.motori))

    def ferma(self, attesa: float = 5.0) -> None:
        self._evento_stop.set()
        for motore in list(self.motori.values()):
            motore.ferma(attesa=attesa)
        self.coda.ferma(attesa=min(3.0, attesa))
        if self._thread_manutenzione:
            self._thread_manutenzione.join(timeout=1.0)

    def riavvia(self) -> None:
        self.ferma()
        self.motori.clear()
        self.rilevatore = None
        self.avvia()

    def _ciclo_manutenzione(self) -> None:
        while not self._evento_stop.is_set():
            adesso = datetime.now()
            self.memoria_mb = memoria_processo_mb()
            simulato = any(getattr(m.sorgente, "tempo_simulato", False)
                           for m in self.motori.values())
            # separate: una copia che non riesce non deve saltare il reinvio delle allerte
            for operazione in (
                    self._pulizia_se_dovuta,
                    lambda: self._copia_se_dovuta(adesso),
                    self._controllo_memoria_se_dovuto,
                    lambda: self._rapporto_giornaliero_se_dovuto(adesso, simulato),
                    lambda: self._reinvio_se_dovuto(adesso, simulato),
                    lambda: self._controllo_esterno_se_dovuto(simulato)):
                try:
                    operazione()
                except Exception:
                    log.exception("manutenzione: operazione non riuscita")
            self._evento_stop.wait(timeout=30.0)

    def _consegna_conclusa(self, evento: Dict[str, Any], invio) -> None:
        nome = evento.get("telecamera")
        motore = self.motori.get(nome) if nome else None
        if motore is not None:
            motore._consegna_conclusa(evento, invio)
            return
        if evento.get("id"):
            _scrivi_esito_consegna(self.storico, evento, invio)
        if not invio.consegnato and not invio.simulato and not evento.get("reinvio"):
            log.error("messaggio Telegram non consegnato: %s", invio.dettaglio)

    def _invio_dovuto(self) -> bool:
        c = self._config
        return bool(c.invio_attivo and c.telegram_token and c.telegram_chat_id
                    and not c.notifiche_sospese)

    def _reinvio_se_dovuto(self, adesso: datetime, simulato: bool) -> None:
        # le allerte e i rapporti rimasti da consegnare, per la rete assente oltre
        # i tentativi o per un riavvio con il messaggio ancora in coda
        if simulato or not self._invio_dovuto():
            return
        ora = time.monotonic()
        if (self._ultimo_reinvio is not None
                and ora - self._ultimo_reinvio < REINVIO_OGNI_SECONDI):
            return
        self._ultimo_reinvio = ora
        with self.coda.prenotazione:
            # prima dello storico: una consegna che finisce fra le due letture
            # sembrerebbe ancora dovuta e già fuori dalla coda
            in_coda = self.coda.id_in_coda()
            for messaggio in self.storico.da_reinviare(adesso - REINVIO_ENTRO):
                if messaggio["id"] in in_coda:
                    continue
                messaggio["reinvio"] = True
                immagine = messaggio.get("immagine")
                percorso = percorso_immagine(immagine) if immagine else None
                self.coda.accoda(messaggio, percorso if percorso and percorso.exists() else None)

    def esegui_ciclo_subito(self) -> None:
        for motore in self.motori.values():
            motore.esegui_ciclo_subito()

    def dimostrazione(self, cartella: Optional[str]) -> None:
        motore = self.motore
        if motore is not None:
            motore.dimostrazione(cartella)

    def segnalazione_manuale(self, bbox_normalizzata, jpeg: Optional[bytes] = None,
                             nota: str = "") -> str:
        motore = self.motore
        if motore is None:
            raise RuntimeError("nessuna telecamera attiva da segnalare")
        return motore.segnalazione_manuale(bbox_normalizzata, jpeg, nota)

    def _sorgenti_cambiate(self, config: Config) -> bool:
        def vive(c: Config):
            return {t.nome: t.sorgente for t in c.telecamere_attive()}
        return vive(config) != vive(self._config)

    def applica_config(self, config: Config) -> List[str]:
        # "telecamere" è una chiave sola per cose diverse: cambiare azimut,
        # zone o coordinate si applica al volo, cambiare sorgente o accendere
        # una telecamera no. Dire "riavvia" sempre insegna a ignorare l'avviso
        da_riavviare = [c for c in config.__dataclass_fields__
                        if getattr(config, c) != getattr(self._config, c)
                        and c in CHIAVI_RIAVVIO and c != "telecamere"]
        if self._sorgenti_cambiate(config):
            da_riavviare.append("telecamere")
        self._config = config
        self.notificatore.token = config.telegram_token
        self.notificatore.chat_id = config.telegram_chat_id
        self.notificatore.invio_attivo = config.invio_attivo
        self.notificatore.postazione = config.postazione
        for telecamera in config.telecamere:
            motore = self.motori.get(telecamera.nome)
            if motore is not None:
                motore.applica_config(config, telecamera)
        return da_riavviare

    def istantanea(self) -> Dict[str, Any]:
        istantanee = {nome: m.istantanea() for nome, m in self.motori.items()}
        selezionata = self.telecamera_selezionata
        base = dict(istantanee.get(selezionata) or {})
        if not base:
            base = {"attivo": False, "stato": "fermo", "telecamera": None,
                    "postazione": self._config.postazione, "eventi": [],
                    "riepilogo": self.storico.riepilogo()}
        base["telecamera_selezionata"] = selezionata
        # una telecamera attiva nelle impostazioni che non si è avviata non ha
        # un motore: senza questa voce sparirebbe dal selettore e dalla barra di
        # stato, e nessuno saprebbe più che avrebbe dovuto sorvegliare
        for telecamera in self._config.telecamere_attive():
            istantanee.setdefault(telecamera.nome, {
                "attivo": False, "stato": "fermo",
                "telecamera": telecamera.nome,
                "ultimo_errore": "avvio non riuscito: vedere il registro"})
        # ogni voce porta lo stato intero della sua telecamera meno le liste
        # voluminose: la barra di stato ci riapplica stato_operativo(), e una
        # chiave mancante le farebbe mostrare NORMALE su una telecamera bloccata
        base["telecamere"] = [
            {"nome": nome,
             **{k: v for k, v in st.items() if k not in ("eventi", "riepilogo")}}
            for nome, st in istantanee.items()]
        base["memoria_mb"] = round(self.memoria_mb) or base.get("memoria_mb")
        base["avviato_il"] = self.avviato_il.isoformat() if self.avviato_il else None
        base["da_configurare"] = da_configurare(self._config)
        return base

    def _pulizia_se_dovuta(self) -> None:
        adesso = time.monotonic()
        if self._ultima_pulizia is not None and adesso - self._ultima_pulizia < 86400:
            return
        self._ultima_pulizia = adesso
        try:
            eliminati = self.storico.elimina_scaduti(self._config.giorni_conservazione)
        except Exception as exc:
            log.error("pulizia non riuscita: %s", exc)
            return
        if eliminati["righe"] or eliminati["file"]:
            log.info("pulizia: eliminate %d righe e %d immagini di diagnostica oltre i "
                     "%d giorni (%.1f MB liberati); le allerte sono conservate",
                     eliminati["righe"], eliminati["file"], self._config.giorni_conservazione,
                     eliminati["byte"] / 1_048_576)

    def _copia_se_dovuta(self, adesso: datetime, cartella: Optional[Path] = None) -> None:
        # un tentativo al giorno: riprovare a ogni passaggio della manutenzione
        # riempirebbe il registro, e il rapporto giornaliero dice che è fallita
        if self._giorno_copia == adesso.date():
            return
        self._giorno_copia = adesso.date()
        cartella = Path(cartella or cfgmod.CARTELLA_COPIE)
        destinazione = cartella / adesso.strftime("%Y-%m-%d")
        if destinazione.exists():
            self.esito_copia = None
            return
        # scritta a parte e rinominata alla fine: una cartella con la data ma
        # senza lo storico sembrerebbe una copia riuscita
        parziale = cartella / (destinazione.name + ".parziale")
        try:
            shutil.rmtree(parziale, ignore_errors=True)
            parziale.mkdir(parents=True)
            self.storico.copia_coerente(parziale / self.storico.percorso.name)
            if cfgmod.FILE_CONFIG.exists():
                shutil.copy2(cfgmod.FILE_CONFIG, parziale / cfgmod.FILE_CONFIG.name)
            os.replace(parziale, destinazione)
        except Exception as exc:
            self.esito_copia = f"{type(exc).__name__}: {exc}"
            log.error("copia di sicurezza non riuscita: %s", exc)
            return
        self.esito_copia = None
        # solo le cartelle con il nome di una copia: chi ci lascia altro non lo perde
        complete, interrotte = [], []
        for c in cartella.iterdir():
            if c.is_dir() and _NOME_COPIA.fullmatch(c.name):
                complete.append(c)
            elif c.is_dir() and c.suffix == ".parziale" and _NOME_COPIA.fullmatch(c.stem):
                interrotte.append(c)
        for vecchia in sorted(complete)[:-COPIE_CONSERVATE] + interrotte:
            shutil.rmtree(vecchia, ignore_errors=True)

    def _controllo_memoria_se_dovuto(self) -> None:
        oggi = date.today()
        if self._giorno_memoria == oggi:
            return
        if not self.memoria_mb:
            return
        if not self._memoria_riferimento:
            # il riferimento a buffer vuoti conta come crescita i dodici
            # fotogrammi di ogni telecamera: a 2048 px fino a 100 MB l'una, e il
            # rapporto giornaliero segnalerebbe una crescita su una VESTA sana. Una
            # telecamera bloccata non deve però impedire la misura per sempre
            appena_accesa = (self.avviato_il is None
                             or datetime.now() - self.avviato_il < timedelta(minutes=30))
            if (appena_accesa and self.motori
                    and min(m.cicli for m in self.motori.values()) < FINESTRA_MINUTI):
                return
            self._memoria_riferimento = self.memoria_mb
        self._giorno_memoria = oggi
        giorni = 0.0
        if self.avviato_il:
            giorni = (datetime.now() - self.avviato_il).total_seconds() / 86400
        cicli = sum(m.cicli for m in self.motori.values())
        log.info("memoria: %.0f MB (riferimento %.0f MB, in esecuzione da %.1f giorni, "
                 "%d cicli)", self.memoria_mb, self._memoria_riferimento, giorni, cicli)

    def stato_controllo_esterno(self) -> Tuple[bool, str]:
        from .nativa.stato import stato_postazione
        op = stato_postazione(self.istantanea())
        if op.classe in ("guasto", "fermo"):
            return False, f"{op.titolo}: {op.descrizione}"
        if not self._config.invio_attivo:
            return False, "invio delle allerte disattivato: VESTA registra ma non avvisa"
        return True, f"{op.titolo}: {op.descrizione}"

    def _controllo_esterno_se_dovuto(self, simulato: bool = False) -> None:
        url = (self._config.url_controllo_esterno or "").strip().rstrip("/")
        if not url or simulato:
            return
        adesso = time.monotonic()
        if (self._ultimo_controllo_esterno is not None
                and adesso - self._ultimo_controllo_esterno < CONTROLLO_ESTERNO_SECONDI):
            return
        self._ultimo_controllo_esterno = adesso
        sano, descrizione = self.stato_controllo_esterno()
        # /fail fa scattare subito l'avviso del servizio: una sorveglianza
        # degradata (simulata, invio spento, telecamera guasta) si vede da fuori
        # come un PC spento, senza aspettare il rapporto del giorno dopo
        destinazione = url if sano else f"{url}/fail"
        corpo = maschera_credenziali_nel_testo(descrizione)[:1000]
        try:
            import requests
            risposta = requests.post(destinazione, data=corpo.encode("utf-8"), timeout=(5, 10))
            risposta.raise_for_status()
            self.esito_controllo_esterno = "inviato" if sano else "segnalato guasto"
        except Exception as exc:
            # l'URL contiene la chiave del controllo: non deve finire nel registro
            testo = str(exc).replace(url, "***")
            self.esito_controllo_esterno = f"non inviato: {type(exc).__name__}"
            log.warning("controllo esterno non inviato: %s",
                        maschera_credenziali_nel_testo(testo))

    def _segnala_ripartenza_se_dovuta(self, adesso: datetime) -> None:
        if any(getattr(m.sorgente, "tempo_simulato", False) for m in self.motori.values()):
            return
        avvio_windows = self.avvio_sistema()
        if avvio_windows is None or adesso - avvio_windows > RIPARTENZA_ENTRO:
            return
        # chi riapre VESTA a mano poco dopo il riavvio non deve ricevere un
        # secondo messaggio per la stessa interruzione
        gia = self.storico.ultimo_istante("ripartenza_dopo_riavvio")
        if gia and gia >= avvio_windows:
            return
        righe = [f"Windows riavviato alle {avvio_windows:%H:%M} del {avvio_windows:%d/%m}.",
                 f"VESTA ripartita alle {adesso:%H:%M}."]
        prima = self.storico.ultimo_istante_prima(avvio_windows)
        if prima:
            minuti = (adesso - prima).total_seconds() / 60.0
            righe += [f"Ultima registrazione prima del riavvio: {prima:%d/%m %H:%M}.",
                      f"Sorveglianza ferma per circa {minuti:.0f} minuti."]
        else:
            righe.append("Lo storico non ha registrazioni precedenti: la durata del "
                         "fermo non è nota.")
        self.storico.registra({"istante": adesso, "stato": "ripartenza_dopo_riavvio",
                               "allerta": False, "dettaglio": " ".join(righe)})
        if self._config.notifiche_sospese:
            return
        self.coda.accoda({"istante": adesso, "azimut": None, "conteggio": 0,
                          "minuti_persistenza": 0, "confidenza_rilevatore": 0.0,
                          "punteggio_verifica": 0.0, "ripartenza": "\n".join(righe)})

    def _rapporto_giornaliero_se_dovuto(self, adesso: datetime, simulato: bool) -> None:
        if not self._config.rapporto_giornaliero or simulato:
            return
        if adesso.hour < int(self._config.ora_rapporto_giornaliero):
            return
        ultimo = self.storico.ultimo_istante("rapporto_giornaliero")
        if ultimo and ultimo.date() >= adesso.date():
            return

        giorno = self.storico.riepilogo(giorni=1)
        quante = len(self.motori) or 1
        righe = [f"Telecamere attive: {quante}",
                 f"Fotogrammi nelle ultime 24 ore: {giorno['cicli']}",
                 f"Allerte: {giorno['allerte']}"]
        regolare = True
        if self.memoria_mb and self._memoria_riferimento:
            righe.append(f"Memoria: {self.memoria_mb:.0f} MB "
                         f"(riferimento {self._memoria_riferimento:.0f} MB)")
            if (self.memoria_mb > self._memoria_riferimento * 2
                    and self.memoria_mb - self._memoria_riferimento > 300):
                righe.append("⚠️ Uso di memoria in crescita: "
                             "riavviare VESTA e segnalare il problema.")
                regolare = False
        for m in self.motori.values():
            if m.errori_consecutivi:
                righe.append(f"⚠️ {m.telecamera.nome} non raggiungibile da "
                             f"{m.errori_consecutivi} cicli "
                             f"({m.ultimo_errore or 'motivo sconosciuto'}).")
                regolare = False
        if giorno["cicli"] == 0:
            righe.append("⚠️ Nessun fotogramma analizzato: controllare le sorgenti.")
            regolare = False
        scadenza = adesso - REINVIO_ENTRO
        in_attesa = self.storico.non_consegnate(scadenza)
        if in_attesa:
            righe.append(f"⚠️ Allerte ancora da consegnare: {in_attesa}. "
                         "VESTA le reinvia appena Telegram risponde.")
            regolare = False
        # dall'ultimo rapporto arrivato, comprese le allerte che dava ancora in
        # attesa: i rapporti non consegnati non le hanno dette a nessuno
        arrivato = self.storico.ultimo_istante("rapporto_giornaliero", consegnato=True)
        scadute = self.storico.non_consegnate(
            arrivato - REINVIO_ENTRO if arrivato else datetime.min, scadenza)
        if scadute:
            righe.append(f"⚠️ Allerte mai consegnate: {scadute}. Sono passate più di 24 ore "
                         "e VESTA non le reinvia più: controllare la pagina Storico.")
            regolare = False
        if self.esito_copia:
            righe.append(f"⚠️ Copia di sicurezza dello storico non riuscita ({self.esito_copia}).")
            regolare = False
        accesso = self.stato_accesso_automatico()
        if accesso is not None and not accesso.funziona:
            righe.append("⚠️ Accesso automatico a Windows non pronto: dopo "
                         "un'interruzione di corrente VESTA non riparte da sola "
                         "(" + accesso.descrizione() + "). Si configura in "
                         "Impostazioni, Avvio con Windows.")
            regolare = False
        riga_modifiche, anomale = _riga_modifiche(
            self.leggi_modifiche(dal=ultimo or adesso - timedelta(hours=24), al=adesso))
        if riga_modifiche:
            righe.append(riga_modifiche)
            regolare = regolare and not anomale

        evento = {"istante": adesso, "stato": "rapporto_giornaliero", "allerta": False,
                  "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0, "conteggio": 0,
                  "dettaglio": " ".join(righe)}
        messaggio = {
            "istante": adesso, "azimut": None, "conteggio": 0,
            "minuti_persistenza": 0, "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0,
            "rapporto_giornaliero": "\n".join(righe), "rapporto_regolare": regolare,
        }
        with self.coda.prenotazione:
            try:
                messaggio["id"] = self.storico.registra(
                    evento, messaggio if self._invio_dovuto() else None)
            except Exception as exc:
                log.error("rapporto giornaliero non scritto nello storico: %s", exc)
            if not self._config.notifiche_sospese:
                self.coda.accoda(messaggio)


MODIFICHE_NEL_RAPPORTO = 3


def _scrivi_esito_consegna(storico: Storico, evento: Dict[str, Any], invio) -> None:
    # un invio simulato non cambia se il messaggio è dovuto: lo ha deciso la
    # registrazione. Il rapporto tiene nel dettaglio il suo testo
    consegnato = None if invio.simulato else invio.consegnato
    if evento.get("reinvio") and invio.consegnato:
        log.info("messaggio Telegram consegnato in ritardo (evento %s)", evento["id"])
    dettaglio = None if evento.get("rapporto_giornaliero") else invio.dettaglio
    try:
        storico.aggiorna_consegna(int(evento["id"]), consegnato, dettaglio)
    except Exception as exc:
        log.error("esito della consegna non scritto nello storico: %s", exc)


# su un PC che resta acceso da solo, il rapporto è l'unico posto dove la squadra
# vede che qualcuno ha cambiato una soglia misurata o ha spento le allerte
def _riga_modifiche(voci: List[Dict[str, Any]]) -> Tuple[str, bool]:
    modifiche = [m for v in voci for m in v.get("modifiche") or []]
    if not modifiche:
        return "", False
    anomale = any(m.get("avanzata")
                  or (m.get("chiave") == "invio_attivo" and m.get("dopo") is False)
                  or (m.get("chiave") == "notifiche_sospese" and m.get("dopo") is True)
                  for m in modifiche)
    chi = ", ".join(sorted({str(v.get("utente") or "?") for v in voci}))
    testo = "; ".join(descrivi_modifica(m) for m in modifiche[:MODIFICHE_NEL_RAPPORTO])
    altre = len(modifiche) - MODIFICHE_NEL_RAPPORTO
    if altre > 0:
        testo += f" e altre {altre}"
    return (("⚠️ " if anomale else "") + f"Impostazioni cambiate dall'ultimo rapporto "
            f"(utente {chi}): {testo}."), anomale


_CARATTERI_NON_AMMESSI = re.compile(r"[^A-Za-z0-9]+")


# il nome della telecamera lo scrive l'utente: finisce in un nome di file, e su
# Windows due punti o una barra bastano a far fallire il salvataggio dell'immagine
def _nome_file_sicuro(nome: str) -> str:
    pulito = _CARATTERI_NON_AMMESSI.sub("-", (nome or "").strip()).strip("-")
    return pulito[:40] or "telecamera"


def _disegna_riquadro(frame, esito: Dict[str, Any]):
    fuori = frame.copy()
    bbox = esito.get("bbox")
    if not bbox:
        return fuori
    k = max(1.0, frame.shape[1] / 1024.0)
    tratto = max(2, int(round(2 * k)))
    x1, y1, x2, y2 = (int(v) for v in bbox)
    # giallo per la segnalazione manuale, arancione per il rilevatore: nell'immagine
    # si deve vedere chi ha tracciato il riquadro
    colore = (40, 210, 250) if esito.get("manuale") else (40, 160, 220)
    cv2.rectangle(fuori, (x1, y1), (x2, y2), colore, tratto)
    parti = ["MANUALE"] if esito.get("manuale") else []
    if esito.get("confidenza_rilevatore"):
        parti.append(f"conf {esito['confidenza_rilevatore']:.2f}")
    if esito.get("punteggio_verifica"):
        parti.append(f"verifica {esito['punteggio_verifica']:.2f}")
    if esito.get("azimut") is not None:
        parti.append(f"{esito['azimut']:.0f}°")
    if parti:
        testo = "  ".join(parti)
        scala_testo = 0.55 * k
        spessore = max(1, int(round(k)))
        margine = int(round(5 * k))
        (tw, th), _ = cv2.getTextSize(testo, cv2.FONT_HERSHEY_SIMPLEX, scala_testo, spessore)
        alta, larga = fuori.shape[:2]
        etichetta_l, etichetta_a = tw + 2 * margine, th + 2 * margine
        cx = max(0, min(x1, larga - etichetta_l))
        cy = y1 - etichetta_a if y1 - etichetta_a >= 0 else min(y2, alta - etichetta_a)
        cy = max(0, cy)
        cv2.rectangle(fuori, (cx, cy), (cx + etichetta_l, cy + etichetta_a),
                      colore, -1)
        cv2.putText(fuori, testo, (cx + margine, cy + etichetta_a - margine),
                    cv2.FONT_HERSHEY_SIMPLEX, scala_testo, (20, 20, 20), spessore, cv2.LINE_AA)
    return fuori


def _serializza(evento: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not evento:
        return {}
    fuori = {}
    for k, v in evento.items():
        if isinstance(v, datetime):
            fuori[k] = v.isoformat()
        elif isinstance(v, (np.integer, np.floating)):
            fuori[k] = v.item()
        elif isinstance(v, (list, tuple)):
            fuori[k] = list(v)
        else:
            fuori[k] = v
    return fuori


def configura_log(verboso: bool = False) -> None:
    FILE_LOG.parent.mkdir(parents=True, exist_ok=True)
    formato = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    log.setLevel(logging.DEBUG if verboso else logging.INFO)
    log.handlers.clear()
    su_file = RotatingFileHandler(FILE_LOG, maxBytes=2_000_000, backupCount=3,
                                  encoding="utf-8")
    su_file.setFormatter(formato)
    log.addHandler(su_file)
    if sys.stderr is not None:
        a_schermo = logging.StreamHandler()
        a_schermo.setFormatter(formato)
        log.addHandler(a_schermo)
