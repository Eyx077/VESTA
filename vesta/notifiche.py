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
    def __init__(self, token: str = "", chat_id: str = "", invio_reale: bool = False,
                 postazione: str = "VESTA") -> None:
        self.token = token
        self.chat_id = chat_id
        self.invio_reale = invio_reale
        self.postazione = postazione


    @property
    def configurato(self) -> bool:
        return bool(self.token and self.chat_id)

    def diagnostica(self) -> Dict[str, Any]:
        return {"configurato": self.configurato, "invio_reale": self.invio_reale,
                "chat_id": self.chat_id or None}


    def componi(self, evento: Dict[str, Any]) -> str:
        istante = evento.get("istante")
        if isinstance(istante, datetime):
            istante = istante.strftime("%d/%m/%Y %H:%M")
        telecamera = evento.get("telecamera")
        dove = ([f"*Postazione:* {self.postazione}"]
                + ([f"*Telecamera:* {telecamera}"] if telecamera else []))

        if evento.get("battito"):
            sano = evento.get("battito_ok", True)
            return "\n".join([
                "\U0001F7E2 *VESTA -- TUTTO REGOLARE*" if sano
                else "\U0001F7E1 *VESTA -- VIVA, MA CON UN PROBLEMA*",
                f"*Postazione:* {self.postazione}",
                f"*Ora:* {istante}",
                "",
                str(evento["battito"]),
                "",
                "_Messaggio quotidiano. Se un giorno non arriva, VESTA e' ferma._",
            ])

        if evento.get("avviso_tecnico"):
            return "\n".join([
                "\u26A0\uFE0F *VESTA -- AVVISO TECNICO*",
                *dove,
                f"*Ora:* {istante}",
                "",
                str(evento["avviso_tecnico"]),
                "",
                "_Non e' un'allerta incendio: e' un guasto. "
                "Finche' dura, la sorveglianza e' ferma._",
            ])

        if evento.get("prova"):
            return "\n".join([
                "\u2705 *VESTA -- MESSAGGIO DI PROVA*",
                f"*Postazione:* {self.postazione}",
                f"*Ora:* {istante}",
                "",
                "_Collaudo del canale Telegram. Non c'e' nessun incendio._",
            ])
        azimut = evento.get("azimut")
        settore = (evento.get("azimut_min"), evento.get("azimut_max"))
        manuale = bool(evento.get("manuale"))
        righe = [
            "\U0001F525 *ALLERTA FUMO -- SEGNALATA A MANO*" if manuale
            else "\U0001F525 *ALLERTA FUMO*",
            *dove,
            f"*Ora:* {istante}",
        ]
        if azimut is not None:
            riga = f"*Direzione:* {azimut:.0f}° ({_rosa_dei_venti(azimut)})"
            if all(v is not None for v in settore):
                riga += f" — settore {settore[0]:.0f}°-{settore[1]:.0f}°"
            righe.append(riga)
            righe += _righe_posizione(evento)
        conteggio = evento.get("conteggio")
        # come ogni altro numero qui sotto: un evento a cui manca una chiave non
        # deve far saltare la composizione, perche' saltata la composizione
        # l'allerta non parte e nessuno se ne accorge
        minuti = float(evento.get("minuti_persistenza") or 0.0)
        if conteggio:
            righe.append(f"*Persistenza:* {conteggio} rilevazioni in {minuti:.0f} min")
        def _con_soglia(valore, soglia):
            v = f"{float(valore or 0):.2f}"
            return f"{v} (min {float(soglia):.2f})" if soglia else v

        if manuale:
            # nessuno deve poterla scambiare per una rilevazione della rete
            righe.append("*Origine:* operatore, non il rilevatore automatico")
            righe.append("")
            righe.append("_Segnalazione manuale: la zona nel riquadro giallo "
                         "l'ha marcata una persona guardando l'immagine._")
            return "\n".join(righe)

        righe.append(
            f"*Confidenza:* rete "
            f"{_con_soglia(evento.get('confidenza_a'), evento.get('soglia_a'))} · "
            f"verifica temporale "
            f"{_con_soglia(evento.get('punteggio_b'), evento.get('soglia_b'))}"
        )
        if evento.get("b_daccordo") is False:
            righe.append("_La verifica fisica non ha confermato: l'allerta parte "
                         "per la sola persistenza della rilevazione._")
        if evento.get("ri_allerta"):
            righe.append("_Ri-allerta: il fenomeno e' ancora attivo dopo il cooldown._")
        righe.append("")
        righe.append("_Sistema di supporto: verificare sempre prima di muovere la squadra._")
        return "\n".join(righe)


    def invia(self, evento: Dict[str, Any], immagine: Optional[Path] = None) -> EsitoInvio:
        testo = self.componi(evento)
        if not self.invio_reale or not self.configurato:
            motivo = "invio disattivato (prova a vuoto)" if not self.invio_reale else "Telegram non configurato"
            print(f"[telegram] {motivo}. Messaggio che sarebbe partito:\n{testo}\n")
            return EsitoInvio(consegnato=False, dettaglio=motivo, simulato=True)

        try:
            import requests
        except ImportError:
            return EsitoInvio(False, "manca il modulo requests")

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

    def prova(self) -> EsitoInvio:
        return self.invia({
            "istante": datetime.now(), "azimut": None, "conteggio": 0,
            "minuti_persistenza": 0, "confidenza_a": 0.0, "punteggio_b": 0.0,
            "prova": True,
        })


class CodaInvio:
    def __init__(self, notificatore: "NotificatoreTelegram",
                 minuti_max: float = 15.0, capienza: int = 50) -> None:
        self.notificatore = notificatore
        self.minuti_max = float(minuti_max)
        self._coda: "queue.Queue[Optional[Tuple[Dict[str, Any], Optional[Path]]]]" = \
            queue.Queue(maxsize=capienza)
        self._filo: Optional[threading.Thread] = None
        self._ferma = threading.Event()
        self._lucchetto = threading.Lock()
        self.alla_consegna: Optional[Callable[[Dict[str, Any], EsitoInvio], None]] = None
        self.ultimo_esito: Optional[EsitoInvio] = None


    def avvia(self) -> None:
        if self._filo and self._filo.is_alive():
            return
        self._ferma.clear()
        self._filo = threading.Thread(target=self._giro, name="vesta-postino", daemon=True)
        self._filo.start()

    def ferma(self, attesa: float = 3.0) -> None:
        self._ferma.set()
        try:
            self._coda.put_nowait(None)
        except queue.Full:
            pass
        if self._filo:
            self._filo.join(timeout=attesa)


    def accoda(self, evento: Dict[str, Any], immagine: Optional[Path] = None) -> bool:
        self.avvia()
        try:
            self._coda.put_nowait((evento, immagine))
            return True
        except queue.Full:
            print("[telegram] coda piena: messaggio scartato dalla consegna "
                  "(resta comunque nello storico)")
            return False

    @property
    def in_attesa(self) -> int:
        return self._coda.qsize()


    def _giro(self) -> None:
        while not self._ferma.is_set():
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
            if self.alla_consegna:
                try:
                    self.alla_consegna(evento, esito)
                except Exception:
                    pass
            self._coda.task_done()

    def _consegna(self, evento: Dict[str, Any], immagine: Optional[Path]) -> EsitoInvio:
        scadenza = time.monotonic() + self.minuti_max * 60.0
        while True:
            esito = self.notificatore.invia(evento, immagine)
            if esito.consegnato or esito.simulato:
                return esito
            if self._ferma.is_set() or time.monotonic() >= scadenza:
                return esito
            if self._ferma.wait(30.0):
                return esito


def _rosa_dei_venti(gradi: float) -> str:
    punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
    return punti[int((gradi % 360) / 22.5 + 0.5) % 16]
