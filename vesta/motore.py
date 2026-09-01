#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/motore.py
Il ciclo che tiene insieme tutto.

    dorme -> cattura -> Modello A -> filtro di persistenza -> Modello B
          -> storico (sempre) -> pausa admin -> allerta -> cooldown -> dorme

DIFFERENZE RISPETTO AL DIAGRAMMA v2.2
-------------------------------------
1. Niente burst a 2 secondi: al suo posto il buffer degli ultimi frame al
   minuto. Il fumo si riconosce dalla dinamica su minuti, non su secondi.
2. Il filtro di persistenza (K rilevazioni su N minuti nella stessa zona)
   sta PRIMA della verifica pesante: cosi' il Modello B gira poche volte al
   giorno invece che a ogni sospetto, e su CPU questo conta.
3. Lo storico registra SEMPRE, anche gli scarti. E' il tuo futuro dataset:
   fra sei mesi vale piu' del codice.
4. Watchdog telecamera promosso da "estensione futura" a funzione di base:
   una telecamera muta che non allarma e' il modo piu' probabile in cui un
   sistema come questo fallisce senza che nessuno se ne accorga.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import sys
import threading
import time
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from . import config as cfgmod
from .config import Config, CARTELLA_EVIDENZE, FILE_DB, FILE_LOG, maschera_credenziali
from .notifiche import NotificatoreTelegram
from .rilevatori import Rilevatore, costruisci_rilevatore
from .sorgenti import FrameNonDisponibile, SorgenteFrame, costruisci_sorgente
from .temporale import MascheraStatica, PipelineTemporale, RilevatoreATile

log = logging.getLogger("vesta")

WATCHDOG_SOGLIA = 3          # cicli falliti consecutivi prima di avvisare
MAX_EVENTI_MEMORIA = 300     # quanti eventi tiene in RAM per l'interfaccia


# =============================================================================
# STORICO PERMANENTE
# =============================================================================

class Storico:
    """
    SQLite invece di un file di testo: puoi interrogarlo.
    "quanti falsi allarmi ho avuto fra le 6 e le 9 di mattina a settembre"
    e' una domanda a cui devi poter rispondere, altrimenti non tari niente.
    """

    def __init__(self, percorso: Path = FILE_DB) -> None:
        self.percorso = Path(percorso)
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        self._lucchetto = threading.Lock()
        # Il riepilogo costa quattro COUNT(*), uno su tutta la tabella, e
        # l'interfaccia lo chiede ogni tre secondi dentro /api/stato: venti
        # volte per ogni ciclo del motore, per rispondere sempre la stessa
        # cosa. Cambia solo quando entra una riga -- oppure quando scorre la
        # finestra dei sette giorni, da cui la scadenza.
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

    def per_id(self, evento_id: int) -> Optional[Dict[str, Any]]:
        """
        Un evento per chiave primaria.

        L'interfaccia chiede la foto di un'allerta col suo id, e prima la
        cercava dentro `ultimi(1000)`: a 1440 cicli al giorno, dopo diciassette
        ore le foto delle allerte diventavano irraggiungibili pur essendo li'
        sul disco -- cioe' proprio quando serviva riguardare cos'era successo
        la notte prima.
        """
        with self._lucchetto, self._connetti() as c:
            riga = c.execute(
                "SELECT * FROM eventi WHERE id = ?", (int(evento_id),)
            ).fetchone()
        return dict(riga) if riga else None

    def pota(self, giorni: int) -> Dict[str, int]:
        """
        Toglie la diagnostica vecchia. **Le allerte non si cancellano mai.**

        A un fotogramma al minuto sono 1440 righe al giorno, e per ognuna che
        supera il filtro di persistenza anche una foto sul disco: senza una
        potatura VESTA riempie il disco del PC in sede e poi si ferma da sola,
        dopo mesi, senza che nessuno colleghi la cosa. E' un guasto che arriva
        in silenzio e sempre nella stagione sbagliata.

        Le allerte restano: sono il verbale di cosa ha visto VESTA e quando, ed
        e' l'unica cosa che si va a rileggere se qualcuno chiede conto di un
        intervento. Sono anche poche -- e' il resto che cresce.

        Ritorna quanto ha tolto: righe, file, byte.
        """
        limite = (datetime.now() - timedelta(days=int(giorni))).isoformat()
        with self._lucchetto, self._connetti() as c:
            # I nomi dei file si leggono PRIMA di cancellare le righe: dopo non
            # si saprebbe piu' quali erano.
            da_togliere = {r["evidenza"] for r in c.execute(
                "SELECT evidenza FROM eventi "
                "WHERE istante < ? AND allerta = 0 AND evidenza IS NOT NULL",
                (limite,)) if r["evidenza"]}
            righe = c.execute("DELETE FROM eventi WHERE istante < ? AND allerta = 0",
                              (limite,)).rowcount
            # Le foto ancora citate da una riga sopravvissuta non si toccano,
            # nemmeno se un'altra riga le nominava.
            tenute = {r["evidenza"] for r in c.execute(
                "SELECT evidenza FROM eventi WHERE evidenza IS NOT NULL") if r["evidenza"]}
            self._riepilogo_cache = None
        da_togliere -= tenute

        # Le foto orfane: scritte da _salva_evidenza e mai arrivate a una riga,
        # perche' il processo e' morto in mezzo. Nessuna le nominerebbe piu'.
        # Si guardano solo quelle piu' vecchie della finestra: cosi' una foto
        # appena scritta non puo' finire qui dentro mentre la riga e' in volo.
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
                continue        # gia' sparita, o il disco e' in sola lettura
            file_tolti += 1
            byte += peso

        # Niente VACUUM: bloccherebbe il database per tutta la durata, e lo
        # spazio liberato SQLite lo riusa comunque per le righe nuove. Il file
        # resta grande quanto il suo massimo storico, e va bene cosi'.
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


# =============================================================================
# MOTORE
# =============================================================================

class MotoreVesta:
    """
    Gira in un thread suo. L'interfaccia non lo chiama mai direttamente:
    legge `istantanea()` e scrive nei comandi. Cosi' se l'interfaccia si
    blocca o nessuno la guarda, la vigilanza continua.
    """

    def __init__(self, config: Config) -> None:
        self.config = config
        self.storico = Storico()
        self.notificatore = NotificatoreTelegram(
            token=config.telegram_token, chat_id=config.telegram_chat_id,
            invio_reale=config.invio_reale, postazione=config.postazione,
        )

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
        self.errori_consecutivi = 0
        self.ultimo_errore: Optional[str] = None
        self.ultimo_evento: Optional[Dict[str, Any]] = None
        self.eventi_recenti: List[Dict[str, Any]] = []
        self.cooldown_fino: Optional[datetime] = None
        self._ultima_potatura: Optional[float] = None
        # L'ora secondo il MOTORE. In dimostrazione la sorgente rigioca il tempo
        # simulato (un minuto d'incendio ogni 0,35 s reali) e tutte le scadenze --
        # cooldown compreso -- sono in quel tempo li'. Confrontarle con l'orologio
        # del browser dava numeri assurdi tipo 'prossimo avviso fra 71 minuti'.
        self.orologio: Optional[datetime] = None
        self.prossimo_ciclo: Optional[datetime] = None
        self.ultimo_jpeg: Optional[bytes] = None
        self.ultimo_jpeg_ora: Optional[datetime] = None
        self.millisecondi_inferenza = 0.0
        self.allerta_in_corso = False

    # -- preparazione --------------------------------------------------------

    def prepara(self) -> None:
        cfgmod.prepara_cartelle()

        self.sorgente = costruisci_sorgente(self.config.sorgente, self.config.intervallo_sec)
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

    # -- ciclo di vita -------------------------------------------------------

    def avvia(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.prepara()
        self._ferma.clear()
        self.avviato_il = datetime.now()
        self._thread = threading.Thread(target=self._giro, name="vesta-motore", daemon=True)
        self._thread.start()
        self.stato = "in vigilanza"

    def ferma(self, attesa: float = 5.0) -> None:
        self._ferma.set()
        self._forza.set()
        if self._thread:
            self._thread.join(timeout=attesa)
        if self.sorgente:
            self.sorgente.chiudi()
        self.stato = "fermo"

    @property
    def attivo(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def forza_ciclo(self) -> None:
        """Il pulsante 'analizza adesso' dell'interfaccia."""
        self._forza.set()

    # -- il giro -------------------------------------------------------------

    def _giro(self) -> None:
        tempo_virtuale = datetime.now()
        simulato = getattr(self.sorgente, "tempo_simulato", False)

        while not self._ferma.is_set():
            adesso = tempo_virtuale if simulato else datetime.now()
            self.orologio = adesso
            try:
                self._un_ciclo(adesso)
            except Exception as exc:                      # nessun errore deve fermare la vigilanza
                self.ultimo_errore = f"{type(exc).__name__}: {exc}"
                log.exception("errore nel ciclo")
                self.stato = "errore"

            self.cicli += 1
            # La potatura sta qui, sullo stesso filo del ciclo, e non in un
            # thread suo: cosi' non puo' cancellare una foto mentre il ciclo la
            # sta scrivendo. Non e' esclusa quando l'orologio e' simulato --
            # lo era, ed era un errore: la sorgente sintetica e' simulata, ed e'
            # quella su cui VESTA gira per giorni prima che arrivi la
            # telecamera. Il tempo finto riguarda solo 'adesso'; pota() guarda
            # l'orologio vero, e comunque il guardiano delle 24 ore le impedisce
            # di ripetersi durante un rigioco veloce.
            self._pota_se_e_ora()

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
        """
        Una volta al giorno, e una all'avvio. All'avvio conta piu' di quanto
        sembri: se VESTA e' stata ferma sei mesi -- l'inverno -- la potatura
        della primavera successiva e' quella che le ridà il disco.
        """
        adesso = time.monotonic()
        if self._ultima_potatura is not None and adesso - self._ultima_potatura < 86400:
            return
        self._ultima_potatura = adesso
        try:
            tolto = self.storico.pota(self.config.giorni_diagnostica)
        except Exception as exc:
            log.error("potatura non riuscita: %s", exc)     # non ferma la vigilanza
            return
        if tolto["righe"] or tolto["file"]:
            log.info("potatura: %d righe e %d foto di diagnostica oltre i %d giorni "
                     "(%.1f MB liberati); le allerte restano",
                     tolto["righe"], tolto["file"], self.config.giorni_diagnostica,
                     tolto["byte"] / 1_048_576)

    def _secondi_al_prossimo_minuto(self) -> float:
        """Sveglia allo scoccare del minuto, come nel diagramma."""
        passo = max(5, int(self.config.intervallo_sec))
        adesso = time.time()
        return max(1.0, passo - (adesso % passo))

    def _un_ciclo(self, adesso: datetime) -> None:
        # --- 1. cattura -----------------------------------------------------
        self.stato = "cattura"
        try:
            frame = self.sorgente.leggi(adesso)
            self.errori_consecutivi = 0
        except FrameNonDisponibile as exc:
            self._telecamera_muta(adesso, str(exc))
            return

        self.ultimo_jpeg_ora = adesso
        self._aggiorna_anteprima(frame, None)

        # --- 2. Modello A ---------------------------------------------------
        self.stato = "analisi"
        risultato = self.rilevatore.analizza(frame)
        if risultato is None:
            risultato = type("V", (), {"confidenza": 0.0, "rilevamenti": [], "errore": None})()
        self.millisecondi_inferenza = float(getattr(risultato, "millisecondi", 0.0) or 0.0)
        if getattr(risultato, "errore", None):
            self.ultimo_errore = risultato.errore
            log.error("inferenza fallita: %s", risultato.errore)

        # --- 3. persistenza + Modello B -------------------------------------
        esito = self.pipeline.passo(adesso, frame, risultato)
        self._aggiorna_anteprima(frame, esito.get("bbox"))

        # --- 4. cooldown ----------------------------------------------------
        in_cooldown = bool(self.cooldown_fino and adesso < self.cooldown_fino)
        if esito["allerta"] and in_cooldown:
            esito["stato"] = "in_cooldown"
            esito["allerta"] = False
            self.allerta_in_corso = True
        elif not esito["allerta"]:
            if self.cooldown_fino and adesso >= self.cooldown_fino:
                self.cooldown_fino = None
            self.allerta_in_corso = False

        # --- 5. storico: SEMPRE, anche gli scarti ---------------------------
        evidenza = None
        if esito["stato"] in {"allerta", "in_cooldown", "scartato_da_B"}:
            evidenza = self._salva_evidenza(frame, esito, adesso)
            esito["evidenza"] = evidenza

        # --- 6. allerta -----------------------------------------------------
        if esito["allerta"]:
            if self.config.pausa_admin:
                esito["stato"] = "sospeso_admin"
                esito["dettaglio"] = "notifiche in pausa dall'amministratore"
                self.stato = "allerta sospesa"
            else:
                self.stato = "allerta"
                esito["ri_allerta"] = self.allerta_in_corso
                # La notifica non deve MAI poter far perdere il record storico.
                # Prima un'eccezione qui dentro (rete, codifica della console,
                # permessi sul file) saltava il _registra() in fondo e l'allerta
                # spariva dallo storico come se non fosse mai avvenuta.
                try:
                    invio = self.notificatore.invia(esito, Path(evidenza) if evidenza else None)
                    esito["consegnato"] = invio.consegnato
                    esito["dettaglio"] = invio.dettaglio
                except Exception as exc:
                    log.exception("invio dell'allerta fallito")
                    esito["consegnato"] = False
                    esito["dettaglio"] = f"invio fallito: {type(exc).__name__}: {exc}"
                self.cooldown_fino = adesso + timedelta(minutes=self.config.cooldown_minuti)
                self.allerta_in_corso = True

        self._registra(esito)

    # -- watchdog ------------------------------------------------------------

    def _telecamera_muta(self, adesso: datetime, motivo: str) -> None:
        self.errori_consecutivi += 1
        self.ultimo_errore = motivo
        self.stato = "telecamera muta"
        evento = {
            "istante": adesso, "stato": "camera_offline", "allerta": False,
            "confidenza_a": 0.0, "punteggio_b": 0.0, "conteggio": 0,
            "dettaglio": motivo,
        }
        if self.errori_consecutivi == WATCHDOG_SOGLIA:
            log.error("watchdog: %d cicli senza fotogramma (%s)", self.errori_consecutivi, motivo)
            if not self.config.pausa_admin:
                try:
                    self.notificatore.invia({
                        "istante": adesso, "azimut": None, "conteggio": 0, "minuti_persistenza": 0,
                        "confidenza_a": 0.0, "punteggio_b": 0.0,
                        "avviso_tecnico": f"Telecamera non raggiungibile da {self.errori_consecutivi} cicli: {motivo}",
                    })
                except Exception:
                    log.exception("invio dell'avviso tecnico fallito")
            evento["stato"] = "watchdog_allerta"
        self._registra(evento)

    # -- supporto ------------------------------------------------------------

    def _registra(self, evento: Dict[str, Any]) -> None:
        try:
            evento["id"] = self.storico.registra(evento)
        except Exception as exc:
            log.error("storico non scrivibile: %s", exc)
        with self._lucchetto:
            self.ultimo_evento = evento
            self.eventi_recenti.insert(0, _serializza(evento))
            del self.eventi_recenti[MAX_EVENTI_MEMORIA:]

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

    def _aggiorna_anteprima(self, frame, bbox) -> None:
        try:
            piccolo = frame
            if frame.shape[1] > 1024:
                k = 1024 / frame.shape[1]
                piccolo = cv2.resize(frame, (1024, int(frame.shape[0] * k)))
                if bbox:
                    bbox = tuple(int(v * k) for v in bbox)
            disegnato = _disegna(piccolo, {"bbox": bbox}) if bbox else piccolo
            ok, buf = cv2.imencode(".jpg", disegnato, [cv2.IMWRITE_JPEG_QUALITY, 78])
            if ok:
                self.ultimo_jpeg = buf.tobytes()
        except Exception:
            pass

    # -- lettura per l'interfaccia -------------------------------------------

    def istantanea(self) -> Dict[str, Any]:
        with self._lucchetto:
            eventi = list(self.eventi_recenti[:40])
        sorgente = self.sorgente.stato() if self.sorgente else {}
        if sorgente.get("sorgente"):   # puo' contenere rtsp://utente:password@...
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
            "ms_inferenza": round(self.millisecondi_inferenza),
            "sorgente": sorgente,
            "errori_consecutivi": self.errori_consecutivi,
            "ultimo_errore": self.ultimo_errore,
            "pausa_admin": self.config.pausa_admin,
            "invio_reale": self.config.invio_reale,
            "telegram": self.notificatore.diagnostica(),
            "adesso": (self.orologio or datetime.now()).isoformat(),
            "tempo_simulato": bool(getattr(self.sorgente, "tempo_simulato", False)),
            "cooldown_fino": self.cooldown_fino.isoformat() if self.cooldown_fino else None,
            "prossimo_ciclo": self.prossimo_ciclo.isoformat() if self.prossimo_ciclo else None,
            "anteprima_ora": self.ultimo_jpeg_ora.isoformat() if self.ultimo_jpeg_ora else None,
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
        """
        Alcuni parametri si cambiano a caldo, altri no. Riavviare il motore
        per cambiare una soglia sarebbe assurdo; cambiare telecamera senza
        riavviarlo sarebbe sbagliato.
        """
        pesanti = {"sorgente", "pesi", "pesi_personali", "intervallo_sec",
                   "tiling", "tile_lato", "imgsz", "conf_rilevatore", "iou", "lato_analisi"}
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


# =============================================================================
# FUNZIONI DI SUPPORTO
# =============================================================================

def percorso_pesi_configurati(config: Config) -> Optional[Path]:
    """Pesi personali (fine-tuning tuo) se ci sono, altrimenti quelli scaricati."""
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
    # ripiego: qualunque peso ONNX gia' presente
    for p in sorted(cfgmod.CARTELLA_PESI.glob("**/*")):
        if p.is_file() and str(p).endswith((".onnx", ".tar.gz")):
            return p
    return None


def _disegna(frame, esito: Dict[str, Any]):
    """Riquadro ambra sul fotogramma: e' cio' che arriva su Telegram."""
    fuori = frame.copy()
    bbox = esito.get("bbox")
    if not bbox:
        return fuori
    x1, y1, x2, y2 = (int(v) for v in bbox)
    cv2.rectangle(fuori, (x1, y1), (x2, y2), (40, 160, 220), 2)
    etichetta = []
    if esito.get("confidenza_a"):
        etichetta.append(f"A {esito['confidenza_a']:.2f}")
    if esito.get("punteggio_b"):
        etichetta.append(f"B {esito['punteggio_b']:.2f}")
    if esito.get("azimut") is not None:
        etichetta.append(f"{esito['azimut']:.0f}°")
    if etichetta:
        testo = "  ".join(etichetta)
        (tw, th), _ = cv2.getTextSize(testo, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
        cv2.rectangle(fuori, (x1, max(0, y1 - th - 10)), (x1 + tw + 10, y1), (40, 160, 220), -1)
        cv2.putText(fuori, testo, (x1 + 5, max(12, y1 - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 20, 20), 1, cv2.LINE_AA)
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
    # Rotazione, non FileHandler semplice: vesta.log cresceva senza fine.
    # Va bene finche' tutto funziona; il giorno che qualcosa entra in un
    # ciclo di errori e' un file da gigabyte su un PC lasciato solo.
    su_file = RotatingFileHandler(FILE_LOG, maxBytes=2_000_000, backupCount=3,
                                  encoding="utf-8")
    su_file.setFormatter(formato)
    log.addHandler(su_file)
    # Sotto pythonw.exe -- cioe' quando VESTA parte da sola all'accesso, senza
    # finestra nera -- sys.stderr non esiste. Un StreamHandler su None solleva
    # un'eccezione a ogni riga di log, che logging poi ingoia: rumore inutile
    # in cambio di niente. Il file di log resta, ed e' quello che si va a
    # leggere davvero.
    if sys.stderr is not None:
        a_schermo = logging.StreamHandler()
        a_schermo.setFormatter(formato)
        log.addHandler(a_schermo)
