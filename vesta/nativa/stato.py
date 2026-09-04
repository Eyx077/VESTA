#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, NamedTuple, Optional

ROSA = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
        "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


class Operativo(NamedTuple):
    classe: str
    parola: str
    spiega: str


def gradi(v: float) -> int:
    return round(v) % 360


def bussola(g: float) -> str:
    return ROSA[round(gradi(g) / 22.5) % 16]


def adesso_motore(s: Dict[str, Any]) -> datetime:
    adesso = s.get("adesso")
    if adesso:
        try:
            return datetime.fromisoformat(adesso)
        except ValueError:
            pass
    return datetime.now()


def stato_operativo(s: Dict[str, Any]) -> Operativo:
    e: Dict[str, Any] = s.get("ultimo_evento") or {}
    so: Dict[str, Any] = s.get("soglie") or {}

    if not s.get("attivo"):
        return Operativo("fermo", "FERMO",
                          "la vigilanza non e' in corso — premi Avvia vigilanza")

    if (s.get("stato") == "telecamera muta" or s.get("stato") == "errore"
            or (s.get("errori_consecutivi") or 0) >= 3):
        return Operativo("guasto", "GUASTO",
                          f"la telecamera non risponde: {s.get('ultimo_errore') or 'causa sconosciuta'}")

    fermo_da = s.get("fermo_da") or 0
    # il motore piantato non deve poter dire CALMO
    if fermo_da > 3 * (s.get("intervallo_sec") or 60) + 60:
        return Operativo("guasto", "GUASTO",
                          f"la vigilanza e' piantata: nessun fotogramma analizzato "
                          f"da {int(fermo_da // 60)} minuti. Quello che vedi qui sotto "
                          f"e' vecchio di altrettanto.")

    # il ciclo puo' girare mentre l'anteprima e' ferma: allora la foto qui sotto e' vecchia
    anteprima_ora = s.get("anteprima_ora")
    if anteprima_ora:
        try:
            vecchia_di = (adesso_motore(s) - datetime.fromisoformat(anteprima_ora)).total_seconds()
        except ValueError:
            vecchia_di = 0.0
        if vecchia_di > 3 * (s.get("intervallo_sec") or 60) + 60:
            return Operativo("guasto", "GUASTO",
                              f"la vigilanza gira ma l'immagine non si aggiorna "
                              f"da {int(vecchia_di // 60)} minuti: quella qui sotto e' vecchia.")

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
    if e.get("stato") == "in_osservazione":
        return ("in osservazione", "osserva") if e.get("conteggio") else ("nessuna rilevazione", "scarto")
    return ETICHETTE_EVENTO.get(e.get("stato") or "", (e.get("stato") or "?", "osserva"))
