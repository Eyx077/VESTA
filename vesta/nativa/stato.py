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

    # il modello finto si annuncia con un print, e congelata non c'e' nessuna
    # console che lo legga: senza questa riga la fascia direbbe CALMO mentre
    # nessuno sta guardando niente
    if s.get("finto"):
        return Operativo("guasto", "GUASTO",
                          "il modello di prova non rileva incendi veri: VESTA "
                          "non sta sorvegliando. Mancano i pesi della rete.")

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
        "allerta", "allerta_per_scadenza", "allerta sospesa", "watchdog_allerta")

    if e_allerta or in_cooldown:
        azimut: Optional[float] = e.get("azimut")
        dove = (f"verso {gradi(azimut)}° ({bussola(azimut)})"
                if azimut is not None else "nel settore sorvegliato")
        # un'allerta portata dalla sola persistenza vale meno di una che ha
        # convinto anche la verifica fisica: chi guarda deve saperlo
        if (e.get("stato") in ("allerta_per_scadenza", "in_cooldown", "sospeso_admin")
                and e.get("b_daccordo") is False and (e.get("conteggio") or 0)):
            return Operativo("allerta", "ALLERTA",
                              f"fumo persistente {dove}, ma la verifica fisica non "
                              f"l'ha confermato. Guarda la foto prima di decidere.")
        return Operativo("allerta", "ALLERTA",
                          f"fumo confermato {dove}. Guarda la foto, verifica, poi decidi.")

    # B riconosce il fumo da un calo di saturazione: su un'immagine in bianco e
    # nero non ne vede mai, e la fascia direbbe CALMO su una telecamera che non
    # puo' far partire nessuna allerta
    if e.get("senza_colore"):
        return Operativo("guasto", "SENZA COLORE",
                          "l'immagine e' in bianco e nero (infrarosso?): la verifica "
                          "fisica non vede il fumo e nessuna allerta automatica "
                          "puo' partire. La segnalazione a mano funziona.")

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


# quale telecamera vince la fascia: un'allerta batte un guasto, un guasto batte
# il silenzio. Chi guarda deve vedere la peggiore, non quella che ha selezionato
_GRAVITA = {"allerta": 0, "guasto": 1, "fermo": 2, "sospeso": 3, "osserva": 4, "calmo": 5}


def stato_postazione(s: Dict[str, Any]) -> Operativo:
    voci = [v for v in (s.get("telecamere") or []) if v.get("nome")]
    if len(voci) < 2:
        return stato_operativo(s)
    peggiore: Optional[Operativo] = None
    nome_peggiore = ""
    for voce in voci:
        op = stato_operativo(voce)
        if peggiore is None or _GRAVITA.get(op.classe, 9) < _GRAVITA.get(peggiore.classe, 9):
            peggiore, nome_peggiore = op, str(voce.get("nome"))
    if peggiore is None:
        return stato_operativo(s)
    quiete = sum(1 for v in voci if stato_operativo(v).classe == peggiore.classe)
    coda = f" (e altre {quiete - 1})" if quiete > 1 else ""
    return Operativo(peggiore.classe, peggiore.parola,
                     f"{nome_peggiore}{coda}: {peggiore.spiega}")


ETICHETTE_EVENTO = {
    "allerta":          ("ALLERTA", "allerta"),
    "allerta_per_scadenza": ("ALLERTA (senza verifica fisica)", "allerta"),
    "allerta_manuale":  ("ALLERTA A MANO", "allerta"),
    "in_cooldown":      ("allerta gia' inviata", "cooldown"),
    "scartato_da_B":    ("fermato dalla verifica", "scarto"),
    "oggetto_fermo":    ("oggetto fermo, non fumo", "scarto"),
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
