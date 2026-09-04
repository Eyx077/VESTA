#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import logging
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
from .config import (Config, CARTELLA_EVIDENZE, FILE_DB, FILE_LOG,
                     maschera_credenziali, maschera_credenziali_ovunque,
                     memoria_processo_mb)
from .notifiche import CodaInvio, NotificatoreTelegram
from .rilevatori import Rilevatore, costruisci_rilevatore
from .sorgenti import FrameNonDisponibile, SorgenteFrame, costruisci_sorgente
from .temporale import (MascheraStatica, PipelineTemporale, RilevatoreATile,
                        azimut_da_x)

log = logging.getLogger("vesta")

WATCHDOG_SOGLIA = 3
WATCHDOG_RICORDA = 360
MAX_EVENTI_MEMORIA = 300

SCARTO_FOTO_MINUTI = 10


class Storico:
    def __init__(self, percorso: Path = FILE_DB) -> None:
        self.percorso = Path(percorso)
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        self._lucchetto = threading.Lock()
        self._riepilogo_cache: Optional[Tuple[int, float, Dict[str, Any]]] = None
        self._crea()

    def _connetti(self) -> sqlite3.Connection:
        c = sqlite3.connect(str(self.percorso), timeout=15)
        c.row_factory = sqlite3.Row
        return c

    def _crea(self) -> None:
        with self._lucchetto, self._connetti() as c:
            c.execute("""
                CREATE TABLE IF NOT EXISTS eventi (
                    id            INTEGER PRIMARY KEY AUTOINCREMENT,
                    istante       TEXT    NOT NULL,
                    stato         TEXT    NOT NULL,
                    allerta       INTEGER NOT NULL DEFAULT 0,
                    confidenza_a  REAL,
                    punteggio_b   REAL,
                    conteggio     INTEGER,
                    minuti        REAL,
                    azimut        REAL,
                    bbox          TEXT,
                    metriche      TEXT,
                    evidenza      TEXT,
                    consegnato    INTEGER,
                    dettaglio     TEXT
                )""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_istante ON eventi(istante)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_allerta ON eventi(allerta)")

    def registra(self, evento: Dict[str, Any]) -> int:
        istante = evento.get("istante")
        with self._lucchetto, self._connetti() as c:
            cur = c.execute(
                """INSERT INTO eventi (istante, stato, allerta, confidenza_a, punteggio_b,
                                       conteggio, minuti, azimut, bbox, metriche,
                                       evidenza, consegnato, dettaglio)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    (istante.isoformat() if isinstance(istante, datetime) else str(istante)),
                    evento.get("stato", "?"),
                    1 if evento.get("allerta") else 0,
                    float(evento.get("confidenza_a") or 0.0),
                    float(evento.get("punteggio_b") or 0.0),
                    int(evento.get("conteggio") or 0),
                    float(evento.get("minuti_persistenza") or 0.0),
                    evento.get("azimut"),
                    json.dumps(evento.get("bbox")) if evento.get("bbox") else None,
                    json.dumps(evento.get("metriche_b") or {}),
                    evento.get("evidenza"),
                    (1 if evento.get("consegnato") else 0) if evento.get("allerta") else None,
                    evento.get("dettaglio"),
                ),
            )
            self._riepilogo_cache = None
            return int(cur.lastrowid)

    def aggiorna_consegna(self, evento_id: int, consegnato: bool, dettaglio: str) -> None:
        with self._lucchetto, self._connetti() as c:
            c.execute("UPDATE eventi SET consegnato = ?, dettaglio = ? WHERE id = ?",
                      (1 if consegnato else 0, dettaglio, int(evento_id)))

    def ultimo_istante(self, stato: str) -> Optional[datetime]:
        with self._lucchetto, self._connetti() as c:
            riga = c.execute(
                "SELECT istante FROM eventi WHERE stato = ? "
                "ORDER BY id DESC LIMIT 1", (stato,)).fetchone()
        if not riga:
            return None
        try:
            return datetime.fromisoformat(str(riga["istante"]))
        except ValueError:
            return None

    def per_id(self, evento_id: int) -> Optional[Dict[str, Any]]:
        with self._lucchetto, self._connetti() as c:
            riga = c.execute(
                "SELECT * FROM eventi WHERE id = ?", (int(evento_id),)
            ).fetchone()
        return dict(riga) if riga else None

    def pota(self, giorni: int) -> Dict[str, int]:
        limite = (datetime.now() - timedelta(days=int(giorni))).isoformat()
        with self._lucchetto, self._connetti() as c:
            # i nomi dei file si leggono PRIMA della DELETE: dopo non ci sono piu'
            da_togliere = {r["evidenza"] for r in c.execute(
                "SELECT evidenza FROM eventi "
                "WHERE istante < ? AND allerta = 0 AND evidenza IS NOT NULL",
                (limite,)) if r["evidenza"]}
            righe = c.execute("DELETE FROM eventi WHERE istante < ? AND allerta = 0",
                              (limite,)).rowcount
            tenute = {r["evidenza"] for r in c.execute(
                "SELECT evidenza FROM eventi WHERE evidenza IS NOT NULL") if r["evidenza"]}
            self._riepilogo_cache = None
        da_togliere -= tenute

        scadenza = time.time() - int(giorni) * 86400
        if CARTELLA_EVIDENZE.is_dir():
            for f in CARTELLA_EVIDENZE.glob("*.jpg"):
                if str(f) not in tenute and f.stat().st_mtime < scadenza:
                    da_togliere.add(str(f))

        file_tolti = byte = 0
        for nome in da_togliere:
            try:
                f = Path(nome)
                peso = f.stat().st_size
                f.unlink()
            except OSError:
                continue
            file_tolti += 1
            byte += peso

        return {"righe": max(0, righe), "file": file_tolti, "byte": byte}

    def ultimi(self, limite: int = 100, solo_allerte: bool = False) -> List[Dict[str, Any]]:
        dove = "WHERE allerta = 1" if solo_allerte else ""
        with self._lucchetto, self._connetti() as c:
            righe = c.execute(
                f"SELECT * FROM eventi {dove} ORDER BY id DESC LIMIT ?", (int(limite),)
            ).fetchall()
        return [dict(r) for r in righe]

    def riepilogo(self, giorni: int = 7) -> Dict[str, Any]:
        cache = self._riepilogo_cache
        if cache and cache[0] == giorni and (time.monotonic() - cache[1]) < 60.0:
            return cache[2]
        da = (datetime.now() - timedelta(days=giorni)).isoformat()
        with self._lucchetto, self._connetti() as c:
            tot = c.execute("SELECT COUNT(*) n FROM eventi WHERE istante >= ?", (da,)).fetchone()["n"]
            allerte = c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND allerta = 1", (da,)).fetchone()["n"]
            scartati = c.execute(
                "SELECT COUNT(*) n FROM eventi WHERE istante >= ? AND stato = 'scartato_da_B'", (da,)).fetchone()["n"]
            totale_storico = c.execute("SELECT COUNT(*) n FROM eventi").fetchone()["n"]
        riepilogo = {
            "giorni": giorni, "cicli": tot, "allerte": allerte,
            "scartati_da_B": scartati, "totale_storico": totale_storico,
            "allerte_al_giorno": round(allerte / max(1, giorni), 2),
        }
        self._riepilogo_cache = (giorni, time.monotonic(), riepilogo)
        return riepilogo


# le chiavi che impongono un riavvio del motore: toccano sorgente, pesi o analisi.
# una prova controlla che siano ancora campi di Config -- una chiave sparita dal
# dataclass resta qui a far credere che qualcosa faccia riavviare, e non riavvia niente
CHIAVI_PESANTI = {"sorgente", "pesi", "pesi_personali", "intervallo_sec",
                  "tiling", "tile_lato", "imgsz", "conf_rilevatore", "iou",
                  "lato_analisi"}


class MotoreVesta:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.storico = Storico()
        self.notificatore = NotificatoreTelegram(
            token=config.telegram_token, chat_id=config.telegram_chat_id,
            invio_reale=config.invio_reale, postazione=config.postazione,
        )
        self.coda = CodaInvio(self.notificatore)
        self.coda.alla_consegna = self._consegna_conclusa

        self.sorgente: Optional[SorgenteFrame] = None
        self.rilevatore: Optional[Rilevatore] = None
        self.pipeline: Optional[PipelineTemporale] = None

        self._thread: Optional[threading.Thread] = None
        self._ferma = threading.Event()
        self._forza = threading.Event()
        self._lucchetto = threading.RLock()

        self.stato = "fermo"
        self.avviato_il: Optional[datetime] = None
        self.cicli = 0
        self._ultimo_ciclo: Optional[float] = None
        self._ultima_foto_scarto: Optional[datetime] = None
        self.memoria_mb = 0.0
        self._memoria_avvio = 0.0
        self._sorgente_dimostrazione: Optional[str] = None
        self._giorno_memoria: Optional[date] = None
        self.errori_consecutivi = 0
        self.ultimo_errore = None
        self.ultimo_evento: Optional[Dict[str, Any]] = None
        self.eventi_recenti: List[Dict[str, Any]] = []
        self.cooldown_fino: Optional[datetime] = None
        self._ultima_potatura: Optional[float] = None
        self.orologio: Optional[datetime] = None
        self.prossimo_ciclo: Optional[datetime] = None
        self.ultimo_jpeg: Optional[bytes] = None
        self.ultimo_jpeg_ora: Optional[datetime] = None
        self.ultimo_jpeg_pulito: Optional[bytes] = None
        self.anteprima_fallita = 0
        self.millisecondi_inferenza = 0.0
        self.allerta_in_corso = False

    @property
    def ultimo_errore(self) -> Optional[str]:
        return self._ultimo_errore

    @ultimo_errore.setter
    def ultimo_errore(self, valore: Optional[str]) -> None:
        self._ultimo_errore = maschera_credenziali_ovunque(valore) if valore else valore


    def prepara(self) -> None:
        cfgmod.prepara_cartelle()

        quale = self._sorgente_dimostrazione or self.config.sorgente
        self.sorgente = costruisci_sorgente(quale, self.config.intervallo_sec)
        try:
            self.sorgente.apri()
        except Exception as exc:
            log.warning("sorgente non pronta all'avvio: %s", exc)

        base = costruisci_rilevatore(self.config, percorso_pesi_configurati(self.config))
        base.carica()
        self.rilevatore = (RilevatoreATile(base, lato=self.config.tile_lato)
                           if self.config.tiling else base)

        self.pipeline = PipelineTemporale(
            soglia_modello_a=self.config.soglia_modello_a,
            soglia_verifica=self.config.soglia_verifica_b,
            k=self.config.persistenza_k,
            n=self.config.persistenza_n,
            maschera=MascheraStatica(self.config.zone_ignorate),
            fov_gradi=self.config.fov_gradi,
            azimut_centro=self.config.azimut_centro,
            lato_analisi=self.config.lato_analisi_effettivo(),
        )
        log.info("motore pronto: tiling=%s analisi=%dpx sorgente=%s",
                 self.config.tiling, self.config.lato_analisi_effettivo(), self.sorgente.nome)


    def avvia(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.prepara()
        self._ferma.clear()
        self.coda.avvia()
        self.avviato_il = datetime.now()
        self._thread = threading.Thread(target=self._giro, name="vesta-motore", daemon=True)
        self._thread.start()
        self.stato = "in vigilanza"

    def dimostrazione(self, cartella: Optional[str]) -> None:
        era_attivo = self.attivo
        if era_attivo:
            self.ferma()
        # solo in RAM, mai in config.json: non deve sopravvivere a un riavvio
        self._sorgente_dimostrazione = str(cartella) if cartella else None
        log.info("dimostrazione: %s", cartella or "finita, si torna alla telecamera")
        self.avvia()
        if not era_attivo:
            log.info("il motore era fermo: la dimostrazione lo ha avviato")

    def ferma(self, attesa: float = 5.0) -> None:
        self._ferma.set()
        self._forza.set()
        if self._thread:
            self._thread.join(timeout=attesa)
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

    def forza_ciclo(self) -> None:
        self._forza.set()


    def _giro(self) -> None:
        tempo_virtuale = datetime.now()
        simulato = getattr(self.sorgente, "tempo_simulato", False)

        while not self._ferma.is_set():
            adesso = tempo_virtuale if simulato else datetime.now()
            self.orologio = adesso
            try:
                self._un_ciclo(adesso)
            except Exception as exc:
                self.ultimo_errore = f"{type(exc).__name__}: {exc}"
                log.exception("errore nel ciclo")
                self.stato = "errore"

            self.cicli += 1
            self._ultimo_ciclo = time.monotonic()
            self.memoria_mb = memoria_processo_mb()
            self._pota_se_e_ora()
            self._memoria_se_e_ora()
            self._battito_se_e_ora(adesso, simulato)

            if simulato:
                tempo_virtuale += timedelta(seconds=self.config.intervallo_sec)
                self.prossimo_ciclo = tempo_virtuale
                attesa = 0.35 if not self._ferma.is_set() else 0.0
            else:
                attesa = self._secondi_al_prossimo_minuto()
                self.prossimo_ciclo = datetime.now() + timedelta(seconds=attesa)
            self.stato = "in attesa" if not self._ferma.is_set() else "fermo"
            self._forza.wait(timeout=attesa)
            self._forza.clear()

    def _pota_se_e_ora(self) -> None:
        adesso = time.monotonic()
        if self._ultima_potatura is not None and adesso - self._ultima_potatura < 86400:
            return
        self._ultima_potatura = adesso
        try:
            tolto = self.storico.pota(self.config.giorni_diagnostica)
        except Exception as exc:
            log.error("potatura non riuscita: %s", exc)
            return
        if tolto["righe"] or tolto["file"]:
            log.info("potatura: %d righe e %d foto di diagnostica oltre i %d giorni "
                     "(%.1f MB liberati); le allerte restano",
                     tolto["righe"], tolto["file"], self.config.giorni_diagnostica,
                     tolto["byte"] / 1_048_576)

    def _memoria_se_e_ora(self) -> None:
        oggi = date.today()
        if self._giorno_memoria == oggi:
            return
        self._giorno_memoria = oggi
        if not self.memoria_mb:
            return
        if not self._memoria_avvio:
            self._memoria_avvio = self.memoria_mb
        giorni = 0.0
        if self.avviato_il:
            giorni = (datetime.now() - self.avviato_il).total_seconds() / 86400
        log.info("memoria: %.0f MB (al primo giro %.0f MB, accesa da %.1f giorni, "
                 "%d cicli)", self.memoria_mb, self._memoria_avvio, giorni, self.cicli)

    def _battito_se_e_ora(self, adesso: datetime, simulato: bool) -> None:
        if not self.config.battito or simulato:
            return
        if adesso.hour < int(self.config.battito_ora):
            return
        ultimo = self.storico.ultimo_istante("battito")
        if ultimo and ultimo.date() >= adesso.date():
            return

        giorno = self.storico.riepilogo(giorni=1)
        righe = [f"Fotogrammi nelle ultime 24 ore: {giorno['cicli']}",
                 f"Allerte: {giorno['allerte']}"]
        sano = True
        if self.memoria_mb and self._memoria_avvio:
            righe.append(f"Memoria: {self.memoria_mb:.0f} MB "
                         f"(al primo giro {self._memoria_avvio:.0f} MB)")
            if (self.memoria_mb > self._memoria_avvio * 2
                    and self.memoria_mb - self._memoria_avvio > 300):
                righe.append("⚠️ La memoria continua a salire: "
                             "conviene riavviare VESTA e segnalarlo.")
                sano = False
        if self.errori_consecutivi:
            righe.append(f"⚠️ Telecamera muta da {self.errori_consecutivi} cicli "
                         f"({self.ultimo_errore or 'motivo ignoto'}).")
            sano = False
        elif giorno["cicli"] == 0:
            righe.append("⚠️ Nessun fotogramma analizzato: controlla la sorgente.")
            sano = False

        evento = {"istante": adesso, "stato": "battito", "allerta": False,
                  "confidenza_a": 0.0, "punteggio_b": 0.0, "conteggio": 0,
                  "dettaglio": " ".join(righe)}
        self._registra(evento)
        if self.config.pausa_admin:
            return
        self.coda.accoda({
            "istante": adesso, "azimut": None, "conteggio": 0,
            "minuti_persistenza": 0, "confidenza_a": 0.0, "punteggio_b": 0.0,
            "battito": "\n".join(righe), "battito_ok": sano,
        })

    def _secondi_al_prossimo_minuto(self) -> float:
        passo = max(5, int(self.config.intervallo_sec))
        adesso = time.time()
        return max(1.0, passo - (adesso % passo))

    def _un_ciclo(self, adesso: datetime) -> None:
        self.stato = "cattura"
        try:
            frame = self.sorgente.leggi(adesso)
            self.errori_consecutivi = 0
        except FrameNonDisponibile as exc:
            self._telecamera_muta(adesso, str(exc))
            return

        self._aggiorna_anteprima(frame, None, adesso)

        self.stato = "analisi"
        risultato = self.rilevatore.analizza(frame)
        if risultato is None:
            risultato = type("V", (), {"confidenza": 0.0, "rilevamenti": [], "errore": None})()
        self.millisecondi_inferenza = float(getattr(risultato, "millisecondi", 0.0) or 0.0)
        if getattr(risultato, "errore", None):
            self.ultimo_errore = risultato.errore
            log.error("inferenza fallita: %s", risultato.errore)

        esito = self.pipeline.passo(adesso, frame, risultato)
        self._aggiorna_anteprima(frame, esito.get("bbox"), adesso)

        in_cooldown = bool(self.cooldown_fino and adesso < self.cooldown_fino)
        if esito["allerta"] and in_cooldown:
            esito["stato"] = "in_cooldown"
            esito["allerta"] = False
            self.allerta_in_corso = True
        elif not esito["allerta"]:
            if self.cooldown_fino and adesso >= self.cooldown_fino:
                self.cooldown_fino = None
            self.allerta_in_corso = False

        evidenza = None
        if esito["stato"] in {"allerta", "in_cooldown"} or self._vale_una_foto(esito, adesso):
            evidenza = self._salva_evidenza(frame, esito, adesso)
            esito["evidenza"] = evidenza

        if esito["allerta"]:
            if self.config.pausa_admin:
                esito["stato"] = "sospeso_admin"
                esito["dettaglio"] = "notifiche in pausa dall'amministratore"
                self.stato = "allerta sospesa"
            else:
                self.stato = "allerta"
                esito["ri_allerta"] = self.allerta_in_corso
                esito["soglia_a"] = self.config.soglia_modello_a
                esito["soglia_b"] = self.config.soglia_verifica_b
                esito["consegnato"] = False
                esito["dettaglio"] = "in consegna"
                self.cooldown_fino = adesso + timedelta(minutes=self.config.cooldown_minuti)
                self.allerta_in_corso = True
                self._registra(esito)
                self.coda.accoda(esito, Path(evidenza) if evidenza else None)
                return

        self._registra(esito)


    def _telecamera_muta(self, adesso: datetime, motivo: str) -> None:
        self.errori_consecutivi += 1
        self.ultimo_errore = motivo
        self.stato = "telecamera muta"
        evento = {
            "istante": adesso, "stato": "camera_offline", "allerta": False,
            "confidenza_a": 0.0, "punteggio_b": 0.0, "conteggio": 0,
            "dettaglio": motivo,
        }
        n = self.errori_consecutivi
        oltre = n - WATCHDOG_SOGLIA
        if oltre >= 0 and oltre % WATCHDOG_RICORDA == 0:
            log.error("watchdog: %d cicli senza fotogramma (%s)", self.errori_consecutivi, motivo)
            if not self.config.pausa_admin:
                self.coda.accoda({
                    "istante": adesso, "azimut": None, "conteggio": 0, "minuti_persistenza": 0,
                    "confidenza_a": 0.0, "punteggio_b": 0.0,
                    "avviso_tecnico": f"Telecamera non raggiungibile da {self.errori_consecutivi} cicli: {motivo}",
                })
            evento["stato"] = "watchdog_allerta"
        self._registra(evento)


    def _consegna_conclusa(self, evento: Dict[str, Any], invio) -> None:
        evento["consegnato"] = invio.consegnato
        evento["dettaglio"] = invio.dettaglio
        identificativo = evento.get("id")
        if identificativo:
            try:
                self.storico.aggiorna_consegna(int(identificativo), invio.consegnato,
                                               invio.dettaglio)
            except Exception as exc:
                log.error("esito della consegna non scritto nello storico: %s", exc)
        with self._lucchetto:
            for riga in self.eventi_recenti:
                if riga.get("id") == identificativo:
                    riga["consegnato"] = invio.consegnato
                    riga["dettaglio"] = invio.dettaglio
                    break
        if not invio.consegnato and not invio.simulato:
            log.error("messaggio Telegram non consegnato: %s", invio.dettaglio)

    def _registra(self, evento: Dict[str, Any]) -> None:
        try:
            evento["id"] = self.storico.registra(evento)
        except Exception as exc:
            log.error("storico non scrivibile: %s", exc)
        with self._lucchetto:
            self.ultimo_evento = evento
            self.eventi_recenti.insert(0, _serializza(evento))
            del self.eventi_recenti[MAX_EVENTI_MEMORIA:]

    def _vale_una_foto(self, esito: Dict[str, Any], adesso: datetime) -> bool:
        if esito["stato"] != "scartato_da_B":
            return False
        ultima = self._ultima_foto_scarto
        if ultima and (adesso - ultima) < timedelta(minutes=SCARTO_FOTO_MINUTI):
            esito["dettaglio"] = (esito.get("dettaglio") or "") + \
                f" (foto non salvata: una ogni {SCARTO_FOTO_MINUTI} min)"
            return False
        self._ultima_foto_scarto = adesso
        return True

    def _salva_evidenza(self, frame, esito: Dict[str, Any], adesso: datetime) -> Optional[str]:
        try:
            CARTELLA_EVIDENZE.mkdir(parents=True, exist_ok=True)
            nome = f"{adesso:%Y%m%d_%H%M%S}_{esito['stato']}.jpg"
            percorso = CARTELLA_EVIDENZE / nome
            cv2.imwrite(str(percorso), _disegna(frame, esito), [cv2.IMWRITE_JPEG_QUALITY, 88])
            return str(percorso)
        except Exception as exc:
            log.error("evidenza non salvata: %s", exc)
            return None

    def _aggiorna_anteprima(self, frame, bbox, adesso: datetime) -> None:
        try:
            piccolo = frame
            if frame.shape[1] > 1024:
                k = 1024 / frame.shape[1]
                piccolo = cv2.resize(frame, (1024, int(frame.shape[0] * k)))
                if bbox:
                    bbox = tuple(int(v * k) for v in bbox)
            disegnato = _disegna(piccolo, {"bbox": bbox}) if bbox else piccolo
            ok, buf = cv2.imencode(".jpg", disegnato, [cv2.IMWRITE_JPEG_QUALITY, 78])
            if not ok:
                raise RuntimeError("imencode ha rifiutato il fotogramma")
        except Exception as exc:
            # l'ora NON avanza: altrimenti la finestra data un'immagine vecchia come fresca
            self.anteprima_fallita += 1
            log.error("anteprima non aggiornata (%d di fila): %s",
                      self.anteprima_fallita, maschera_credenziali_ovunque(f"{type(exc).__name__}: {exc}"))
            return
        self.ultimo_jpeg = buf.tobytes()
        self.ultimo_jpeg_ora = adesso
        self.anteprima_fallita = 0
        if bbox is None:
            # la chiamata senza bbox arriva sempre per prima nel ciclo: costa zero
            # tenersela, e la segnalazione a mano non deve marcare sopra il riquadro
            # gia' disegnato dalla rete
            self.ultimo_jpeg_pulito = self.ultimo_jpeg


    def segnala_a_mano(self, bbox_normalizzata, jpeg: Optional[bytes] = None,
                       nota: str = "") -> str:
        immagine = jpeg or self.ultimo_jpeg_pulito or self.ultimo_jpeg
        if not immagine:
            raise RuntimeError("non c'e' ancora nessun fotogramma da segnalare")
        frame = cv2.imdecode(np.frombuffer(immagine, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError("il fotogramma da segnalare non e' leggibile")

        alta, larga = frame.shape[:2]
        x1, y1, x2, y2 = (float(v) for v in bbox_normalizzata)
        x1, x2 = sorted((x1, x2))
        y1, y2 = sorted((y1, y2))
        riquadro = (int(round(max(0.0, x1) * larga)), int(round(max(0.0, y1) * alta)),
                    int(round(min(1.0, x2) * larga)), int(round(min(1.0, y2) * alta)))
        if riquadro[2] - riquadro[0] < 4 or riquadro[3] - riquadro[1] < 4:
            raise RuntimeError("il rettangolo e' troppo piccolo: rifallo piu' largo")

        adesso = self.orologio or datetime.now()
        evento: Dict[str, Any] = {
            "istante": adesso,
            "stato": "allerta_manuale",
            "allerta": True,
            "manuale": True,
            "bbox": riquadro,
            "azimut": round(azimut_da_x(
                (riquadro[0] + riquadro[2]) / 2.0, larga,
                self.config.fov_gradi, self.config.azimut_centro), 1),
            "confidenza_a": 0.0,
            "punteggio_b": 0.0,
            "conteggio": 0,
            "minuti_persistenza": 0,
            "consegnato": False,
            "dettaglio": (nota or "segnalazione manuale dell'operatore") + " -- in consegna",
        }
        evidenza = self._salva_evidenza(frame, evento, adesso)
        evento["evidenza"] = evidenza

        # pausa e cooldown fermano il sistema AUTOMATICO perche' non si ripeta da
        # solo; qui a premere e' una persona, ed e' esattamente il caso opposto
        self.cooldown_fino = adesso + timedelta(minutes=self.config.cooldown_minuti)
        self.allerta_in_corso = True
        self._registra(evento)
        self.coda.accoda(evento, Path(evidenza) if evidenza else None)
        return "segnalazione manuale inviata"

    def istantanea(self) -> Dict[str, Any]:
        with self._lucchetto:
            eventi = list(self.eventi_recenti[:40])
        sorgente = self.sorgente.stato() if self.sorgente else {}
        if sorgente.get("sorgente"):
            sorgente = {**sorgente,
                        "sorgente": maschera_credenziali(str(sorgente["sorgente"]))}
        return {
            "attivo": self.attivo,
            "stato": self.stato,
            "postazione": self.config.postazione,
            "tiling": self.config.tiling,
            "intervallo_sec": self.config.intervallo_sec,
            "lato_analisi": self.config.lato_analisi_effettivo(),
            "modello": getattr(self.rilevatore, "nome", "?"),
            "finto": "FINTO" in str(getattr(self.rilevatore, "nome", "")),
            "avviato_il": self.avviato_il.isoformat() if self.avviato_il else None,
            "cicli": self.cicli,
            "fermo_da": (lambda s: None if s is None else round(s, 1))(
                self.secondi_dall_ultimo_ciclo()),
            "ms_inferenza": round(self.millisecondi_inferenza),
            "memoria_mb": round(self.memoria_mb) or None,
            "dimostrazione": (Path(self._sorgente_dimostrazione).name
                              if self._sorgente_dimostrazione else None),
            "sorgente": sorgente,
            "errori_consecutivi": self.errori_consecutivi,
            "ultimo_errore": self.ultimo_errore,
            "pausa_admin": self.config.pausa_admin,
            "invio_reale": self.config.invio_reale,
            "telegram": {**self.notificatore.diagnostica(),
                         "in_consegna": self.coda.in_attesa},
            "adesso": (self.orologio or datetime.now()).isoformat(),
            "tempo_simulato": bool(getattr(self.sorgente, "tempo_simulato", False)),
            "cooldown_fino": self.cooldown_fino.isoformat() if self.cooldown_fino else None,
            "prossimo_ciclo": self.prossimo_ciclo.isoformat() if self.prossimo_ciclo else None,
            "anteprima_ora": self.ultimo_jpeg_ora.isoformat() if self.ultimo_jpeg_ora else None,
            "anteprima_fallita": self.anteprima_fallita,
            "ultimo_evento": _serializza(self.ultimo_evento) if self.ultimo_evento else None,
            "eventi": eventi,
            "riepilogo": self.storico.riepilogo(),
            "soglie": {
                "modello_a": self.config.soglia_modello_a,
                "verifica_b": self.config.soglia_verifica_b,
                "k": self.config.persistenza_k,
                "n": self.config.persistenza_n,
                "cooldown": self.config.cooldown_minuti,
            },
        }

    def applica_config(self, config: Config) -> List[str]:
        pesanti = CHIAVI_PESANTI
        cambiati = [c for c in config.__dataclass_fields__ if getattr(config, c) != getattr(self.config, c)]
        self.config = config
        self.notificatore.token = config.telegram_token
        self.notificatore.chat_id = config.telegram_chat_id
        self.notificatore.invio_reale = config.invio_reale
        self.notificatore.postazione = config.postazione
        if self.pipeline:
            self.pipeline.soglia_modello_a = config.soglia_modello_a
            self.pipeline.soglia_verifica = config.soglia_verifica_b
            self.pipeline.filtro.k = config.persistenza_k
            self.pipeline.filtro.n = config.persistenza_n
            self.pipeline.maschera = MascheraStatica(config.zone_ignorate)
            self.pipeline.fov_gradi = config.fov_gradi
            self.pipeline.azimut_centro = config.azimut_centro
        return [c for c in cambiati if c in pesanti]


def percorso_pesi_configurati(config: Config) -> Optional[Path]:
    if config.pesi_personali:
        p = Path(config.pesi_personali)
        if p.exists():
            return p
    voce = cfgmod.PESI_DISPONIBILI.get(config.pesi, {})
    nome = voce.get("onnx")
    if not nome:
        return None
    candidato = cfgmod.CARTELLA_PESI / config.pesi / nome
    if candidato.exists():
        return candidato
    for p in sorted(cfgmod.CARTELLA_PESI.glob("**/*")):
        if p.is_file() and str(p).endswith((".onnx", ".tar.gz")):
            return p
    return None


def _disegna(frame, esito: Dict[str, Any]):
    fuori = frame.copy()
    bbox = esito.get("bbox")
    if not bbox:
        return fuori
    k = max(1.0, frame.shape[1] / 1024.0)
    tratto = max(2, int(round(2 * k)))
    x1, y1, x2, y2 = (int(v) for v in bbox)
    # giallo per la mano, azzurro per la rete: nella foto si deve vedere chi ha segnato
    colore = (40, 210, 250) if esito.get("manuale") else (40, 160, 220)
    cv2.rectangle(fuori, (x1, y1), (x2, y2), colore, tratto)
    etichetta = ["A MANO"] if esito.get("manuale") else []
    if esito.get("confidenza_a"):
        etichetta.append(f"A {esito['confidenza_a']:.2f}")
    if esito.get("punteggio_b"):
        etichetta.append(f"B {esito['punteggio_b']:.2f}")
    if esito.get("azimut") is not None:
        etichetta.append(f"{esito['azimut']:.0f}°")
    if etichetta:
        testo = "  ".join(etichetta)
        corpo = 0.55 * k
        spessore = max(1, int(round(k)))
        orlo = int(round(5 * k))
        (tw, th), _ = cv2.getTextSize(testo, cv2.FONT_HERSHEY_SIMPLEX, corpo, spessore)
        alta, larga = fuori.shape[:2]
        cartello_w, cartello_h = tw + 2 * orlo, th + 2 * orlo
        cx = max(0, min(x1, larga - cartello_w))
        cy = y1 - cartello_h if y1 - cartello_h >= 0 else min(y2, alta - cartello_h)
        cy = max(0, cy)
        cv2.rectangle(fuori, (cx, cy), (cx + cartello_w, cy + cartello_h),
                      colore, -1)
        cv2.putText(fuori, testo, (cx + orlo, cy + cartello_h - orlo),
                    cv2.FONT_HERSHEY_SIMPLEX, corpo, (20, 20, 20), spessore, cv2.LINE_AA)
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
