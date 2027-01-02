# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import queue
import re
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config import maschera_credenziali_nel_testo

API = "https://api.telegram.org/bot{token}/{metodo}"
TIMEOUT = 20
TENTATIVI = 3
# sotto questa soglia il ritardo è quello normale dei tentativi
RITARDO_SEGNALATO = 120
# un messaggio più vecchio non si reinvia: dopo un giorno l'allerta è superata, e
# il rapporto giornaliero la conta fra quelle mai consegnate
REINVIO_ENTRO = timedelta(hours=24)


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


# un _ * ` [ non chiuso in un testo variabile fa rifiutare il messaggio a
# Telegram; l'escape vale solo fuori da grassetto e corsivo
def _letterale(testo: Any) -> str:
    return re.sub(r"([_*`\[])", r"\\\1", str(testo))


def _durata(secondi: float) -> str:
    minuti = int(secondi // 60)
    if minuti < 120:
        return f"{minuti} min"
    ore, minuti = divmod(minuti, 60)
    return f"{ore} h {minuti} min"


def _righe_ritardo(evento: Dict[str, Any]) -> list:
    creato = evento.get("creato_il")
    if not isinstance(creato, datetime):
        return []
    # creato_il è l'ora del PC e non quella del fotogramma: con una sorgente a
    # tempo simulato l'istante dell'evento può essere di giorni prima
    secondi = (datetime.now() - creato).total_seconds()
    if secondi < RITARDO_SEGNALATO:
        return []
    return [f"\u23F1 *Messaggio in ritardo di {_durata(secondi)}*"]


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
        postazione = f"*Postazione:* {_letterale(self.postazione)}"
        dove = ([postazione]
                + ([f"*Telecamera:* {_letterale(telecamera)}"] if telecamera else []))

        if evento.get("rapporto_giornaliero"):
            regolare = evento.get("rapporto_regolare", True)
            return "\n".join([
                "\U0001F7E2 *VESTA: TUTTO REGOLARE*" if regolare
                else "\U0001F7E1 *VESTA: IN FUNZIONE, CON ANOMALIE*",
                postazione,
                f"*Ora:* {istante}",
                *_righe_ritardo(evento),
                "",
                _letterale(evento["rapporto_giornaliero"]),
                "",
                "_Rapporto giornaliero. Se non arriva, VESTA non è in funzione._",
            ])

        if evento.get("ripartenza"):
            return "\n".join([
                "\U0001F504 *VESTA: RIPARTITA DOPO UN RIAVVIO*",
                postazione,
                f"*Ora:* {istante}",
                *_righe_ritardo(evento),
                "",
                _letterale(evento["ripartenza"]),
                "",
                "_Windows si è riavviato, per esempio per un'interruzione di corrente "
                "o un aggiornamento. Nessun incendio rilevato._",
            ])

        if evento.get("avviso_tecnico"):
            return "\n".join([
                "\u26A0\uFE0F *VESTA: AVVISO TECNICO*",
                *dove,
                f"*Ora:* {istante}",
                *_righe_ritardo(evento),
                "",
                _letterale(evento["avviso_tecnico"]),
                "",
                "_Avviso tecnico, nessun incendio rilevato. "
                "Finché il guasto persiste la sorveglianza è interrotta._",
            ])

        if evento.get("prova"):
            return "\n".join([
                "\u2705 *VESTA: MESSAGGIO DI PROVA*",
                postazione,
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
            *_righe_ritardo(evento),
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
                # l'eccezione di requests contiene l'URL, e l'URL il token
                dettaglio = maschera_credenziali_nel_testo(f"{type(exc).__name__}: {exc}")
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
        self._id_in_coda: set = set()
        # a parte, perché un'allerta nuova passi davanti ai reinvii: con la rete
        # lenta ognuno può durare un minuto
        self._reinvii: deque = deque()
        self.reinvio_ammesso: Optional[Callable[[], bool]] = None
        # chi registra un messaggio nello storico e lo accoda lo fa tenendo questo
        # lock, come il reinvio: fra le due operazioni il reinvio lo vedrebbe
        # non consegnato e fuori dalla coda, e partirebbe due volte
        self.prenotazione = threading.Lock()
        self.al_termine_consegna: Optional[Callable[[Dict[str, Any], EsitoInvio], None]] = None
        self.ultimo_esito: Optional[EsitoInvio] = None


    def avvia(self) -> None:
        # prima del controllo: un invio più lungo dell'attesa di ferma() è ancora
        # vivo, e con lo stop attivo finirebbe lasciando ferma la coda
        self._evento_stop.clear()
        if self._thread and self._thread.is_alive():
            return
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
        evento.setdefault("creato_il", datetime.now())
        identificativo = evento.get("id")
        try:
            with self._lock:
                if evento.get("reinvio"):
                    self._reinvii.append((evento, immagine))
                else:
                    self._coda.put_nowait((evento, immagine))
                if identificativo is not None:
                    self._id_in_coda.add(identificativo)
            return True
        except queue.Full:
            print("[telegram] coda piena: messaggio non inviato "
                  "(registrato comunque nello storico)")
            return False

    @property
    def in_attesa(self) -> int:
        return self._coda.qsize() + len(self._reinvii)

    def in_coda(self, identificativo: Any) -> bool:
        with self._lock:
            return identificativo in self._id_in_coda

    def id_in_coda(self) -> set:
        with self._lock:
            return set(self._id_in_coda)

    def _annulla_reinvii(self) -> None:
        # restano da consegnare nello storico: li riprende il giro successivo
        with self._lock:
            self._id_in_coda -= {evento.get("id") for evento, _ in self._reinvii}
            self._reinvii.clear()

    def _prossima(self) -> "Optional[Tuple[Dict[str, Any], Optional[Path]]]":
        try:
            return self._coda.get(timeout=0 if self._reinvii else 1.0)
        except queue.Empty:
            pass
        if self._reinvii and self.reinvio_ammesso is not None and not self.reinvio_ammesso():
            self._annulla_reinvii()
        with self._lock:
            return self._reinvii.popleft() if self._reinvii else None

    def _ciclo_invio(self) -> None:
        while not self._evento_stop.is_set():
            voce = self._prossima()
            if voce is None:
                # nessun messaggio, o il segnale di un ferma() già seguito da avvia()
                continue
            evento, immagine = voce
            try:
                esito = self._consegna(evento, immagine)
            except Exception as exc:
                esito = EsitoInvio(False, maschera_credenziali_nel_testo(
                    f"{type(exc).__name__}: {exc}"))
            self.ultimo_esito = esito
            if self.al_termine_consegna:
                try:
                    self.al_termine_consegna(evento, esito)
                except Exception:
                    pass
            # dopo aver scritto l'esito: tolto prima, il reinvio leggerebbe lo
            # storico ancora "da consegnare" e accoderebbe un doppione
            with self._lock:
                self._id_in_coda.discard(evento.get("id"))

    def _consegna(self, evento: Dict[str, Any], immagine: Optional[Path]) -> EsitoInvio:
        scadenza = time.monotonic() + self.minuti_massimi_tentativi * 60.0
        while True:
            esito = self.notificatore.invia(evento, immagine)
            if esito.consegnato or esito.simulato:
                return esito
            # un reinvio fa un tentativo solo e torna in coda al giro successivo:
            # con un errore che non passa, dieci messaggi da 15 minuti l'uno
            # terrebbero ferma per ore un'allerta nuova
            if evento.get("reinvio"):
                return esito
            if self._evento_stop.is_set() or time.monotonic() >= scadenza:
                return esito
            if self._evento_stop.wait(30.0):
                return esito


FORMA_TOKEN = re.compile(r"\d+:[A-Za-z0-9_-]+")
TIPI_CHAT = {"supergroup": 0, "group": 0, "channel": 1, "private": 2}


@dataclass
class GruppoTelegram:
    id: str
    titolo: str
    tipo: str


@dataclass
class EsitoTelegram:
    riuscito: bool
    dettaglio: str = ""
    nome_bot: str = ""
    gruppi: List[GruppoTelegram] = field(default_factory=list)


def _chiama(token: str, metodo: str, parametri: Optional[Dict[str, Any]] = None,
            http: Optional[Callable[..., Any]] = None) -> Tuple[Optional[Dict[str, Any]], int, str]:
    if http is None:
        try:
            import requests
        except ImportError:
            return None, 0, "modulo requests mancante"
        http = requests.post
    try:
        risposta = http(API.format(token=token, metodo=metodo), json=parametri or {},
                        timeout=TIMEOUT)
        codice = int(getattr(risposta, "status_code", 0) or 0)
        dati = risposta.json()
    except ValueError:
        return None, 0, "Telegram ha risposto in un formato inatteso"
    except Exception as exc:
        return None, 0, maschera_credenziali_nel_testo(f"{type(exc).__name__}: {exc}")
    if not isinstance(dati, dict):
        return None, codice, "Telegram ha risposto in un formato inatteso"
    if dati.get("ok"):
        return dati, codice, ""
    codice = int(dati.get("error_code") or codice)
    return dati, codice, maschera_credenziali_nel_testo(str(dati.get("description") or f"HTTP {codice}"))


def _senza_rete(dettaglio: str) -> str:
    return ("Telegram non risponde: controlla che il PC sia collegato a internet "
            f"({dettaglio}).")


def verifica_token(token: str, http: Optional[Callable[..., Any]] = None) -> EsitoTelegram:
    token = (token or "").strip()
    if not FORMA_TOKEN.fullmatch(token):
        return EsitoTelegram(False, "Il token non ha la forma giusta: è la riga che "
                                    "BotFather manda dopo /newbot, un numero, i due punti "
                                    "e una lunga serie di lettere, per esempio "
                                    "123456789:AAH4…")
    dati, codice, errore = _chiama(token, "getMe", http=http)
    if dati is None:
        return EsitoTelegram(False, _senza_rete(errore))
    if codice in (401, 404):
        return EsitoTelegram(False, "Telegram non riconosce questo token: copialo di nuovo "
                                    "da BotFather (comando /mybots, poi il bot, poi API "
                                    "Token).")
    if errore:
        return EsitoTelegram(False, f"Telegram ha rifiutato il controllo: {errore}")
    bot = dati.get("result") or {}
    nome = str(bot.get("username") or "")
    return EsitoTelegram(True, f"Bot trovato: @{nome}" if nome else "Bot trovato", nome_bot=nome)


def gruppi_da_aggiornamenti(dati: Dict[str, Any]) -> List[GruppoTelegram]:
    trovati: Dict[str, GruppoTelegram] = {}
    ultimo_visto: Dict[str, int] = {}
    for indice, aggiornamento in enumerate(dati.get("result") or []):
        if not isinstance(aggiornamento, dict):
            continue
        for chiave in ("my_chat_member", "message", "edited_message", "channel_post"):
            voce = aggiornamento.get(chiave)
            if not isinstance(voce, dict) or not isinstance(voce.get("chat"), dict):
                continue
            chat = voce["chat"]
            if chat.get("id") is None:
                continue
            identificativo = str(chat["id"])
            tipo = str(chat.get("type") or "")
            titolo = str(chat.get("title") or " ".join(
                str(chat.get(c)) for c in ("first_name", "last_name") if chat.get(c))
                or chat.get("username") or identificativo)
            # un gruppo diventa supergruppo quando si cambiano certe impostazioni,
            # e cambia identificativo: quello vecchio darebbe "chat not found"
            if voce.get("migrate_to_chat_id") is not None:
                trovati.pop(identificativo, None)
                identificativo, tipo = str(voce["migrate_to_chat_id"]), "supergroup"
            if chiave == "my_chat_member":
                stato = (voce.get("new_chat_member") or {}).get("status")
                if stato in ("left", "kicked"):
                    trovati.pop(identificativo, None)
                    continue
            if tipo not in TIPI_CHAT:
                continue
            trovati[identificativo] = GruppoTelegram(identificativo, titolo, tipo)
            ultimo_visto[identificativo] = indice
    return sorted(trovati.values(),
                  key=lambda g: (TIPI_CHAT[g.tipo], -ultimo_visto[g.id]))


def trova_gruppi(token: str, http: Optional[Callable[..., Any]] = None) -> EsitoTelegram:
    # senza offset: gli aggiornamenti non vengono consumati e restano 24 ore,
    # quindi premere di nuovo il pulsante ritrova lo stesso gruppo
    dati, codice, errore = _chiama(
        (token or "").strip(), "getUpdates",
        {"timeout": 0, "allowed_updates": ["message", "my_chat_member", "channel_post"]},
        http=http)
    if dati is None:
        return EsitoTelegram(False, _senza_rete(errore))
    if codice == 409:
        return EsitoTelegram(False, "Un altro programma sta già leggendo i messaggi di "
                                    "questo bot, per esempio un'altra copia di VESTA o un "
                                    "servizio collegato: il gruppo non si può cercare. "
                                    "Crea un bot nuovo solo per VESTA, oppure scrivi il "
                                    "Chat ID a mano.")
    if codice in (401, 404):
        return EsitoTelegram(False, "Telegram non riconosce questo token: copialo di nuovo "
                                    "da BotFather.")
    if errore:
        return EsitoTelegram(False, f"Telegram ha rifiutato la ricerca: {errore}")
    gruppi = gruppi_da_aggiornamenti(dati)
    if not gruppi:
        return EsitoTelegram(False, "Nessun gruppo trovato. Togli il bot dal gruppo e "
                                    "aggiungilo di nuovo, oppure scrivi nel gruppo il "
                                    "comando /start@nome_del_bot, poi premi di nuovo "
                                    "Trova il gruppo.")
    return EsitoTelegram(True, f"{len(gruppi)} chat trovate" if len(gruppi) > 1
                         else "Gruppo trovato", gruppi=gruppi)


def invia_messaggio_di_prova(token: str, chat_id: str, postazione: str) -> EsitoInvio:
    # un notificatore a parte: quello del motore resta con la configurazione
    # salvata finché chi configura non conferma
    return NotificatoreTelegram(token=token, chat_id=chat_id, invio_attivo=True,
                                postazione=postazione).invia_prova()


def spiega_errore_telegram(dettaglio: str) -> str:
    testo = maschera_credenziali_nel_testo(dettaglio or "")
    minuscolo = testo.lower()
    if "chat not found" in minuscolo:
        return ("Telegram non trova questa chat: il Chat ID è sbagliato, oppure il bot "
                "non è mai stato aggiunto al gruppo.")
    if "kicked" in minuscolo or "not a member" in minuscolo:
        return "Il bot non fa più parte del gruppo: aggiungilo di nuovo e riprova."
    if "upgraded to a supergroup" in minuscolo:
        return ("Il gruppo è diventato un supergruppo e ha cambiato Chat ID: premi di "
                "nuovo Trova il gruppo.")
    if "not enough rights" in minuscolo or "have no rights" in minuscolo:
        return ("Il bot non ha il permesso di scrivere in questa chat: nelle impostazioni "
                "del gruppo lascia scrivere i membri, o rendi il bot amministratore.")
    if "unauthorized" in minuscolo:
        return "Telegram non riconosce il token: copialo di nuovo da BotFather."
    if "connection" in minuscolo or "timeout" in minuscolo or "timed out" in minuscolo:
        return _senza_rete(testo)
    return testo


def _punto_cardinale(gradi: float) -> str:
    punti = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]
    return punti[int((gradi % 360) / 22.5 + 0.5) % 16]
