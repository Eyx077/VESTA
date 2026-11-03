#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import ipaddress
import os
import re
import socket
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple
from urllib.parse import quote, urlsplit

import cv2
import numpy as np

from .config import maschera_credenziali, maschera_credenziali_nel_testo

ESTENSIONI_IMMAGINE = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class FrameNonDisponibile(Exception):
    pass


class SorgenteSconosciuta(FrameNonDisponibile):
    pass


class SorgenteFrame:
    nome = "sorgente"
    tempo_simulato = False

    def apri(self) -> None: ...
    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        raise NotImplementedError
    def chiudi(self) -> None: ...
    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": type(self).__name__}


class SorgenteTelecamera(SorgenteFrame):
    def __init__(self, sorgente: str, scarta_iniziali: int = 4, tentativi: int = 3,
                 attesa_secondi: float = 3.0, timeout_secondi: float = 20.0) -> None:
        self.sorgente_grezza = sorgente
        self.nome = f"telecamera {maschera_credenziali(str(sorgente))}"
        self.scarta_iniziali = scarta_iniziali
        self.tentativi = tentativi
        self.attesa_secondi = attesa_secondi
        self.timeout_secondi = timeout_secondi
        self.ultimo_errore = None
        self.catture_fallite = 0

    @property
    def ultimo_errore(self) -> Optional[str]:
        return self._ultimo_errore

    @ultimo_errore.setter
    def ultimo_errore(self, valore: Optional[str]) -> None:
        # il messaggio di OpenCV si porta dietro l'URL RTSP con la password
        self._ultimo_errore = maschera_credenziali_nel_testo(valore) if valore else valore

    def _opzioni_ffmpeg(self) -> str:
        microsecondi = int(max(1.0, self.timeout_secondi) * 1_000_000)
        return f"rtsp_transport;tcp|timeout;{microsecondi}|stimeout;{microsecondi}"

    def _apri_cattura(self):
        sorgente: Any = self.sorgente_grezza
        if isinstance(sorgente, str) and sorgente.strip().isdigit():
            sorgente = int(sorgente.strip())
        if isinstance(sorgente, str) and sorgente.lower().startswith("rtsp"):
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = self._opzioni_ffmpeg()
            cap = cv2.VideoCapture(sorgente, cv2.CAP_FFMPEG)
        else:
            cap = cv2.VideoCapture(sorgente)
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        return cap

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        for tentativo in range(1, self.tentativi + 1):
            cap = self._apri_cattura()
            try:
                if not cap.isOpened():
                    raise FrameNonDisponibile("impossibile aprire lo stream")
                frame = None
                scaduto = time.monotonic() + self.timeout_secondi
                for i in range(self.scarta_iniziali + 1):
                    if time.monotonic() > scaduto:
                        raise FrameNonDisponibile("timeout in lettura")
                    ok, letto = cap.read()
                    if ok and letto is not None and letto.size:
                        frame = letto
                if frame is None:
                    raise FrameNonDisponibile("nessun fotogramma valido")
                if float(np.mean(frame)) < 1.0:
                    raise FrameNonDisponibile("fotogramma nero (telecamera in avvio?)")
                self.ultimo_errore = None
                self.catture_fallite = 0
                return frame
            except FrameNonDisponibile as exc:
                self.ultimo_errore = str(exc)
                if tentativo < self.tentativi:
                    time.sleep(self.attesa_secondi)
            except Exception as exc:
                self.ultimo_errore = f"{type(exc).__name__}: {exc}"
                if tentativo < self.tentativi:
                    time.sleep(self.attesa_secondi)
            finally:
                cap.release()
        self.catture_fallite += 1
        raise FrameNonDisponibile(self.ultimo_errore or "sorgente non raggiungibile")

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "telecamera",
                "ultimo_errore": self.ultimo_errore, "fallite": self.catture_fallite}


FIREWEB_BASE = "https://fireweb.cvt-aib.org/"
FIREWEB_ATTESA_PRESET = 210.0
FIREWEB_PASSO_INTERROGAZIONE = 5.0
FIREWEB_TENTATIVI_SCARICAMENTO = 3
# misurato il 16/09/2026: sette preset da ~15 s, giro di 105 s. Il margine copre
# la durata della pubblicazione e l'incertezza su quando è cominciata
FIREWEB_GIRO_SECONDI = 105.0
FIREWEB_MARGINE_GIRO = 20.0
FIREWEB_TOLLERANZA_GRADI = 0.5
# la banda con pan e tilt, il logo e l'orologio cambiano a ogni fotogramma: il
# rilevatore li vede e la verifica temporale li conta come variazione. Il bordo
# del logo CSN arriva alla riga 135, misurata sui pixel identici in 37
# fotogrammi di preset diversi: tagliarne 120 ne lasciava la punta, un oggetto
# fisso e contrastato che con la verifica disattivata nessun filtro scarta
FIREWEB_RIGHE_SOVRIMPRESSIONE = 140
FIREWEB_INTESTAZIONI = {
    "User-Agent": "VESTA (rilevamento fumo, VAB sez. C.M.; nessun comando alla telecamera)",
}


# la telecamera esegue un giro di preset, uno ogni 15 secondi: questa sorgente
# aspetta che torni quello scelto, altrimenti ogni ciclo vedrebbe un panorama
# diverso e la persistenza non confermerebbe mai
class SorgenteFireWeb(SorgenteFrame):
    def __init__(self, identificativo: str, preset_gradi: float,
                 timeout_secondi: float = 20.0) -> None:
        self.identificativo = identificativo
        self.preset_gradi = preset_gradi
        self.timeout_secondi = timeout_secondi
        self.nome = f"FireWeb {identificativo} preset {preset_gradi:g}°"
        self.percorso_immagine = f"webcam/C{identificativo}_1920x1080.jpg"
        self.ultimo_pan: Optional[float] = None
        self.ultimo_errore: Optional[str] = None
        self.catture_fallite = 0
        self.interrogazioni = 0
        self._ultima_pubblicazione: Optional[str] = None
        self._visto_alle: Optional[float] = None
        self._orologio = time.monotonic
        self._attendi = time.sleep

    @classmethod
    def da_specifica(cls, specifica: str) -> "SorgenteFireWeb":
        corpo = specifica.split("://", 1)[1]
        identificativo, _, preset = corpo.partition("@")
        if not identificativo.isdigit() or not preset:
            raise SorgenteSconosciuta(
                f"Sorgente FireWeb non valida: '{specifica}'. "
                "Usa fireweb://IDENTIFICATIVO@PRESET, per esempio fireweb://29@-109.6")
        try:
            gradi = float(preset.replace(",", "."))
        except ValueError:
            raise SorgenteSconosciuta(
                f"Sorgente FireWeb non valida: '{specifica}'. "
                f"Il preset '{preset}' non è un angolo in gradi.") from None
        return cls(identificativo, gradi)

    def _sessione(self):
        try:
            import requests
        except ImportError:
            raise FrameNonDisponibile("modulo requests mancante") from None
        return requests

    def _pan_corrente(self, requests) -> Optional[float]:
        self.interrogazioni += 1
        url = (f"{FIREWEB_BASE}lib/GetCamPan.php?cam={self.identificativo}"
               f"&Link={quote('../' + self.percorso_immagine, safe='')}&Grade=1")
        risposta = requests.get(url, headers=FIREWEB_INTESTAZIONI,
                                timeout=(5.0, self.timeout_secondi))
        risposta.raise_for_status()
        prima_riga = risposta.text.strip().splitlines()[0] if risposta.text.strip() else ""
        try:
            return float(prima_riga)
        except ValueError:
            return None

    @staticmethod
    def _differenza_angolare(a: float, b: float) -> float:
        return abs((a - b + 180.0) % 360.0 - 180.0)

    def _e_il_preset(self, pan: Optional[float]) -> bool:
        return (pan is not None and
                self._differenza_angolare(pan, self.preset_gradi) <= FIREWEB_TOLLERANZA_GRADI)

    def ritaglia(self, frame: "np.ndarray") -> "np.ndarray":
        return frame[FIREWEB_RIGHE_SOVRIMPRESSIONE:, :]

    # il sito non è nostro e nessuno ha dato il permesso di interrogarlo: fra una
    # pubblicazione del preset e la successiva passano 105 s, e interrogare il pan
    # ogni 5 s per tutto quel tempo erano circa venti richieste per fotogramma
    def _prossima_finestra(self, adesso: float) -> Optional[float]:
        if self._visto_alle is None:
            return None
        # la prima finestra k >= 1 che non si è ancora chiusa
        giri = max(1, int((adesso - self._visto_alle - FIREWEB_MARGINE_GIRO)
                          // FIREWEB_GIRO_SECONDI) + 1)
        inizio = self._visto_alle + giri * FIREWEB_GIRO_SECONDI - FIREWEB_MARGINE_GIRO
        return inizio if inizio > adesso else None

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        scaduto = self._orologio() + FIREWEB_ATTESA_PRESET
        frame = None
        try:
            requests = self._sessione()
            primo = True
            scaricamenti_falliti = 0
            while frame is None:
                # la prima interrogazione non aspetta: una telecamera parcheggiata
                # sul preset lo pubblica sempre, e dormire fino alla finestra
                # prevista la rallenterebbe a un fotogramma ogni giro
                finestra = None if primo else self._prossima_finestra(self._orologio())
                primo = False
                if finestra is not None:
                    self._attendi(max(0.0, min(finestra, scaduto) - self._orologio()))
                pan = self._pan_corrente(requests)
                self.ultimo_pan = pan
                if self._e_il_preset(pan):
                    self._visto_alle = self._orologio()
                    try:
                        frame = self._scarica_se_nuovo(requests)
                    except OSError:
                        # FireWeb chiude a volte la connessione a poche centinaia
                        # di byte dalla fine (27/09/2026: 6 cicli su 124). Si
                        # riprova al passo successivo invece di perdere il minuto,
                        # ma non all'infinito: un sito irraggiungibile deve
                        # arrivare alla barra di stato come prima
                        scaricamenti_falliti += 1
                        if scaricamenti_falliti >= FIREWEB_TENTATIVI_SCARICAMENTO:
                            raise
                if frame is None:
                    if self._orologio() > scaduto:
                        # il giro è cambiato, per esempio perché un operatore ha
                        # spostato la telecamera: la previsione va buttata, e la
                        # lettura successiva interroga di continuo e la ricostruisce
                        self._visto_alle = None
                        raise FrameNonDisponibile(
                            f"il preset {self.preset_gradi:g}° non è tornato in "
                            f"{FIREWEB_ATTESA_PRESET:.0f} secondi (ultimo pan: {pan})")
                    self._attendi(FIREWEB_PASSO_INTERROGAZIONE)
        except FrameNonDisponibile as exc:
            self.catture_fallite += 1
            self.ultimo_errore = maschera_credenziali_nel_testo(str(exc))
            raise
        except Exception as exc:
            self.catture_fallite += 1
            self.ultimo_errore = maschera_credenziali_nel_testo(f"{type(exc).__name__}: {exc}")
            raise FrameNonDisponibile(self.ultimo_errore) from None

        self.ultimo_errore = None
        self.catture_fallite = 0
        return self.ritaglia(frame)

    def _scarica_se_nuovo(self, requests) -> Optional["np.ndarray"]:
        risposta = requests.get(FIREWEB_BASE + self.percorso_immagine,
                                headers=FIREWEB_INTESTAZIONI,
                                timeout=(5.0, self.timeout_secondi))
        risposta.raise_for_status()
        pubblicazione = risposta.headers.get("Last-Modified")
        # lo stesso scatto resta pubblicato per quindici secondi: consegnarlo due
        # volte darebbe alla pipeline due fotogrammi identici, cioè un oggetto fermo
        if pubblicazione is not None and pubblicazione == self._ultima_pubblicazione:
            return None
        # il giro può avanzare durante lo scaricamento: se il pan è ancora quello
        # giusto, l'immagine appena scaricata appartiene al preset richiesto
        if not self._e_il_preset(self._pan_corrente(requests)):
            return None
        # il sito può servire il file mentre lo sta ancora scrivendo (26/09/2026):
        # imdecode lo decodifica lo stesso, con la metà inferiore casuale, e la
        # pipeline analizzerebbe quel rumore. Senza il marcatore di fine si riprova
        if not risposta.content.rstrip(b"\x00").endswith(b"\xff\xd9"):
            return None
        frame = cv2.imdecode(np.frombuffer(risposta.content, np.uint8), cv2.IMREAD_COLOR)
        if frame is None or not frame.size:
            raise FrameNonDisponibile("immagine non decodificabile")
        self._ultima_pubblicazione = pubblicazione
        return frame

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "fireweb", "pan": self.ultimo_pan,
                "ultimo_errore": self.ultimo_errore, "fallite": self.catture_fallite}


class SorgenteCartella(SorgenteFrame):
    tempo_simulato = True

    def __init__(self, cartella: str, ciclico: bool = False) -> None:
        self.cartella = Path(cartella)
        self.nome = f"cartella {self.cartella.name}"
        self.ciclico = ciclico
        self._file: List[Path] = []
        self._i = 0

    def apri(self) -> None:
        if not self.cartella.is_dir():
            raise FrameNonDisponibile(f"{self.cartella} non è una cartella")
        self._file = sorted(
            p for p in self.cartella.iterdir()
            if p.suffix.lower() in ESTENSIONI_IMMAGINE
        )
        if not self._file:
            raise FrameNonDisponibile(f"nessuna immagine in {self.cartella}")
        self._i = 0
        print(f"[{self.nome}] {len(self._file)} immagini in coda")

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        if not self._file:
            self.apri()
        if self._i >= len(self._file):
            if not self.ciclico:
                raise FrameNonDisponibile("fine della sequenza")
            self._i = 0
        percorso = self._file[self._i]
        self._i += 1
        frame = cv2.imread(str(percorso))
        if frame is None:
            raise FrameNonDisponibile(f"immagine non leggibile: {percorso.name}")
        return frame

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "cartella",
                "posizione": self._i, "totale": len(self._file)}


class SorgenteVideo(SorgenteFrame):
    tempo_simulato = True

    def __init__(self, percorso: str, intervallo_secondi: int = 60, ciclico: bool = False) -> None:
        self.percorso = Path(percorso)
        self.nome = f"video {self.percorso.name}"
        self.intervallo_secondi = intervallo_secondi
        self.ciclico = ciclico
        self._cap = None
        self._fps = 25.0
        self._secondo = 0.0

    def apri(self) -> None:
        self._cap = cv2.VideoCapture(str(self.percorso))
        if not self._cap.isOpened():
            raise FrameNonDisponibile(f"impossibile aprire il video: {self.percorso}")
        self._fps = self._cap.get(cv2.CAP_PROP_FPS) or 25.0
        self._secondo = 0.0

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        if self._cap is None:
            self.apri()
        indice = int(self._secondo * self._fps)
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, indice)
        ok, frame = self._cap.read()
        if not ok or frame is None:
            if self.ciclico:
                self._secondo = 0.0
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self._cap.read()
            if not ok or frame is None:
                raise FrameNonDisponibile("fine del video")
        self._secondo += self.intervallo_secondi
        return frame

    def chiudi(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class SorgenteSintetica(SorgenteFrame):
    tempo_simulato = True

    def __init__(self, larghezza: int = 1280, altezza: int = 720,
                 minuto_ignizione: int = 4, durata_ciclo: int = 22, seme: int = 7) -> None:
        self.durata_ciclo = durata_ciclo
        self.nome = "scena sintetica"
        self.w, self.h = larghezza, altezza
        self.minuto_ignizione = minuto_ignizione
        self._i = 0
        rng = np.random.default_rng(seme)
        img = np.zeros((altezza, larghezza, 3), np.uint8)
        self.orizzonte = int(altezza * 0.56)
        for y in range(self.orizzonte):
            t = y / max(1, self.orizzonte)
            img[y, :] = (int(202 - 42 * t), int(152 - 32 * t), int(92 - 22 * t))
        for y in range(self.orizzonte, altezza):
            t = (y - self.orizzonte) / max(1, altezza - self.orizzonte)
            img[y, :] = (int(38 + 22 * t), int(96 - 32 * t), int(34 + 12 * t))
        rumore = rng.integers(-10, 10, (altezza, larghezza, 3), dtype=np.int16)
        self._sfondo = cv2.GaussianBlur(
            np.clip(img.astype(np.int16) + rumore, 0, 255).astype(np.uint8), (3, 3), 0)

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        img = self._sfondo.copy()
        minuto = self._i % self.durata_ciclo
        k = minuto - self.minuto_ignizione
        self._i += 1
        if k < 0:
            return img
        import math
        cx = int(self.w * 0.42)
        raggio = 10 + 6 * k
        altezza_col = 30 + 26 * k
        strato = img.copy()
        passi = max(4, altezza_col // 12)
        for i in range(passi):
            t = i / float(passi - 1)
            y = int(self.orizzonte + 10 - t * altezza_col)
            r = int(raggio * (0.5 + 1.2 * t))
            dx = int(math.sin(t * 2.3) * raggio * 0.4)
            cv2.circle(strato, (cx + dx, y), r, (170, 170, 172), -1)
        strato = cv2.GaussianBlur(strato, (45, 45), 0)
        return cv2.addWeighted(strato, 0.55, img, 0.45, 0)

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "sintetica", "minuto": self._i}


def costruisci_sorgente(specifica: str, intervallo_secondi: int = 60) -> SorgenteFrame:
    s = (specifica or "").strip()
    # "finta" è il nome usato nelle prime versioni: una config.json che lo
    # porta ancora non deve fermare l'avvio
    if s.lower() in {"sintetica", "demo", "finta"}:
        return SorgenteSintetica()
    if s.lower() in {"remota", "nodi", "centrale"}:
        print("[sorgente] la sorgente 'remota' non è più supportata: uso la "
              "scena sintetica. Configurare una telecamera dall'interfaccia.")
        return SorgenteSintetica()
    if s.lower().startswith("fireweb://"):
        return SorgenteFireWeb.da_specifica(s)
    if s.lower().startswith(("rtsp://", "http://", "https://")) or s.isdigit():
        return SorgenteTelecamera(s)
    percorso = Path(s)
    if percorso.is_dir():
        return SorgenteCartella(s, ciclico=True)
    if percorso.is_file():
        return SorgenteVideo(s, intervallo_secondi=intervallo_secondi)
    # non SystemExit: è una BaseException e scavalca gli "except Exception"
    # del supervisore, così una sola telecamera con un percorso sbagliato
    # interrompeva l'avvio di tutte le altre e del thread di manutenzione
    raise SorgenteSconosciuta(
        f"Sorgente non riconosciuta: '{specifica}'. "
        "Usa un URL rtsp://, un indice USB (0), una cartella, un file video, "
        "un preset FireWeb (fireweb://29@-109.6) oppure 'sintetica'."
    )


# Preview_01_main è l'indirizzo della documentazione Reolink; gli altri due
# dipendono dal codec, e alcuni modelli rispondono solo a quello del proprio
PERCORSI_REOLINK = ("Preview_01_main", "h264Preview_01_main", "h265Preview_01_main")
# dentro un indirizzo rtsp:// questi caratteri spezzano utente e password, e
# FFmpeg decodifica % come carattere speciale
CARATTERI_VIETATI_RTSP = "@:/?#% "
APERTURA_FALLITA = "impossibile aprire lo stream"


def indirizzo_reolink(ip: str, utente: str, password: str,
                      percorso: str = PERCORSI_REOLINK[0]) -> str:
    ip = (ip or "").strip()
    utente = (utente or "").strip()
    password = password or ""
    if not ip:
        raise ValueError("Manca l'indirizzo IP della telecamera: si trova nell'app "
                         "Reolink, nelle informazioni del dispositivo, oppure nella "
                         "pagina del router.")
    if re.fullmatch(r"[\d.]+", ip):
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            raise ValueError(f"{ip} non è un indirizzo IP valido: sono quattro numeri "
                             f"da 0 a 255 separati da punti, per esempio "
                             f"192.168.1.50.") from None
    elif not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-]*", ip):
        raise ValueError("Scrivi solo l'indirizzo IP della telecamera, per esempio "
                         "192.168.1.50, senza rtsp:// né altro.")
    if not utente:
        raise ValueError("Manca il nome utente della telecamera: di solito è admin.")
    for nome, valore, cambia in (("Il nome utente", utente, "cambialo"),
                                 ("La password", password, "cambiala")):
        vietati = sorted({c for c in valore if c in CARATTERI_VIETATI_RTSP})
        if vietati:
            elenco = " ".join("spazio" if c == " " else c for c in vietati)
            raise ValueError(f"{nome} contiene caratteri che l'indirizzo della "
                             f"telecamera non accetta ({elenco}): {cambia} nell'app "
                             f"Reolink usando solo lettere, numeri e simboli come "
                             f"! - _ . * e riprova.")
    credenziali = f"{utente}:{password}"
    return f"rtsp://{credenziali}@{ip}:554/{percorso}"


@dataclass
class ProvaSorgente:
    immagine: Optional["np.ndarray"] = None
    errore: str = ""
    # il messaggio originale, mascherato: decide se vale la pena provare un altro
    # percorso Reolink, che l'errore spiegato non dice
    dettaglio: str = ""
    larghezza: int = 0
    altezza: int = 0
    monocromatica: bool = False
    buia: bool = False

    @property
    def riuscita(self) -> bool:
        return self.immagine is not None


# OpenCV dice "impossibile aprire lo stream" sia per un IP sbagliato sia per
# una password sbagliata. Una connessione alla porta li distingue, e un IP che
# non risponde si scopre in tre secondi invece che nei venti del timeout
def diagnosi_rtsp(url: str, timeout: float = 3.0) -> Optional[str]:
    try:
        parti = urlsplit(url)
        host, porta = parti.hostname, parti.port or 554
    except ValueError:
        return "L'indirizzo della telecamera non è valido: controlla la porta dopo i due punti."
    if not host:
        return "Nell'indirizzo della telecamera manca l'IP."
    try:
        with socket.create_connection((host, porta), timeout=timeout):
            return None
    except socket.gaierror:
        return (f"{host} non corrisponde a nessun apparecchio della rete: controlla "
                f"l'indirizzo.")
    except ConnectionRefusedError:
        return (f"La telecamera {host} risponde ma rifiuta il video sulla porta "
                f"{porta}: RTSP è spento. Nell'app Reolink apri le impostazioni della "
                f"telecamera, Rete, Avanzate, Impostazioni porta, e attiva RTSP.")
    except OSError:
        return (f"L'indirizzo {host} non risponde. Controlla che l'IP sia giusto, che "
                f"la telecamera sia accesa e che il PC sia collegato alla stessa rete "
                f"(lo stesso router o lo stesso Wi-Fi).")


def spiega_errore_sorgente(errore: str, specifica: str = "") -> str:
    testo = maschera_credenziali_nel_testo(errore or "").strip()
    s = (specifica or "").strip().lower()
    if APERTURA_FALLITA in testo:
        if s.startswith("rtsp://"):
            return ("La telecamera risponde ma non consegna il video: utente, password "
                    "o indirizzo sono sbagliati. Controllali nell'app Reolink; per "
                    "un'altra marca, prova l'indirizzo nel programma VLC (Media, Apri "
                    "flusso di rete).")
        if s.isdigit():
            return (f"Nessuna webcam con il numero {s}: controlla che sia collegata e "
                    f"che nessun altro programma la stia usando.")
        return f"La sorgente non si apre ({testo})."
    if "timeout in lettura" in testo or "nessun fotogramma valido" in testo:
        return ("Il collegamento si apre ma il video non arriva: la rete è lenta, o la "
                "telecamera ha già troppi collegamenti aperti. Chiudi l'app Reolink "
                "sugli altri dispositivi e riprova.")
    if "fotogramma nero" in testo:
        return ("La telecamera manda un'immagine nera: forse si sta ancora avviando. "
                "Riprova fra un minuto.")
    if "non è tornato in" in testo:
        return ("La telecamera di Montalbano non è tornata sull'inquadratura scelta "
                "entro tre minuti: forse qualcuno la sta muovendo. Riprova più tardi.")
    return testo or "La sorgente non ha consegnato nessuna immagine."


def prova_sorgente(specifica: str) -> ProvaSorgente:
    s = (specifica or "").strip()
    if not s:
        return ProvaSorgente(errore="Manca l'indirizzo della telecamera.")
    if s.lower().startswith("rtsp://"):
        diagnosi = diagnosi_rtsp(s)
        if diagnosi:
            return ProvaSorgente(errore=diagnosi, dettaglio="rete")
    try:
        sorgente = costruisci_sorgente(s)
    except SorgenteSconosciuta as exc:
        return ProvaSorgente(errore=maschera_credenziali_nel_testo(str(exc)))
    if isinstance(sorgente, SorgenteTelecamera):
        # un tentativo solo: chi prova aspetta la risposta davanti allo schermo.
        # Il timeout resta quello predefinito perché le opzioni di FFmpeg sono una
        # variabile d'ambiente del processo, condivisa con i motori in esecuzione
        sorgente.tentativi = 1
    try:
        sorgente.apri()
        frame = sorgente.leggi()
    except Exception as exc:
        grezzo = str(exc) if isinstance(exc, FrameNonDisponibile) else f"{type(exc).__name__}: {exc}"
        dettaglio = maschera_credenziali_nel_testo(grezzo)
        return ProvaSorgente(errore=spiega_errore_sorgente(dettaglio, s), dettaglio=dettaglio)
    finally:
        try:
            sorgente.chiudi()
        except Exception:
            pass
    from .temporale import LUMINOSITA_BUIO, immagine_monocromatica
    altezza, larghezza = frame.shape[:2]
    return ProvaSorgente(immagine=frame, larghezza=larghezza, altezza=altezza,
                         monocromatica=immagine_monocromatica(frame),
                         buia=float(np.mean(frame)) < LUMINOSITA_BUIO)


def prova_reolink(ip: str, utente: str, password: str,
                  prova: Callable[[str], ProvaSorgente] = prova_sorgente
                  ) -> Tuple[str, ProvaSorgente]:
    primo = indirizzo_reolink(ip, utente, password)
    esito = ProvaSorgente()
    for percorso in PERCORSI_REOLINK:
        indirizzo = indirizzo_reolink(ip, utente, password, percorso)
        esito = prova(indirizzo)
        if esito.riuscita:
            return indirizzo, esito
        # un IP che non risponde o un video che si apre e poi si blocca non
        # cambiano con il percorso: tre tentativi sarebbero solo un minuto d'attesa
        if APERTURA_FALLITA not in esito.dettaglio:
            break
    return primo, esito
