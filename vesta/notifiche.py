#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/notifiche.py
Allerta su Telegram, con la foto e i dati che servono alla squadra.

COSA DEVE CONTENERE UN'ALLERTA UTILE
------------------------------------
Non "rilevato fumo". Una squadra che riceve la notifica alle 3 di notte deve
capire in dieci secondi DOVE guardare e QUANTO fidarsi:

    - azimut in gradi bussola dalla postazione (da calibrare una volta)
    - da quanti minuti il fenomeno persiste
    - quante conferme su quanti cicli
    - il punteggio della verifica temporale, non solo quello della rete
    - la foto con il riquadro disegnato sopra

L'invio e' sempre "a prova di fallimento": se Telegram non risponde,
l'evento resta comunque nello storico e l'interfaccia lo segna come
non consegnato. Un'allerta persa non deve mai diventare un evento perso.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

API = "https://api.telegram.org/bot{token}/{metodo}"
TIMEOUT = 20
TENTATIVI = 3


@dataclass
class EsitoInvio:
    consegnato: bool
    dettaglio: str = ""
    simulato: bool = False


class NotificatoreTelegram:
    def __init__(self, token: str = "", chat_id: str = "", invio_reale: bool = False,
                 postazione: str = "VESTA") -> None:
        self.token = token
        self.chat_id = chat_id
        self.invio_reale = invio_reale
        self.postazione = postazione

    # -- stato ---------------------------------------------------------------

    @property
    def configurato(self) -> bool:
        return bool(self.token and self.chat_id)

    def diagnostica(self) -> Dict[str, Any]:
        return {"configurato": self.configurato, "invio_reale": self.invio_reale,
                "chat_id": self.chat_id or None}

    # -- messaggio -----------------------------------------------------------

    def componi(self, evento: Dict[str, Any]) -> str:
        istante = evento.get("istante")
        if isinstance(istante, datetime):
            istante = istante.strftime("%d/%m/%Y %H:%M")

        # Tre messaggi diversi, tre intestazioni diverse. Prima erano tutti
        # "ALLERTA FUMO": il collaudo del pulsante e il guasto della telecamera
        # arrivavano ai volontari identici a un incendio vero.
        if evento.get("avviso_tecnico"):
            return "\n".join([
                "\u26A0\uFE0F *VESTA -- AVVISO TECNICO*",
                f"*Postazione:* {self.postazione}",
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
        righe = [
            "\U0001F525 *ALLERTA FUMO*",
            f"*Postazione:* {self.postazione}",
            f"*Ora:* {istante}",
        ]
        if azimut is not None:
            righe.append(f"*Direzione:* {azimut:.0f}° ({_rosa_dei_venti(azimut)})")
        conteggio = evento.get("conteggio")
        minuti = evento.get("minuti_persistenza")
        if conteggio:
            righe.append(f"*Persistenza:* {conteggio} rilevazioni in {minuti:.0f} min")
        righe.append(
            f"*Confidenza:* rete {evento.get('confidenza_a', 0):.2f} · "
            f"verifica temporale {evento.get('punteggio_b', 0):.2f}"
        )
        if evento.get("ri_allerta"):
            righe.append("_Ri-allerta: il fenomeno e' ancora attivo dopo il cooldown._")
        righe.append("")
        righe.append("_Sistema di supporto: verificare sempre prima di muovere la squadra._")
        return "\n".join(righe)

    # -- invio ---------------------------------------------------------------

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
        """Messaggio di collaudo, per verificare token e chat prima del turno."""
        return self.invia({
            "istante": datetime.now(), "azimut": None, "conteggio": 0,
            "minuti_persistenza": 0, "confidenza_a": 0.0, "punteggio_b": 0.0,
            "prova": True,
        })


def _rosa_dei_venti(gradi: float) -> str:
    punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
    return punti[int((gradi % 360) / 22.5 + 0.5) % 16]
