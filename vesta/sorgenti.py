#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/sorgenti.py
Da dove arriva il fotogramma.

    SorgenteTelecamera   RTSP o USB. Con riconnessione e watchdog.
    SorgenteCartella     una cartella di immagini in ordine di nome/data.
                         E' cosi' che si rigioca una sequenza vera
                         (FIgLib, pyro-sdis) per tarare le soglie.
    SorgenteVideo        un file .mp4: il tempo scorre simulato, un video
                         di 10 minuti copre 10 cicli in pochi secondi.
    SorgenteSintetica    genera un incendio finto. Serve a far vedere il
                         sistema che funziona senza telecamera ne' pesi.

C'ERA ANCHE UNA SORGENTE "REMOTA"
---------------------------------
Riceveva i fotogrammi da uno o piu' "nodi" su altri PC, per il caso in cui la
macchina in sede fosse troppo debole per far girare il modello. E' stata tolta
per due ragioni: serviva solo con piu' di una telecamera, che non abbiamo; e
non serve piu' comunque, perche' su CPU un fotogramma costa circa un secondo e
qualunque PC in sede ce la fa da solo.

Portava con se' un secondo PC da configurare, una chiave condivisa, una coda su
disco e un endpoint di rete aperto. Tornera' il giorno che ci saranno due
telecamere -- non prima.
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

import cv2
import numpy as np

from .config import maschera_credenziali, maschera_credenziali_ovunque

ESTENSIONI_IMMAGINE = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class FrameNonDisponibile(Exception):
    """La sorgente non ha prodotto un fotogramma: lo gestisce il watchdog."""


class SorgenteFrame:
    nome = "sorgente"
    tempo_simulato = False

    def apri(self) -> None: ...
    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        raise NotImplementedError
    def chiudi(self) -> None: ...
    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": type(self).__name__}


# =============================================================================
# TELECAMERA (RTSP / USB)
# =============================================================================

class SorgenteTelecamera(SorgenteFrame):
    """
    Apre e CHIUDE la telecamera a ogni ciclo invece di tenere lo stream aperto.

    Sembra inefficiente ma e' la scelta giusta a 1 frame/minuto: uno stream
    RTSP tenuto aperto per ore accumula ritardo nel buffer, si pianta a ogni
    microinterruzione di rete e ti consegna fotogrammi vecchi di minuti senza
    dirtelo. Riaprire costa 1-2 secondi e ti garantisce che il fotogramma sia
    di adesso -- che e' l'unica cosa che conta.
    """

    def __init__(self, sorgente: str, scarta_iniziali: int = 4, tentativi: int = 3,
                 attesa_sec: float = 3.0, timeout_sec: float = 20.0) -> None:
        self.sorgente_grezza = sorgente
        # `nome` finisce nei log e nell'interfaccia; solo `sorgente_grezza`
        # serve a connettersi davvero. Mascherare qui vuol dire che la password
        # della telecamera non entra proprio dentro vesta.log, che resta sul
        # disco per sempre e che qualcuno prima o poi mandera' via mail per
        # farsi aiutare.
        self.nome = f"telecamera {maschera_credenziali(str(sorgente))}"
        self.scarta_iniziali = scarta_iniziali
        self.tentativi = tentativi
        self.attesa_sec = attesa_sec
        self.timeout_sec = timeout_sec
        self.ultimo_errore = None
        self.catture_fallite = 0

    # `ultimo_errore` e' una proprieta' e non un attributo per una ragione
    # sola: dentro ci finisce `str(exc)`, e un errore di OpenCV o FFmpeg si
    # porta dietro l'indirizzo che stava aprendo -- password RTSP compresa. Da
    # qui quel testo esce in tre etichette dell'interfaccia e nel battito
    # Telegram, che lascia la macchina. Mascherare in scrittura invece che nei
    # punti di lettura vuol dire che il percorso nuovo scritto fra un anno non
    # puo' dimenticarsene: non c'e' niente da ricordarsi.
    @property
    def ultimo_errore(self) -> Optional[str]:
        return self._ultimo_errore

    @ultimo_errore.setter
    def ultimo_errore(self, valore: Optional[str]) -> None:
        self._ultimo_errore = maschera_credenziali_ovunque(valore) if valore else valore

    def _opzioni_ffmpeg(self) -> str:
        """
        Il guasto che questa riga impedisce e' il peggiore che VESTA possa
        avere, ed e' peggiore di un crash.

        Se la telecamera resta raggiungibile in TCP ma smette di consegnare
        video -- singhiozzo dello switch PoE, firmware impallato, firewall che
        passa a DROP a sessione aperta -- `cap.read()` non ritorna piu'. Il
        timeout scritto in `leggi()` non serve: e' controllato FRA una lettura
        e l'altra, non puo' interrompere quella in corso. E da li' in poi ogni
        indicatore mente: il filo del motore risulta vivo, `errori_consecutivi`
        resta 0 quindi il watchdog non parte, il compito pianificato non
        riavvia niente perche' il processo non e' morto. VESTA ha smesso di
        guardare il bosco e tutto dice che lo sta guardando.

        `timeout` e' il nome nuovo, `stimeout` quello vecchio: le build di
        FFmpeg in giro usano l'uno o l'altro e quella che non riconosce la
        chiave la ignora, quindi si scrivono entrambe.

        `rtsp_transport;tcp` non cambia il comportamento -- FFmpeg chiede gia'
        TCP interleaved come prima scelta -- ma va scritto lo stesso: OpenCV
        applica il proprio default SOLO se questa variabile non esiste, e da
        qui in avanti esiste. Senza, avremmo silenziosamente ripiegato su UDP.
        """
        microsecondi = int(max(1.0, self.timeout_sec) * 1_000_000)
        return f"rtsp_transport;tcp|timeout;{microsecondi}|stimeout;{microsecondi}"

    def _apri_cattura(self):
        sorgente: Any = self.sorgente_grezza
        if isinstance(sorgente, str) and sorgente.strip().isdigit():
            sorgente = int(sorgente.strip())
        if isinstance(sorgente, str) and sorgente.lower().startswith("rtsp"):
            # Va impostata PRIMA di costruire la cattura: OpenCV la legge
            # quando apre, non quando la si scrive.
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
                    raise FrameNonDisponibile("stream non apribile")
                frame = None
                scaduto = time.monotonic() + self.timeout_sec
                # scarto i primi fotogrammi: spesso sono neri o dal buffer vecchio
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
                    time.sleep(self.attesa_sec)
            except Exception as exc:
                self.ultimo_errore = f"{type(exc).__name__}: {exc}"
                if tentativo < self.tentativi:
                    time.sleep(self.attesa_sec)
            finally:
                cap.release()
        self.catture_fallite += 1
        raise FrameNonDisponibile(self.ultimo_errore or "sorgente muta")

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "telecamera",
                "ultimo_errore": self.ultimo_errore, "fallite": self.catture_fallite}


# =============================================================================
# CARTELLA DI IMMAGINI  (rigiocare sequenze vere)
# =============================================================================

class SorgenteCartella(SorgenteFrame):
    """
    Legge le immagini di una cartella in ordine, una per ciclo.

    E' il modo giusto di tarare il sistema: scarichi una sequenza vera
    (FIgLib e' campionata a 1 frame/minuto, come VESTA), la fai rigiocare, e
    misuri quanti minuti passano dall'ignizione all'allerta e quanti falsi
    allarmi produci. Numeri, non impressioni.
    """

    tempo_simulato = True

    def __init__(self, cartella: str, ciclico: bool = False) -> None:
        self.cartella = Path(cartella)
        self.nome = f"cartella {self.cartella.name}"
        self.ciclico = ciclico
        self._file: List[Path] = []
        self._i = 0

    def apri(self) -> None:
        if not self.cartella.is_dir():
            raise FrameNonDisponibile(f"{self.cartella} non e' una cartella")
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
                raise FrameNonDisponibile("sequenza esaurita")
            self._i = 0
        percorso = self._file[self._i]
        self._i += 1
        frame = cv2.imread(str(percorso))
        if frame is None:
            raise FrameNonDisponibile(f"immagine illeggibile: {percorso.name}")
        return frame

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "cartella",
                "posizione": self._i, "totale": len(self._file)}


# =============================================================================
# FILE VIDEO  (POC a tempo simulato, come gia' facevi in Colab)
# =============================================================================

class SorgenteVideo(SorgenteFrame):
    tempo_simulato = True

    def __init__(self, percorso: str, intervallo_sec: int = 60, ciclico: bool = False) -> None:
        self.percorso = Path(percorso)
        self.nome = f"video {self.percorso.name}"
        self.intervallo_sec = intervallo_sec
        self.ciclico = ciclico
        self._cap = None
        self._fps = 25.0
        self._secondo = 0.0

    def apri(self) -> None:
        self._cap = cv2.VideoCapture(str(self.percorso))
        if not self._cap.isOpened():
            raise FrameNonDisponibile(f"video non apribile: {self.percorso}")
        self._fps = self._cap.get(cv2.CAP_PROP_FPS) or 25.0
        self._secondo = 0.0

    def leggi(self, quando: Optional[datetime] = None) -> "np.ndarray":
        if self._cap is None:
            self.apri()
        # invece di leggere tutti i fotogrammi, salto direttamente al secondo giusto
        indice = int(self._secondo * self._fps)
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, indice)
        ok, frame = self._cap.read()
        if not ok or frame is None:
            if self.ciclico:
                self._secondo = 0.0
                self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self._cap.read()
            if not ok or frame is None:
                raise FrameNonDisponibile("video finito")
        self._secondo += self.intervallo_sec
        return frame

    def chiudi(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


# =============================================================================
# SORGENTE SINTETICA  (dimostrazione senza telecamera)
# =============================================================================

class SorgenteSintetica(SorgenteFrame):
    """
    Paesaggio finto con un incendio che parte al minuto indicato e cresce.
    Serve per far vedere il sistema che funziona, e per le prove automatiche.
    """

    tempo_simulato = True

    def __init__(self, larghezza: int = 1280, altezza: int = 720,
                 minuto_ignizione: int = 4, durata_ciclo: int = 22, seme: int = 7) -> None:
        self.durata_ciclo = durata_ciclo   # poi l'incendio "si spegne" e si ricomincia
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
        velo = img.copy()
        passi = max(4, altezza_col // 12)
        for i in range(passi):
            t = i / float(passi - 1)
            y = int(self.orizzonte + 10 - t * altezza_col)
            r = int(raggio * (0.5 + 1.2 * t))
            dx = int(math.sin(t * 2.3) * raggio * 0.4)
            cv2.circle(velo, (cx + dx, y), r, (170, 170, 172), -1)
        velo = cv2.GaussianBlur(velo, (45, 45), 0)
        return cv2.addWeighted(velo, 0.55, img, 0.45, 0)

    def stato(self) -> dict:
        return {"sorgente": self.nome, "tipo": "sintetica", "minuto": self._i}


# =============================================================================
# FABBRICA
# =============================================================================

def costruisci_sorgente(specifica: str, intervallo_sec: int = 60) -> SorgenteFrame:
    """
    Riconosce da sola cosa le hai passato:
        "0" / "1"          -> webcam USB
        "rtsp://..."       -> telecamera IP
        una cartella       -> sequenza di immagini
        un file video      -> POC a tempo simulato
        "sintetica"        -> scena generata
    """
    s = (specifica or "").strip()
    if s.lower() in {"sintetica", "demo", "finta"}:
        return SorgenteSintetica()
    if s.lower() in {"remota", "nodi", "centrale"}:
        # Configurazione salvata prima che il modo a nodi venisse tolto.
        # Meglio ripiegare dicendolo che rifiutarsi di partire: una
        # sorveglianza antincendio non deve morire per una voce stantia.
        print("[sorgente] 'remota' non esiste piu' (il modo a nodi e' stato "
              "tolto): passo alla scena sintetica. Imposta una telecamera "
              "vera dall'interfaccia.")
        return SorgenteSintetica()
    if s.lower().startswith(("rtsp://", "http://", "https://")) or s.isdigit():
        return SorgenteTelecamera(s)
    percorso = Path(s)
    if percorso.is_dir():
        # ciclico: una dimostrazione davanti a delle persone non deve finire
        # a meta' frase. A sequenza esaurita, senza questo, il watchdog
        # scambia la fine per un guasto e manda un avviso vero.
        return SorgenteCartella(s, ciclico=True)
    if percorso.is_file():
        return SorgenteVideo(s, intervallo_sec=intervallo_sec)
    raise SystemExit(
        f"Sorgente non riconosciuta: '{specifica}'.\n"
        "Usa un URL rtsp://, un indice USB (0), una cartella, un file video "
        "oppure 'sintetica'."
    )
