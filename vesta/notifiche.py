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

        # Quattro messaggi diversi, quattro intestazioni diverse. Prima erano
        # tutti "ALLERTA FUMO": il collaudo del pulsante e il guasto della
        # telecamera arrivavano ai volontari identici a un incendio vero.
        if evento.get("battito"):
            # Due intestazioni per lo stesso messaggio quotidiano: dire
            # "TUTTO REGOLARE" sopra la riga "telecamera muta da 47 cicli"
            # insegna a non leggere il resto.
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
        def _con_soglia(valore, soglia):
            v = f"{float(valore or 0):.2f}"
            return f"{v} (min {float(soglia):.2f})" if soglia else v

        righe.append(
            f"*Confidenza:* rete "
            f"{_con_soglia(evento.get('confidenza_a'), evento.get('soglia_a'))} · "
            f"verifica temporale "
            f"{_con_soglia(evento.get('punteggio_b'), evento.get('soglia_b'))}"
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


class CodaInvio:
    """
    Il postino: un filo suo che consegna, cosi' il motore non aspetta.

    PERCHE' NON SI PUO' SPEDIRE DAL FILO DEL MOTORE
    -----------------------------------------------
    `invia()` fa tre tentativi con 20 secondi di timeout ciascuno e due pause
    di 2 e 4 secondi in mezzo: nel caso peggiore -- rete che accetta il
    pacchetto e non risponde mai, che e' il modo tipico in cui cade una
    connessione mobile -- sono 66 secondi. Il ciclo di VESTA dura 60. Cioe'
    proprio l'allerta piu' importante, quella che parte mentre la linea sta
    andando giu', faceva saltare il fotogramma successivo dell'incendio in
    corso.

    Adesso il motore deposita e va avanti. La consegna, e i suoi minuti di
    tentativi, avvengono qui.

    PERCHE' LA CODA E' IN MEMORIA E NON SU DISCO
    --------------------------------------------
    Una coda su SQLite sopravvivrebbe a un blackout. Ma un'allerta antincendio
    non ha senso di essere recapitata otto ore dopo, al riavvio del mattino:
    diventa rumore e insegna a ignorare le notifiche. Quello che deve
    sopravvivere e' il *verbale*, e quello sta gia' nello storico, scritto
    prima ancora di provare a spedire. Qui si difende dal guasto realistico --
    la linea giu' per qualche minuto -- riprovando fino a `minuti_max`.
    """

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

    # -- ciclo di vita -------------------------------------------------------

    def avvia(self) -> None:
        if self._filo and self._filo.is_alive():
            return
        self._ferma.clear()
        self._filo = threading.Thread(target=self._giro, name="vesta-postino", daemon=True)
        self._filo.start()

    def ferma(self, attesa: float = 3.0) -> None:
        self._ferma.set()
        try:
            self._coda.put_nowait(None)      # sveglia il filo se sta aspettando
        except queue.Full:
            pass
        if self._filo:
            self._filo.join(timeout=attesa)

    # -- deposito ------------------------------------------------------------

    def accoda(self, evento: Dict[str, Any], immagine: Optional[Path] = None) -> bool:
        """Deposita e torna subito. False solo se la coda e' piena."""
        self.avvia()
        try:
            self._coda.put_nowait((evento, immagine))
            return True
        except queue.Full:
            # Cinquanta messaggi non consegnati vuol dire che Telegram e' giu'
            # da un'ora: accumularne altri non aiuta nessuno e mangia memoria.
            print("[telegram] coda piena: messaggio scartato dalla consegna "
                  "(resta comunque nello storico)")
            return False

    @property
    def in_attesa(self) -> int:
        return self._coda.qsize()

    # -- consegna ------------------------------------------------------------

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
            except Exception as exc:                 # niente ferma il postino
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
            # Trenta secondi fra un giro e l'altro: la linea di casa torna in
            # quell'ordine di tempo, e nel frattempo il motore non e' fermo.
            if self._ferma.wait(30.0):
                return esito


def _rosa_dei_venti(gradi: float) -> str:
    punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
    return punti[int((gradi % 360) / 22.5 + 0.5) % 16]
