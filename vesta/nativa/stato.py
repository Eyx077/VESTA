# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, NamedTuple, Optional

from ..notifiche import REINVIO_ENTRO

PUNTI_CARDINALI = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                   "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


class StatoOperativo(NamedTuple):
    classe: str
    titolo: str
    descrizione: str


def gradi(v: float) -> int:
    return round(v) % 360


def punto_cardinale(g: float) -> str:
    return PUNTI_CARDINALI[round(gradi(g) / 22.5) % 16]


def istante_motore(s: Dict[str, Any]) -> datetime:
    adesso = s.get("adesso")
    if adesso:
        try:
            return datetime.fromisoformat(adesso)
        except ValueError:
            pass
    return datetime.now()


def stato_operativo(s: Dict[str, Any]) -> StatoOperativo:
    e: Dict[str, Any] = s.get("ultimo_evento") or {}
    so: Dict[str, Any] = s.get("soglie") or {}

    if not s.get("attivo"):
        if s.get("da_configurare"):
            return StatoOperativo("fermo", "FERMO",
                                  "telecamera da configurare: Impostazioni, "
                                  "Configurazione guidata")
        return StatoOperativo("fermo", "FERMO",
                              "sorveglianza non attiva: premere Avvia sorveglianza")

    if (s.get("stato") == "telecamera non raggiungibile" or s.get("stato") == "errore"
            or (s.get("errori_consecutivi") or 0) >= 3):
        return StatoOperativo("guasto", "GUASTO",
                              f"la telecamera non risponde: {s.get('ultimo_errore') or 'causa sconosciuta'}")

    # il rilevatore simulato si annuncia con un print, e nell'eseguibile non c'è
    # nessuna console che lo legga: senza questa riga la barra di stato
    # mostrerebbe NORMALE mentre nessuno sta sorvegliando
    if s.get("simulato"):
        return StatoOperativo("guasto", "GUASTO",
                              "rilevatore simulato attivo: VESTA non sta sorvegliando. "
                              "Mancano i pesi del modello.")

    # prima del primo fotogramma secondi_senza_ciclo non esiste: un motore bloccato
    # nel primo ciclo mostrava NORMALE per sempre. Con FireWeb una lettura dura
    # fino a 210 s, e tre letture fallite erano dieci minuti di NORMALE senza aver
    # guardato niente. L'ora è quella reale, come avviato_il, e non quella del
    # motore, che per le sorgenti simulate è virtuale
    avviato_il = s.get("avviato_il")
    if avviato_il and not s.get("anteprima_ora"):
        try:
            dall_avvio = (datetime.now() - datetime.fromisoformat(avviato_il)).total_seconds()
        except ValueError:
            dall_avvio = 0.0
        errore = s.get("ultimo_errore")
        if dall_avvio > 3 * (s.get("intervallo_secondi") or 60) + 60:
            return StatoOperativo("guasto", "GUASTO",
                                  f"nessun fotogramma in {int(dall_avvio // 60)} minuti "
                                  f"dall'avvio" + (f": {errore}" if errore else "."))
        return StatoOperativo("osservazione", "IN AVVIO",
                              "nessun fotogramma ancora analizzato"
                              + (f": {errore}" if errore else "."))

    secondi_senza_ciclo = s.get("secondi_senza_ciclo") or 0
    # un motore bloccato non deve poter mostrare NORMALE
    if secondi_senza_ciclo > 3 * (s.get("intervallo_secondi") or 60) + 60:
        return StatoOperativo("guasto", "GUASTO",
                              f"sorveglianza bloccata: nessun fotogramma analizzato "
                              f"da {int(secondi_senza_ciclo // 60)} minuti. L'immagine "
                              f"qui sotto risale ad allora.")

    # il ciclo può girare mentre l'anteprima è ferma: allora la foto qui sotto è vecchia
    anteprima_ora = s.get("anteprima_ora")
    if anteprima_ora:
        try:
            vecchia_di = (istante_motore(s) - datetime.fromisoformat(anteprima_ora)).total_seconds()
        except ValueError:
            vecchia_di = 0.0
        if vecchia_di > 3 * (s.get("intervallo_secondi") or 60) + 60:
            return StatoOperativo("guasto", "GUASTO",
                                  f"sorveglianza attiva ma immagine non aggiornata "
                                  f"da {int(vecchia_di // 60)} minuti: quella qui sotto "
                                  f"non è attuale.")

    in_pausa = False
    pausa_allerte_fino = s.get("pausa_allerte_fino")
    if pausa_allerte_fino:
        try:
            in_pausa = datetime.fromisoformat(pausa_allerte_fino) > istante_motore(s)
        except ValueError:
            pass

    e_allerta = bool(e.get("allerta")) or e.get("stato") in (
        "allerta", "allerta_per_scadenza", "allerta_senza_verifica",
        "allerta (notifiche sospese)", "avviso_watchdog")

    if e_allerta or in_pausa:
        azimut: Optional[float] = e.get("azimut")
        dove = (f"verso {gradi(azimut)}° ({punto_cardinale(azimut)})"
                if azimut is not None else "nel settore sorvegliato")
        # un'allerta sostenuta dalla sola persistenza vale meno di una confermata
        # anche dalla verifica temporale: chi guarda deve saperlo
        if (e.get("stato") in ("allerta_per_scadenza", "allerta_senza_verifica",
                               "in_pausa", "notifica_sospesa")
                and e.get("verifica_concorde") is False and (e.get("conteggio") or 0)):
            return StatoOperativo("allerta", "ALLERTA",
                                  f"fumo persistente {dove}, non confermato dalla verifica "
                                  f"temporale. Controllare l'immagine prima di decidere.")
        return StatoOperativo("allerta", "ALLERTA",
                              f"fumo confermato {dove}. Controllare l'immagine prima di decidere.")

    if e.get("allerte_sospese_al_buio"):
        if e.get("stato") == "allerta_sospesa_buio":
            return StatoOperativo("osservazione", "BUIO",
                                  "rilevamento confermato dalla persistenza, ma con il buio "
                                  "le allerte di questa telecamera sono sospese: è registrato "
                                  "nello storico e nessuna notifica è partita.")
        return StatoOperativo("osservazione", "BUIO",
                              "allerte automatiche sospese fino a quando torna la luce: "
                              "l'analisi prosegue e i rilevamenti restano nello storico.")

    # la verifica temporale riconosce il fumo da un calo di saturazione: su
    # un'immagine in bianco e nero non ne rileva mai, e la barra di stato
    # mostrerebbe NORMALE su una telecamera che non può generare nessuna allerta
    if e.get("monocromatica"):
        # senza il veto della verifica l'allerta parte sulla sola persistenza anche
        # in bianco e nero: dire che nessuna allerta può partire sarebbe falso
        if (s.get("soglie") or {}).get("modo_verifica", "richiesta") != "richiesta":
            return StatoOperativo("osservazione", "BIANCO E NERO",
                                  "immagine in bianco e nero (infrarosso?): la verifica "
                                  "temporale non è richiesta, quindi le allerte partono "
                                  "sulla sola persistenza, con più falsi allarmi.")
        return StatoOperativo("guasto", "BIANCO E NERO",
                              "immagine in bianco e nero (infrarosso?): la verifica "
                              "temporale non rileva il fumo e nessuna allerta automatica "
                              "può partire. La segnalazione manuale resta disponibile.")

    if s.get("notifiche_sospese"):
        return StatoOperativo("osservazione", "NOTIFICHE SOSPESE",
                              "i rilevamenti proseguono ma le notifiche non vengono inviate")

    conteggio = e.get("conteggio") or 0
    if conteggio >= 1:
        k = so.get("k", "?")
        return StatoOperativo("osservazione", "IN OSSERVAZIONE",
                              f"rilevamento ripetuto nella stessa zona: {conteggio} su "
                              f"{k} necessari per l'allerta")

    return StatoOperativo("normale", "NORMALE", "nessun fumo persistente nel settore sorvegliato")


# quale telecamera mostra la barra di stato: un'allerta ha priorità su un
# guasto, un guasto su uno stato normale. Chi guarda deve vedere la peggiore,
# anche se ne ha selezionata un'altra
_PRIORITA_STATO = {"allerta": 0, "guasto": 1, "fermo": 2, "sospeso": 3, "osservazione": 4, "normale": 5}


def stato_postazione(s: Dict[str, Any]) -> StatoOperativo:
    voci = [v for v in (s.get("telecamere") or []) if v.get("nome")]
    if len(voci) < 2:
        return stato_operativo(s)
    peggiore: Optional[StatoOperativo] = None
    nome_peggiore = ""
    for voce in voci:
        op = stato_operativo(voce)
        if peggiore is None or _PRIORITA_STATO.get(op.classe, 9) < _PRIORITA_STATO.get(peggiore.classe, 9):
            peggiore, nome_peggiore = op, str(voce.get("nome"))
    if peggiore is None:
        return stato_operativo(s)
    stesse = sum(1 for v in voci if stato_operativo(v).classe == peggiore.classe)
    altre = f" (e altre {stesse - 1})" if stesse > 1 else ""
    return StatoOperativo(peggiore.classe, peggiore.titolo,
                          f"{nome_peggiore}{altre}: {peggiore.descrizione}")


ETICHETTE_EVENTO = {
    "allerta":              ("ALLERTA", "allerta"),
    "allerta_per_scadenza": ("ALLERTA (senza verifica temporale)", "allerta"),
    "allerta_senza_verifica": ("ALLERTA (verifica disattivata)", "allerta"),
    "allerta_manuale":      ("ALLERTA MANUALE", "allerta"),
    "in_pausa":             ("allerta già inviata", "pausa"),
    "scartato_verifica":    ("scartato dalla verifica", "scartato"),
    "oggetto_fermo":        ("oggetto fermo", "scartato"),
    "in_osservazione":      ("in osservazione", "osservazione"),
    "zona_esclusa":         ("zona esclusa", "scartato"),
    "notifica_sospesa":     ("notifica sospesa", "sospeso"),
    "allerta_sospesa_buio": ("allerta sospesa con il buio", "sospeso"),
    "telecamera_offline":   ("telecamera non raggiungibile", "guasto"),
    "avviso_watchdog":      ("AVVISO TECNICO", "guasto"),
    "rapporto_giornaliero": ("rapporto giornaliero", "sospeso"),
    "ripartenza_dopo_riavvio": ("ripartita dopo un riavvio", "sospeso"),
}


def inizio_criterio_luminosita(e: Dict[str, Any]) -> bool:
    # l'evento in memoria ha il dizionario, quello letto dallo storico il JSON
    metriche = e.get("metriche_verifica")
    if metriche is None and e.get("metriche"):
        try:
            metriche = json.loads(e["metriche"])
        except (TypeError, ValueError):
            metriche = None
    return isinstance(metriche, dict) and bool(metriche.get("inizio_allerta_criterio_luminosita"))


def etichetta_evento(e: Dict[str, Any]) -> "tuple[str, str]":
    if e.get("stato") == "in_osservazione":
        return (("in osservazione", "osservazione") if e.get("conteggio")
                else ("nessun rilevamento", "scartato"))
    testo, classe = ETICHETTE_EVENTO.get(e.get("stato") or "", (e.get("stato") or "?", "osservazione"))
    if inizio_criterio_luminosita(e):
        testo += " (criterio in prova: allerta)"
    # le righe di prima del reinvio hanno consegnato 0 anche senza un messaggio dovuto
    if e.get("allerta") and e.get("consegnato") == 0 and e.get("messaggio"):
        scaduta = str(e.get("istante") or "") < (datetime.now() - REINVIO_ENTRO).isoformat()
        testo += " (non consegnata)" if scaduta else " (da consegnare)"
    return testo, classe
