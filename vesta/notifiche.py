#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

API = "https://api.telegram.org/bot{token}/{metodo}"
TIMEOUT = 20
TENTATIVI = 3


@dataclass
class EsitoInvio:
    consegnato: bool
    dettaglio: str = ""
    simulato: bool = False


MAPPA = "https://www.google.com/maps?q={lat:.6f},{lon:.6f}"


def _righe_posizione(evento: Dict[str, Any]) -> list:
    posizione = evento.get("posizione")
    if not posizione:
        return []
    try:
        lat, lon = float(posizione[0]), float(posizione[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return []
    return [f"*Punto di vista:* [{lat:.5f}, {lon:.5f}]({MAPPA.format(lat=lat, lon=lon)})"]


class NotificatoreTelegram:
    def __init__(self, token: str = "", chat_id: str = "", invio_attivo: bool = False,
                 postazione: str = "VESTA") -> None:
        self.token = token
        self.chat_id = chat_id
        self.invio_attivo = invio_attivo
        self.postazione = postazione


    @property
    def configurato(self) -> bool:
        return bool(self.token and self.chat_id)

    def diagnostica(self) -> Dict[str, Any]:
        return {"configurato": self.configurato, "invio_attivo": self.invio_attivo,
                "chat_id": self.chat_id or None}


    def componi_messaggio(self, evento: Dict[str, Any]) -> str:
        istante = evento.get("istante")
        if isinstance(istante, datetime):
            istante = istante.strftime("%d/%m/%Y %H:%M")
        telecamera = evento.get("telecamera")
        dove = ([f"*Postazione:* {self.postazione}"]
                + ([f"*Telecamera:* {telecamera}"] if telecamera else []))

        if evento.get("rapporto_giornaliero"):
            regolare = evento.get("rapporto_regolare", True)
            return "\n".join([
                "\U0001F7E2 *VESTA: TUTTO REGOLARE*" if regolare
                else "\U0001F7E1 *VESTA: IN FUNZIONE, CON ANOMALIE*",
                f"*Postazione:* {self.postazione}",
                f"*Ora:* {istante}",
                "",
                str(evento["rapporto_giornaliero"]),
                "",
                "_Rapporto giornaliero. Se non arriva, VESTA non è in funzione._",
            ])

        if evento.get("ripartenza"):
            return "\n".join([
                "\U0001F504 *VESTA: RIPARTITA DOPO UN RIAVVIO*",
                f"*Postazione:* {self.postazione}",
                f"*Ora:* {istante}",
                "",
                str(evento["ripartenza"]),
                "",
                "_Windows si è riavviato, per esempio per un'interruzione di corrente "
                "o un aggiornamento. Nessun incendio rilevato._",
            ])

        if evento.get("avviso_tecnico"):
            return "\n".join([
                "\u26A0\uFE0F *VESTA: AVVISO TECNICO*",
                *dove,
                f"*Ora:* {istante}",
                "",
                str(evento["avviso_tecnico"]),
                "",
                "_Avviso tecnico, nessun incendio rilevato. "
                "Finché il guasto persiste la sorveglianza è interrotta._",
            ])

        if evento.get("prova"):
            return "\n".join([
                "\u2705 *VESTA: MESSAGGIO DI PROVA*",
                f"*Postazione:* {self.postazione}",
                f"*Ora:* {istante}",
                "",
                "_Verifica del canale Telegram, nessun incendio in corso._",
            ])
        azimut = evento.get("azimut")
        settore = (evento.get("azimut_min"), evento.get("azimut_max"))
        manuale = bool(evento.get("manuale"))
        righe = [
            "\U0001F525 *ALLERTA FUMO: SEGNALAZIONE MANUALE*" if manuale
            else "\U0001F525 *ALLERTA FUMO*",
            *dove,
            f"*Ora:* {istante}",
        ]
        if azimut is not None:
            riga = f"*Direzione:* {azimut:.0f}° ({_punto_cardinale(azimut)})"
            if all(v is not None for v in settore):
                riga += f", settore {settore[0]:.0f}°-{settore[1]:.0f}°"
            righe.append(riga)
            righe += _righe_posizione(evento)
        conteggio = evento.get("conteggio")
        # come ogni altro numero qui sotto: un evento a cui manca una chiave non
        # deve far saltare la composizione, perché saltata la composizione
        # l'allerta non parte e nessuno se ne accorge
        minuti = float(evento.get("minuti_persistenza") or 0.0)
        if conteggio:
            righe.append(f"*Persistenza:* {conteggio} rilevamenti in {minuti:.0f} min")
        def _con_soglia(valore, soglia):
            v = f"{float(valore or 0):.2f}"
            return f"{v} (min {float(soglia):.2f})" if soglia else v

        if manuale:
            # nessuno deve poterla scambiare per un rilevamento automatico
            righe.append("*Origine:* segnalazione dell'operatore")
            righe.append("")
            righe.append("_Segnalazione manuale: il riquadro giallo è stato "
                         "tracciato da un operatore sull'immagine._")
            return "\n".join(righe)

        righe.append(
            f"*Confidenza:* rilevatore "
            f"{_con_soglia(evento.get('confidenza_rilevatore'), evento.get('soglia_rilevamento'))} · "
            f"verifica temporale "
            f"{_con_soglia(evento.get('punteggio_verifica'), evento.get('soglia_verifica'))}"
        )
        if evento.get("verifica_concorde") is False:
            righe.append("_La verifica temporale non ha confermato: allerta emessa "
                         "per la sola persistenza del rilevamento._")
        if evento.get("allerta_ripetuta"):
            righe.append("_Allerta ripetuta: il fenomeno è ancora attivo dopo la pausa._")
        righe.append("")
        righe.append("_Sistema di supporto alle decisioni: verificare sempre prima di "
                     "inviare la squadra._")
        return "\n".join(righe)


    def invia(self, evento: Dict[str, Any], immagine: Optional[Path] = None) -> EsitoInvio:
        testo = self.componi_messaggio(evento)
        if not self.invio_attivo or not self.configurato:
            motivo = "invio disattivato (simulazione)" if not self.invio_attivo else "Telegram non configurato"
            print(f"[telegram] {motivo}. Messaggio non inviato:\n{testo}\n")
            return EsitoInvio(consegnato=False, dettaglio=motivo, simulato=True)

        try:
            import requests
        except ImportError:
            return EsitoInvio(False, "modulo requests mancante")

        for tentativo in range(1, TENTATIVI + 1):
            try:
                if immagine and Path(immagine).exists():
                    with open(immagine, "rb") as f:
                        risposta = requests.post(
                            API.format(token=self.token, metodo="sendPhoto"),
                            data={"chat_id": self.chat_id, "caption": testo, "parse_mode": "Markdown"},
                            files={"photo": f}, timeout=TIMEOUT,
                        )
                else:
                    risposta = requests.post(
                        API.format(token=self.token, metodo="sendMessage"),
                        data={"chat_id": self.chat_id, "text": testo, "parse_mode": "Markdown"},
                        timeout=TIMEOUT,
                    )
                if risposta.ok:
                    return EsitoInvio(True, "consegnato")
                dettaglio = f"HTTP {risposta.status_code}: {risposta.text[:180]}"
            except Exception as exc:
                dettaglio = f"{type(exc).__name__}: {exc}"
            if tentativo < TENTATIVI:
                time.sleep(2 * tentativo)
        return EsitoInvio(False, dettaglio)

    def invia_prova(self) -> EsitoInvio:
        return self.invia({
            "istante": datetime.now(), "azimut": None, "conteggio": 0,
            "minuti_persistenza": 0, "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0,
            "prova": True,
        })


class CodaInvio:
    def __init__(self, notificatore: "NotificatoreTelegram",
                 minuti_massimi_tentativi: float = 15.0, capacita: int = 50) -> None:
        self.notificatore = notificatore
        self.minuti_massimi_tentativi = float(minuti_massimi_tentativi)
        self._coda: "queue.Queue[Optional[Tuple[Dict[str, Any], Optional[Path]]]]" = \
            queue.Queue(maxsize=capacita)
        self._thread: Optional[threading.Thread] = None
        self._evento_stop = threading.Event()
        self._lock = threading.Lock()
        self.al_termine_consegna: Optional[Callable[[Dict[str, Any], EsitoInvio], None]] = None
        self.ultimo_esito: Optional[EsitoInvio] = None


    def avvia(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._evento_stop.clear()
        self._thread = threading.Thread(target=self._ciclo_invio, name="vesta-notifiche", daemon=True)
        self._thread.start()

    def ferma(self, attesa: float = 3.0) -> None:
        self._evento_stop.set()
        try:
            self._coda.put_nowait(None)
        except queue.Full:
            pass
        if self._thread:
            self._thread.join(timeout=attesa)


    def accoda(self, evento: Dict[str, Any], immagine: Optional[Path] = None) -> bool:
        self.avvia()
        try:
            self._coda.put_nowait((evento, immagine))
            return True
        except queue.Full:
            print("[telegram] coda piena: messaggio non inviato "
                  "(registrato comunque nello storico)")
            return False

    @property
    def in_attesa(self) -> int:
        return self._coda.qsize()


    def _ciclo_invio(self) -> None:
        while not self._evento_stop.is_set():
            try:
                voce = self._coda.get(timeout=1.0)
            except queue.Empty:
                continue
            if voce is None:
                break
            evento, immagine = voce
            try:
                esito = self._consegna(evento, immagine)
            except Exception as exc:
                esito = EsitoInvio(False, f"{type(exc).__name__}: {exc}")
            self.ultimo_esito = esito
            if self.al_termine_consegna:
                try:
                    self.al_termine_consegna(evento, esito)
                except Exception:
                    pass
            self._coda.task_done()

    def _consegna(self, evento: Dict[str, Any], immagine: Optional[Path]) -> EsitoInvio:
        scadenza = time.monotonic() + self.minuti_massimi_tentativi * 60.0
        while True:
            esito = self.notificatore.invia(evento, immagine)
            if esito.consegnato or esito.simulato:
                return esito
            if self._evento_stop.is_set() or time.monotonic() >= scadenza:
                return esito
            if self._evento_stop.wait(30.0):
                return esito


def _punto_cardinale(gradi: float) -> str:
    punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
    return punti[int((gradi % 360) / 22.5 + 0.5) % 16]
