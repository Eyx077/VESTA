#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/nativa/stato.py
Lo stato operativo, in un posto solo.

Porting diretto di statoOperativo() da vesta/web/app.js: l'interfaccia
mostrava `motore.stato` cosi' com'e' -- "cattura", "analisi", "in attesa" --
che cambia ogni pochi secondi ed e' la fase interna del ciclo, non una
notizia. La fascia grande deve dire una cosa sola e stabile: CALMO, IN
OSSERVAZIONE, ALLERTA, NOTIFICHE SOSPESE, GUASTO, FERMO. Quella logica non
cambia passando dal browser alla finestra nativa, quindi vive qui, letta da
`motore.istantanea()` allo stesso modo in cui la leggeva `/api/stato`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, NamedTuple, Optional

ROSA = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
        "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


class Operativo(NamedTuple):
    classe: str          # "fermo" | "guasto" | "allerta" | "osserva" | "calmo"
    parola: str           # quello che si legge dall'altra parte della stanza
    spiega: str            # una riga sola, per chi si avvicina


def gradi(v: float) -> int:
    return round(v) % 360


def bussola(g: float) -> str:
    return ROSA[round(gradi(g) / 22.5) % 16]


def adesso_motore(s: Dict[str, Any]) -> datetime:
    """
    L'ora secondo il MOTORE, non secondo l'orologio del PC. In dimostrazione
    il motore rigioca il tempo simulato e tutte le sue scadenze -- cooldown
    compreso -- vivono li' dentro: confrontarle con l'orologio vero dava
    "prossimo avviso fra 71 minuti" su un cooldown di quindici.

    Pubblica (non `_adesso_motore`): serve anche fuori da questo modulo, al
    riquadro "Prossimo avviso" di pagine/sorveglianza.py.
    """
    adesso = s.get("adesso")
    if adesso:
        try:
            return datetime.fromisoformat(adesso)
        except ValueError:
            pass
    return datetime.now()


def stato_operativo(s: Dict[str, Any]) -> Operativo:
    """(classe, parola, spiegazione) a partire da motore.istantanea()."""
    e: Dict[str, Any] = s.get("ultimo_evento") or {}
    so: Dict[str, Any] = s.get("soglie") or {}

    if not s.get("attivo"):
        return Operativo("fermo", "FERMO",
                          "la vigilanza non e' in corso — premi Avvia vigilanza")

    if (s.get("stato") == "telecamera muta" or s.get("stato") == "errore"
            or (s.get("errori_consecutivi") or 0) >= 3):
        return Operativo("guasto", "GUASTO",
                          f"la telecamera non risponde: {s.get('ultimo_errore') or 'causa sconosciuta'}")

    # Il motore piantato non deve poter dire CALMO.
    #
    # `attivo` e' `is_alive()` del filo, e un filo bloccato dentro una lettura
    # RTSP che non ritorna resta vivo per sempre: nessun errore, nessun
    # contatore che sale, l'ultimo evento fermo su "niente da segnalare".
    # Senza questo controllo la fascia scrive CALMO per ore mentre non viene
    # analizzato piu' niente -- ed e' la bugia peggiore che questo programma
    # possa raccontare. Il numero lo pubblica gia' il motore
    # (`secondi_dall_ultimo_ciclo`), non lo leggeva nessuno.
    #
    # Sta PRIMA del ramo allerta di proposito: quando il motore si ferma anche
    # `adesso` smette di avanzare, quindi un cooldown in corso non scade mai e
    # la fascia resterebbe su ALLERTA all'infinito con nessuno che guarda.
    #
    # Tre giri piu' un minuto di margine per l'inferenza: sotto quella soglia
    # e' un giro lento, sopra e' fermo.
    fermo_da = s.get("fermo_da") or 0
    if fermo_da > 3 * (s.get("intervallo_sec") or 60) + 60:
        return Operativo("guasto", "GUASTO",
                          f"la vigilanza e' piantata: nessun fotogramma analizzato "
                          f"da {int(fermo_da // 60)} minuti. Quello che vedi qui sotto "
                          f"e' vecchio di altrettanto.")

    in_cooldown = False
    cooldown_fino = s.get("cooldown_fino")
    if cooldown_fino:
        try:
            in_cooldown = datetime.fromisoformat(cooldown_fino) > adesso_motore(s)
        except ValueError:
            pass

    e_allerta = bool(e.get("allerta")) or e.get("stato") in (
        "allerta", "allerta sospesa", "watchdog_allerta")

    if e_allerta or in_cooldown:
        azimut: Optional[float] = e.get("azimut")
        dove = (f"verso {gradi(azimut)}° ({bussola(azimut)})"
                if azimut is not None else "nel settore sorvegliato")
        return Operativo("allerta", "ALLERTA",
                          f"fumo confermato {dove}. Guarda la foto, verifica, poi decidi.")

    if s.get("pausa_admin"):
        return Operativo("osserva", "NOTIFICHE SOSPESE",
                          "le rilevazioni continuano ma nessuno viene avvisato")

    conteggio = e.get("conteggio") or 0
    if conteggio >= 1:
        k = so.get("k", "?")
        return Operativo("osserva", "IN OSSERVAZIONE",
                          f"qualcosa si ripete nello stesso punto: {conteggio} rilevazioni "
                          f"su {k} necessarie per far partire l'allerta")

    return Operativo("calmo", "CALMO", "nessun fumo persistente nel settore sorvegliato")


ETICHETTE_EVENTO = {
    "allerta":          ("ALLERTA", "allerta"),
    "in_cooldown":      ("allerta gia' inviata", "cooldown"),
    "scartato_da_B":    ("fermato dalla verifica", "scarto"),
    "in_osservazione":  ("in osservazione", "osserva"),
    "mascherato":       ("zona ignorata", "scarto"),
    "sospeso_admin":    ("sospeso", "sospeso"),
    "camera_offline":   ("camera muta", "guasto"),
    "watchdog_allerta": ("AVVISO TECNICO", "guasto"),
    "battito":          ("battito quotidiano", "sospeso"),
}


def etichetta_evento(e: Dict[str, Any]) -> "tuple[str, str]":
    """(testo, classe) per una riga dello storico -- porting di etichettaEvento()."""
    if e.get("stato") == "in_osservazione":
        return ("in osservazione", "osserva") if e.get("conteggio") else ("nessuna rilevazione", "scarto")
    return ETICHETTE_EVENTO.get(e.get("stato") or "", (e.get("stato") or "?", "osserva"))
