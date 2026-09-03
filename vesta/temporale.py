#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
 Project VESTA  --  vesta/temporale.py
 Analisi temporale, filtro di persistenza e Modello B fisico.
=============================================================================

PERCHE' QUESTO MODULO ESISTE
----------------------------
Confermare un sospetto con un burst di 3 frame a 2 secondi di distanza non
basta. Il problema e' che in 6 secondi un pennacchio di fumo e' identico a
se stesso: il burst fotografa tre volte la stessa ambiguita'. Il segnale che
distingue davvero il fumo da nebbia, nuvole basse, foschia, polvere e riflessi
NON e' istantaneo, e' la dinamica su 2-10 minuti:

    fumo    -> cresce, sale, resta ancorato allo stesso punto a terra,
               ha bordi morbidi, desatura cio' che copre
    nuvola  -> trasla, non e' ancorata al terreno, dimensione ~costante
    nebbia  -> cambia tutto il fotogramma insieme, non una regione
    polvere -> compare e sparisce entro il minuto successivo
    riflesso-> non cresce e segue il sole, non il terreno

La cadenza di 1 frame/minuto NON e' un limite: e' esattamente la finestra
temporale in cui il fenomeno si distingue. Il dataset di riferimento del
settore (FIgLib, HPWREN/UCSD) e' campionato a 1 frame al minuto proprio
per questo.

COSA AGGIUNGE
-------------
    BufferTemporale     memoria circolare degli ultimi N frame al minuto
    FiltroPersistenza   K rilevamenti su N minuti NELLA STESSA ZONA
    VerificatoreTemporale  Modello B vero: fisica del pennacchio, non una
                        seconda rete neurale (errori davvero scorrelati)
    RilevatoreATile     divide la fascia dell'orizzonte in tile sovrapposti
                        cosi' un pennacchio da 40 px non muore nel resize
    MascheraStatica     zone da ignorare (camini, case, strade bianche)
    azimut_da_x         direzione bussola della colonna, per la squadra

COMPATIBILITA'
--------------
Lavora per duck typing su oggetti che espongono .confidenza / .rilevamenti /
.bbox, senza importare il resto del pacchetto. Puo' girare anche da solo
(vedi autotest in fondo):

    python vesta/temporale.py --autotest

DIPENDENZE
    pip install opencv-python numpy
"""

from __future__ import annotations

import argparse
import math
import sys
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


# =============================================================================
# 1. PARAMETRI
# =============================================================================

# --- Buffer e persistenza ---------------------------------------------------
FINESTRA_MINUTI = 12            # quanti frame al minuto teniamo in memoria
PERSISTENZA_K = 3               # rilevamenti positivi necessari...
PERSISTENZA_N = 10              # ...dentro una finestra di N minuti
GRIGLIA_COLONNE = 16            # ancoraggio spaziale: colonne della griglia
GRIGLIA_RIGHE = 9               # ...e righe. Una cella ~ 120x120 px su 1080p
RAGGIO_CELLE = 1                # celle adiacenti che contano come "stessa zona"

# --- Verificatore temporale (Modello B) -------------------------------------
RITARDO_RIFERIMENTO = 4         # confronto il frame attuale con quello di N minuti fa
SOGLIA_DESATURAZIONE = 12       # calo di saturazione (0-255) che segna "grigiore"
SOGLIA_LUMINANZA = 8            # variazione di luminosita' (0-255) minima
AREA_MINIMA_FRAZIONE = 0.004    # sotto questa frazione della ROI e' rumore
RIF_VARIANZA_LAPLACIANO = 180.0 # sopra questo valore i bordi sono "duri" (non fumo)
PESI_VERIFICA = {               # somma = 1.0
    "crescita": 0.28,
    "ancoraggio": 0.26,
    "salita": 0.14,
    "morbidezza": 0.12,
    "specificita": 0.20,
}

# --- Tiling -----------------------------------------------------------------
TILE_LATO = 512                 # lato del tile in pixel sul frame originale
TILE_SOVRAPPOSIZIONE = 0.25     # 25% di overlap: un pennacchio a cavallo non si perde
FASCIA_ORIZZONTE = (0.25, 0.85) # frazione verticale del frame da analizzare

# --- Geometria --------------------------------------------------------------
FOV_ORIZZONTALE_GRADI = 60.0    # campo visivo della telecamera (da calibrare!)
AZIMUT_CENTRO_GRADI = 0.0       # direzione bussola del centro inquadratura


# =============================================================================
# 2. STRUTTURE DATI
# =============================================================================

@dataclass
class Campione:
    """Un frame al minuto piu' l'esito del Modello A su quel frame."""
    istante: datetime
    frame: "np.ndarray"                       # copia ridotta, per l'analisi
    confidenza: float = 0.0
    bbox: Optional[Tuple[int, int, int, int]] = None
    cella: Optional[Tuple[int, int]] = None
    etichetta: str = ""

    @property
    def positivo(self) -> bool:
        return self.bbox is not None


@dataclass
class EsitoPersistenza:
    """Risposta del filtro K-su-N."""
    confermato: bool
    conteggio: int
    richiesti: int
    cella: Optional[Tuple[int, int]]
    bbox_unione: Optional[Tuple[int, int, int, int]]
    minuti_dal_primo: float
    istanti: List[datetime] = field(default_factory=list)

    def descrizione(self) -> str:
        if self.cella is None:
            return f"nessuna zona persistente ({self.conteggio}/{self.richiesti})"
        return (
            f"zona {self.cella} -> {self.conteggio}/{self.richiesti} rilevamenti "
            f"in {self.minuti_dal_primo:.0f} min"
        )


@dataclass
class EsitoTemporale:
    """Risposta del Modello B fisico."""
    punteggio: float
    metriche: Dict[str, float]
    motivo: str = ""
    area_frazione: float = 0.0

    # --- compatibilita' con RisultatoInferenza (vesta/rilevatori.py) --------
    @property
    def confidenza(self) -> float:
        return self.punteggio

    def riassunto(self) -> str:
        parti = " ".join(f"{k}={v:.2f}" for k, v in self.metriche.items())
        return f"score={self.punteggio:.3f} [{parti}]"


# =============================================================================
# 3. BUFFER TEMPORALE
# =============================================================================

class BufferTemporale:
    """
    Memoria circolare degli ultimi FINESTRA_MINUTI frame al minuto.

    Sostituisce concettualmente il burst a 2 secondi: il contesto utile non e'
    "tre foto ravvicinate adesso" ma "com'era questa scena dieci minuti fa".
    Il costo in RAM e' trascurabile perche' salviamo i frame ridimensionati.
    """

    def __init__(self, capienza: int = FINESTRA_MINUTI, lato_analisi: int = 960) -> None:
        self.capienza = capienza
        self.lato_analisi = lato_analisi
        self._campioni: Deque[Campione] = deque(maxlen=capienza)

    # -- inserimento ---------------------------------------------------------

    def aggiungi(
        self,
        istante: datetime,
        frame: "np.ndarray",
        risultato: Any = None,
        soglia_minima: float = 0.0,
    ) -> Campione:
        """
        Registra un frame e, se il Modello A ha prodotto un rilevamento sopra
        soglia_minima, anche la sua posizione. I frame negativi vanno registrati
        lo stesso: sono il riferimento "scena pulita" del verificatore.
        """
        piccolo = self._riduci(frame)
        conf, bbox, etichetta = self._estrai(risultato, frame.shape, piccolo.shape)
        if conf < soglia_minima:
            bbox, etichetta = None, ""
        cella = self.cella_di(bbox, piccolo.shape) if bbox else None
        campione = Campione(
            istante=istante, frame=piccolo, confidenza=conf,
            bbox=bbox, cella=cella, etichetta=etichetta,
        )
        self._campioni.append(campione)
        return campione

    def _riduci(self, frame: "np.ndarray") -> "np.ndarray":
        h, w = frame.shape[:2]
        if w <= self.lato_analisi:
            return frame.copy()
        scala = self.lato_analisi / float(w)
        return cv2.resize(frame, (self.lato_analisi, max(1, int(round(h * scala)))))

    @staticmethod
    def _estrai(risultato: Any, forma_orig, forma_ridotta) -> Tuple[float, Optional[Tuple[int, int, int, int]], str]:
        """Legge confidenza e bbox da un RisultatoInferenza, riscalando la bbox."""
        if risultato is None:
            return 0.0, None, ""
        conf = float(getattr(risultato, "confidenza", 0.0) or 0.0)
        rilevamenti = list(getattr(risultato, "rilevamenti", []) or [])
        if not rilevamenti:
            return conf, None, ""
        migliore = max(rilevamenti, key=lambda r: float(getattr(r, "confidenza", 0.0) or 0.0))
        bbox = getattr(migliore, "bbox", None)
        etichetta = str(getattr(migliore, "classe", "") or "")
        if bbox is None:
            return conf, None, etichetta
        scala = forma_ridotta[1] / float(forma_orig[1])
        x1, y1, x2, y2 = (int(round(v * scala)) for v in bbox)
        return conf, (x1, y1, x2, y2), etichetta

    # -- lettura -------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._campioni)

    @property
    def ultimo(self) -> Optional[Campione]:
        return self._campioni[-1] if self._campioni else None

    def campioni(self) -> List[Campione]:
        return list(self._campioni)

    def in_finestra(self, minuti: int) -> List[Campione]:
        if not self._campioni:
            return []
        limite = self._campioni[-1].istante - timedelta(minutes=minuti)
        return [c for c in self._campioni if c.istante >= limite]

    def riferimento(self, ritardo_minuti: int = RITARDO_RIFERIMENTO) -> Optional[Campione]:
        """
        Il frame "scena pulita" da usare come sfondo: il piu' vecchio disponibile
        entro ritardo_minuti, preferendo un campione senza rilevamenti.
        """
        if len(self._campioni) < 2:
            return None
        adesso = self._campioni[-1].istante
        candidati = [
            c for c in list(self._campioni)[:-1]
            if (adesso - c.istante) >= timedelta(minutes=1)
        ]
        if not candidati:
            return None
        entro = [c for c in candidati if (adesso - c.istante) <= timedelta(minutes=ritardo_minuti)]
        scelta = entro or candidati
        puliti = [c for c in scelta if not c.positivo]
        return (puliti or scelta)[0]

    def traccia(self, cella: Tuple[int, int], minuti: int = PERSISTENZA_N) -> List[Campione]:
        """Tutti i campioni positivi nella stessa zona, in ordine cronologico."""
        return [
            c for c in self.in_finestra(minuti)
            if c.cella is not None and _celle_vicine(c.cella, cella, RAGGIO_CELLE)
        ]

    # -- griglia -------------------------------------------------------------

    @staticmethod
    def cella_di(bbox: Tuple[int, int, int, int], forma) -> Tuple[int, int]:
        h, w = forma[:2]
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0
        col = int(min(GRIGLIA_COLONNE - 1, max(0, cx / w * GRIGLIA_COLONNE)))
        rig = int(min(GRIGLIA_RIGHE - 1, max(0, cy / h * GRIGLIA_RIGHE)))
        return (col, rig)


def _celle_vicine(a: Tuple[int, int], b: Tuple[int, int], raggio: int) -> bool:
    return abs(a[0] - b[0]) <= raggio and abs(a[1] - b[1]) <= raggio


# =============================================================================
# 4. FILTRO DI PERSISTENZA  (il vero antidoto ai falsi allarmi)
# =============================================================================

class FiltroPersistenza:
    """
    Regola: allerta solo se ci sono almeno K rilevamenti positivi negli ultimi
    N minuti E cadono tutti nella stessa zona dell'immagine.

    Perche' e' il pezzo piu' importante del sistema, in numeri:
        1 frame/minuto = 1440 frame al giorno per telecamera.
        Con un tasso di falsi positivi dell'1% per frame -> 14 allarmi falsi
        al giorno. La squadra smette di guardare il telefono in una settimana.
        Con K=3 su N=10 e ancoraggio spaziale, servono 3 errori indipendenti
        nella stessa cella entro 10 minuti: la probabilita' crolla di circa
        tre ordini di grandezza, mentre il fumo vero -- che persiste e cresce
        -- passa comunque.

    Costo: il ritardo di allerta cresce di (K-1) minuti. Su un incendio
    boschivo, rilevare a 3 minuti invece che a 1 non cambia nulla di
    operativo; ricevere 14 falsi allarmi al giorno si'.
    """

    def __init__(self, k: int = PERSISTENZA_K, n: int = PERSISTENZA_N, raggio: int = RAGGIO_CELLE) -> None:
        self.k = k
        self.n = n
        self.raggio = raggio

    def valuta(self, buffer: BufferTemporale) -> EsitoPersistenza:
        campioni = [c for c in buffer.in_finestra(self.n) if c.positivo]
        if not campioni:
            return EsitoPersistenza(False, 0, self.k, None, None, 0.0)

        # raggruppo per zona, tollerando celle adiacenti
        gruppi: List[List[Campione]] = []
        for c in campioni:
            for g in gruppi:
                if _celle_vicine(c.cella, g[0].cella, self.raggio):
                    g.append(c)
                    break
            else:
                gruppi.append([c])

        migliore = max(gruppi, key=len)
        conteggio = len(migliore)
        istanti = [c.istante for c in migliore]
        durata = (istanti[-1] - istanti[0]).total_seconds() / 60.0
        unione = _unione_bbox([c.bbox for c in migliore])
        return EsitoPersistenza(
            confermato=conteggio >= self.k,
            conteggio=conteggio,
            richiesti=self.k,
            cella=migliore[0].cella,
            bbox_unione=unione,
            minuti_dal_primo=durata,
            istanti=istanti,
        )


def _unione_bbox(boxes: Sequence[Tuple[int, int, int, int]]) -> Optional[Tuple[int, int, int, int]]:
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    x1 = min(b[0] for b in boxes); y1 = min(b[1] for b in boxes)
    x2 = max(b[2] for b in boxes); y2 = max(b[3] for b in boxes)
    return (x1, y1, x2, y2)


# =============================================================================
# 5. VERIFICATORE TEMPORALE  (Modello B, davvero indipendente)
# =============================================================================

class VerificatoreTemporale:
    """
    Modello B: non e' una seconda rete neurale, e' la fisica del pennacchio.

    Due CNN addestrate sullo stesso dataset sbagliano INSIEME: gli errori sono
    correlati e la "doppia conferma" vale molto meno di quanto sembri. Un
    verificatore che guarda una grandezza diversa -- l'evoluzione temporale
    della regione invece dell'aspetto del singolo frame -- produce errori
    davvero scorrelati, ed e' li' che la doppia conferma diventa
    statisticamente significativa (nota gia' presente nel tuo diagramma:
    questo modulo la rende vera).

    Cinque metriche, tutte in 0-1:
      crescita     l'area della regione alterata aumenta nel tempo
      ancoraggio   il bordo inferiore resta fermo (il fumo nasce da un punto
                   a terra); nuvole e ombre traslano
      salita       il bordo superiore sale (il pennacchio si alza)
      morbidezza   bordi sfumati: il fumo non ha contorni netti
      specificita' la variazione e' locale, non su tutto il fotogramma
                   (uccide esposizione automatica, nebbia diffusa, camera
                   mossa, cambio di luce all'alba)
    """

    nome = "Modello B (verifica temporale)"

    def __init__(self, pesi: Optional[Dict[str, float]] = None) -> None:
        self.pesi = dict(pesi or PESI_VERIFICA)

    def carica(self) -> None:
        pass  # nessun peso da caricare: e' il vantaggio di questo approccio

    # -- API principale ------------------------------------------------------

    def verifica(
        self,
        buffer: BufferTemporale,
        roi: Optional[Tuple[int, int, int, int]] = None,
        ritardo: int = RITARDO_RIFERIMENTO,
    ) -> EsitoTemporale:
        attuale = buffer.ultimo
        if attuale is None:
            return EsitoTemporale(0.0, {}, "buffer vuoto")

        storia = [c for c in buffer.campioni()][-(ritardo + 1):]
        if len(storia) < 3:
            return EsitoTemporale(0.0, {}, f"storia insufficiente ({len(storia)} frame, servono 3)")

        riferimento = storia[0]
        roi = roi or attuale.bbox
        h, w = attuale.frame.shape[:2]
        roi = _espandi_roi(roi, w, h, fattore=1.6) if roi else (0, 0, w, h)

        # maschere di variazione: attuale e intermedie, tutte contro lo stesso sfondo
        maschere = [
            self._maschera_variazione(c.frame, riferimento.frame)
            for c in storia[1:]
        ]
        if not maschere:
            return EsitoTemporale(0.0, {}, "nessuna maschera calcolabile")

        aree, riquadri = [], []
        for m in maschere:
            box, area = _componente_principale(m, roi)
            riquadri.append(box)
            aree.append(area)

        area_roi = float(max(1, (roi[2] - roi[0]) * (roi[3] - roi[1])))
        frazione = aree[-1] / area_roi
        if frazione < AREA_MINIMA_FRAZIONE:
            return EsitoTemporale(
                0.0, {"area": frazione}, "variazione troppo piccola: rumore", frazione
            )

        metriche = {
            "crescita": self._crescita(aree),
            "ancoraggio": self._ancoraggio(riquadri, roi),
            "salita": self._salita(riquadri, roi),
            "morbidezza": self._morbidezza(attuale.frame, maschere[-1], roi),
            "specificita": self._specificita(maschere[-1], roi),
        }
        punteggio = sum(self.pesi.get(k, 0.0) * v for k, v in metriche.items())
        return EsitoTemporale(
            punteggio=round(float(punteggio), 4),
            metriche={k: round(float(v), 3) for k, v in metriche.items()},
            motivo="",
            area_frazione=frazione,
        )

    # -- segmentazione -------------------------------------------------------

    @staticmethod
    def _maschera_variazione(frame: "np.ndarray", riferimento: "np.ndarray") -> "np.ndarray":
        """
        Pixel che sono diventati piu' grigi rispetto allo sfondo di riferimento.

        Il fumo fa due cose insieme: cambia la luminanza (schiarisce su
        vegetazione scura, scurisce contro il cielo) e SOPRATTUTTO abbassa la
        saturazione, perche' e' un velo acromatico sopra la scena. Richiedere
        entrambe le condizioni scarta le ombre delle nuvole (che scuriscono ma
        non desaturano) e i cambi di esposizione (che alzano tutto il frame).
        """
        if frame.shape != riferimento.shape:
            riferimento = cv2.resize(riferimento, (frame.shape[1], frame.shape[0]))
        a = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV).astype(np.int16)
        b = cv2.cvtColor(cv2.GaussianBlur(riferimento, (5, 5), 0), cv2.COLOR_BGR2HSV).astype(np.int16)

        calo_saturazione = b[:, :, 1] - a[:, :, 1]          # positivo = ha perso colore
        variazione_luce = np.abs(a[:, :, 2] - b[:, :, 2])   # in un verso o nell'altro

        maschera = ((calo_saturazione > SOGLIA_DESATURAZIONE) &
                    (variazione_luce > SOGLIA_LUMINANZA)).astype(np.uint8) * 255
        nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        maschera = cv2.morphologyEx(maschera, cv2.MORPH_OPEN, nucleo)
        maschera = cv2.morphologyEx(maschera, cv2.MORPH_CLOSE, nucleo, iterations=2)
        return maschera

    # -- metriche ------------------------------------------------------------

    @staticmethod
    def _crescita(aree: Sequence[float]) -> float:
        """L'area cresce nel tempo? Confronto la prima meta' con la seconda."""
        if len(aree) < 2 or aree[-1] <= 0:
            return 0.0
        meta = max(1, len(aree) // 2)
        prima = float(np.mean(aree[:meta])) + 1.0
        dopo = float(np.mean(aree[meta:])) + 1.0
        rapporto = dopo / prima
        # rapporto 1.0 -> 0 ; rapporto >= 2.0 -> 1
        return float(np.clip((rapporto - 1.0), 0.0, 1.0))

    @staticmethod
    def _ancoraggio(riquadri: Sequence[Optional[Tuple[int, int, int, int]]], roi) -> float:
        """Base ferma e centro orizzontale fermo = colonna ancorata al terreno."""
        validi = [b for b in riquadri if b]
        if len(validi) < 2:
            return 0.0
        larghezza = max(1.0, float(roi[2] - roi[0]))
        altezza = max(1.0, float(roi[3] - roi[1]))
        basi = [b[3] for b in validi]
        centri = [(b[0] + b[2]) / 2.0 for b in validi]
        deriva_base = (max(basi) - min(basi)) / altezza
        deriva_oriz = (max(centri) - min(centri)) / larghezza
        # tolleranza: 20% in verticale, 25% in orizzontale
        p_base = 1.0 - np.clip(deriva_base / 0.20, 0.0, 1.0)
        p_oriz = 1.0 - np.clip(deriva_oriz / 0.25, 0.0, 1.0)
        return float(min(p_base, p_oriz))

    @staticmethod
    def _salita(riquadri: Sequence[Optional[Tuple[int, int, int, int]]], roi) -> float:
        """Il bordo superiore sale (y diminuisce) mentre la base resta."""
        validi = [b for b in riquadri if b]
        if len(validi) < 2:
            return 0.0
        altezza = max(1.0, float(roi[3] - roi[1]))
        salita = (validi[0][1] - validi[-1][1]) / altezza
        return float(np.clip(salita / 0.15, 0.0, 1.0))

    @staticmethod
    def _morbidezza(frame: "np.ndarray", maschera: "np.ndarray", roi) -> float:
        """Bordi sfumati -> fumo. Bordi netti -> oggetto solido, ombra, tetto."""
        x1, y1, x2, y2 = roi
        ritaglio = frame[y1:y2, x1:x2]
        sotto = maschera[y1:y2, x1:x2]
        if ritaglio.size == 0 or cv2.countNonZero(sotto) < 30:
            return 0.0
        grigio = cv2.cvtColor(ritaglio, cv2.COLOR_BGR2GRAY)
        lap = cv2.Laplacian(grigio, cv2.CV_64F)
        valori = lap[sotto > 0]
        if valori.size == 0:
            return 0.0
        varianza = float(np.var(valori))
        return float(np.clip(1.0 - varianza / RIF_VARIANZA_LAPLACIANO, 0.0, 1.0))

    @staticmethod
    def _specificita(maschera: "np.ndarray", roi) -> float:
        """
        La variazione e' locale o ha toccato tutto il fotogramma?
        Se e' ovunque non e' fumo: e' l'esposizione automatica, la nebbia che
        entra, la luce che cambia all'alba, o la telecamera che si e' mossa.
        """
        h, w = maschera.shape[:2]
        x1, y1, x2, y2 = roi
        dentro = float(cv2.countNonZero(maschera[y1:y2, x1:x2]))
        totale = float(cv2.countNonZero(maschera))
        fuori = max(0.0, totale - dentro)
        area_dentro = max(1.0, float((x2 - x1) * (y2 - y1)))
        area_fuori = max(1.0, float(h * w - area_dentro))
        densita_dentro = dentro / area_dentro
        densita_fuori = fuori / area_fuori
        if densita_dentro <= 0:
            return 0.0
        rapporto = densita_fuori / densita_dentro
        return float(np.clip(1.0 - rapporto, 0.0, 1.0))


def _espandi_roi(roi, w: int, h: int, fattore: float = 1.5) -> Tuple[int, int, int, int]:
    x1, y1, x2, y2 = roi
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    lw = (x2 - x1) * fattore / 2.0
    lh = (y2 - y1) * fattore / 2.0
    return (
        int(max(0, cx - lw)), int(max(0, cy - lh)),
        int(min(w, cx + lw)), int(min(h, cy + lh)),
    )


def _componente_principale(maschera: "np.ndarray", roi) -> Tuple[Optional[Tuple[int, int, int, int]], float]:
    """Bounding box e area della macchia piu' grande dentro la ROI."""
    x1, y1, x2, y2 = roi
    sotto = maschera[y1:y2, x1:x2]
    if sotto.size == 0:
        return None, 0.0
    n, _, stats, _ = cv2.connectedComponentsWithStats(sotto, connectivity=8)
    if n <= 1:
        return None, 0.0
    idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    sx, sy, sw, sh, area = stats[idx]
    return (x1 + sx, y1 + sy, x1 + sx + sw, y1 + sy + sh), float(area)


# =============================================================================
# 6. TILING  (perche' un pennacchio a 8 km e' largo 40 pixel)
# =============================================================================

class RilevatoreATile:
    """
    Avvolge un qualsiasi Rilevatore e lo esegue su tile sovrapposti.

    Il problema: a 5-15 km un pennacchio iniziale occupa 30-60 px su un frame
    1920x1080. Se dai il frame intero a YOLO con imgsz=640, quel pennacchio
    diventa 15 px e sparisce nel resampling: il modello non e' cieco, e' che
    l'informazione non arriva mai ai pesi. Ritagliando la fascia dell'orizzonte
    in tile da 512 px analizzati a piena risoluzione, lo stesso pennacchio
    occupa 60 px sull'input della rete.

    Con 1 frame al minuto puoi permetterti 15-30 inferenze per ciclo anche su
    CPU: hai 60 secondi di budget. E' il modo piu' economico per guadagnare
    sensibilita' senza toccare il modello.
    """

    def __init__(
        self,
        rilevatore: Any,
        lato: int = TILE_LATO,
        sovrapposizione: float = TILE_SOVRAPPOSIZIONE,
        fascia: Tuple[float, float] = FASCIA_ORIZZONTE,
    ) -> None:
        self.rilevatore = rilevatore
        self.nome = f"{getattr(rilevatore, 'nome', 'rilevatore')} a tile"
        self.lato = lato
        self.passo = max(1, int(lato * (1.0 - sovrapposizione)))
        self.fascia = fascia

    def carica(self) -> None:
        if hasattr(self.rilevatore, "carica"):
            self.rilevatore.carica()

    def tile(self, forma) -> List[Tuple[int, int, int, int]]:
        h, w = forma[:2]
        y_alto = int(h * self.fascia[0])
        y_basso = int(h * self.fascia[1])
        riquadri = []
        y = y_alto
        while y < y_basso:
            y2 = min(h, y + self.lato)
            x = 0
            while x < w:
                x2 = min(w, x + self.lato)
                riquadri.append((x, y, x2, y2))
                if x2 >= w:
                    break
                x += self.passo
            if y2 >= y_basso:
                break
            y += self.passo
        return riquadri

    def analizza(self, frame: "np.ndarray") -> Any:
        """
        Ritorna il risultato del tile migliore, con le bbox rimappate.

        `millisecondi` viene rimesso a mano con la somma di TUTTI i tile.
        L'oggetto ritornato e' quello di un tile solo, e portava con se' il
        tempo di quel tile: l'interfaccia mostrava circa un quindicesimo del
        costo vero del fotogramma (0,04 s mostrati contro 0,61 s misurati). Non
        e' un dettaglio estetico -- quel numero e' l'unico modo che ha chi
        installa VESTA per accorgersi che una 4K sta consumando cinque secondi
        per ciclo invece di mezzo.
        """
        migliore, tutti, totale_ms = None, [], 0.0
        for (x1, y1, x2, y2) in self.tile(frame.shape):
            ritaglio = frame[y1:y2, x1:x2]
            if ritaglio.size == 0:
                continue
            esito = self.rilevatore.analizza(ritaglio)
            totale_ms += float(getattr(esito, "millisecondi", 0.0) or 0.0)
            for r in (getattr(esito, "rilevamenti", []) or []):
                if getattr(r, "bbox", None):
                    bx1, by1, bx2, by2 = r.bbox
                    r.bbox = (bx1 + x1, by1 + y1, bx2 + x1, by2 + y1)
                tutti.append(r)
            if migliore is None or getattr(esito, "confidenza", 0.0) > getattr(migliore, "confidenza", 0.0):
                migliore = esito
        if migliore is not None:
            tutti.sort(key=lambda r: float(getattr(r, "confidenza", 0.0) or 0.0), reverse=True)
            try:
                migliore.rilevamenti = tutti
                migliore.millisecondi = totale_ms
            except Exception:
                pass
        return migliore


# =============================================================================
# 7. MASCHERA STATICA E GEOMETRIA
# =============================================================================

class MascheraStatica:
    """
    Zone dell'inquadratura da ignorare sempre: camini, case, strade bianche,
    parcheggi, la sede stessa. Si disegnano una volta e si risparmiano mesi
    di falsi positivi. Poligoni in coordinate normalizzate 0-1, cosi' la
    maschera resta valida anche se cambi risoluzione.
    """

    def __init__(self, poligoni: Optional[Sequence[Sequence[Tuple[float, float]]]] = None) -> None:
        self.poligoni = [list(p) for p in (poligoni or [])]

    def contiene(self, bbox: Tuple[int, int, int, int], forma) -> bool:
        if not self.poligoni:
            return False
        h, w = forma[:2]
        cx = (bbox[0] + bbox[2]) / 2.0 / w
        cy = (bbox[1] + bbox[3]) / 2.0 / h
        punto = (float(cx), float(cy))
        for poligono in self.poligoni:
            contorno = np.array(poligono, dtype=np.float32).reshape(-1, 1, 2)
            if cv2.pointPolygonTest(contorno, punto, False) >= 0:
                return True
        return False


def azimut_da_x(
    x: float,
    larghezza: int,
    fov_gradi: float = FOV_ORIZZONTALE_GRADI,
    azimut_centro: float = AZIMUT_CENTRO_GRADI,
) -> float:
    """
    Direzione bussola della colonna di fumo, da calibrare una volta sola
    puntando due riferimenti noti sull'orizzonte.

    Per la squadra "fumo a 212 gradi dalla sede, circa 6 km" vale dieci volte
    piu' di una foto senza contesto. E con una seconda telecamera in un altro
    punto, l'intersezione dei due azimut ti da' la POSIZIONE dell'incendio --
    e la conferma piu' solida che esista, perche' due telecamere diverse non
    condividono ne' l'ottica ne' gli artefatti.
    """
    frazione = (x / float(max(1, larghezza))) - 0.5
    return (azimut_centro + frazione * fov_gradi) % 360.0


# =============================================================================
# 8. PIPELINE v3.0  --  come si incastra col flusso esistente
# =============================================================================

def _riporta_bbox(bbox, da_larghezza: int, a_larghezza: int):
    """L'inversa di `BufferTemporale._estrai`: dal buffer ridotto al fotogramma.

    Si scala sulla sola larghezza perche' l'andata fa esattamente lo stesso:
    `_estrai` calcola `scala` dal rapporto fra le larghezze e lo applica anche
    alle y. L'inversa e' quindi corretta per costruzione -- non perche'
    `_riduci` mantenga le proporzioni. La differenza conta: se un giorno la
    riduzione smettesse di essere proporzionale, questa funzione resterebbe
    giusta e sarebbe `_estrai` da guardare. Legarla alle proporzioni manda il
    prossimo lettore a controllare il posto sbagliato.

    L'andata e il ritorno arrotondano una volta ciascuno: su 2048 contro 960 lo
    scarto massimo e' di un pixel, e non si accumula perche' la conversione
    avviene una sola volta, su un valore locale.
    """
    if not bbox or not da_larghezza or da_larghezza == a_larghezza:
        return bbox
    k = a_larghezza / float(da_larghezza)
    return tuple(int(round(v * k)) for v in bbox)


class PipelineTemporale:
    """
    Sostituisce i blocchi 03 (burst) e 04 (doppia verifica) del diagramma v2.2.

    Uso dentro il ciclo di VestaCore, una volta al minuto:

        esito = pipeline.passo(istante, frame, risultato_modello_a)
        if esito["allerta"]:
            invia_telegram(...)

    Il frame va passato SEMPRE, anche quando il Modello A non vede niente:
    i negativi sono lo sfondo di riferimento del verificatore.
    """

    def __init__(
        self,
        soglia_modello_a: float = 0.45,
        soglia_verifica: float = 0.55,
        k: int = PERSISTENZA_K,
        n: int = PERSISTENZA_N,
        maschera: Optional[MascheraStatica] = None,
        fov_gradi: float = FOV_ORIZZONTALE_GRADI,
        azimut_centro: float = AZIMUT_CENTRO_GRADI,
        finestra_minuti: int = FINESTRA_MINUTI,
        lato_analisi: int = 960,
    ) -> None:
        self.buffer = BufferTemporale(capienza=finestra_minuti, lato_analisi=lato_analisi)
        self.fov_gradi = fov_gradi
        self.azimut_centro = azimut_centro
        self.filtro = FiltroPersistenza(k=k, n=n)
        self.verificatore = VerificatoreTemporale()
        self.soglia_modello_a = soglia_modello_a
        self.soglia_verifica = soglia_verifica
        self.maschera = maschera or MascheraStatica()

    def passo(self, istante: datetime, frame: "np.ndarray", risultato_a: Any = None) -> Dict[str, Any]:
        campione = self.buffer.aggiungi(istante, frame, risultato_a, self.soglia_modello_a)
        forma = frame.shape

        # zona in lista nera -> registro ma non conta come positivo
        if campione.bbox and self.maschera.contiene(campione.bbox, campione.frame.shape):
            campione.bbox, campione.cella = None, None
            return self._esito("mascherato", campione, forma_piena=forma)

        persistenza = self.filtro.valuta(self.buffer)
        if not persistenza.confermato:
            return self._esito("in_osservazione", campione, forma_piena=forma,
                               persistenza=persistenza)

        temporale = self.verificatore.verifica(self.buffer, roi=persistenza.bbox_unione)
        if temporale.punteggio < self.soglia_verifica:
            return self._esito("scartato_da_B", campione, forma_piena=forma,
                               persistenza=persistenza, temporale=temporale)

        return self._esito("allerta", campione, forma_piena=forma,
                           persistenza=persistenza, temporale=temporale, allerta=True)

    def _esito(self, stato, campione, *, forma_piena, persistenza=None,
               temporale=None, allerta=False) -> Dict[str, Any]:
        """
        L'esito parla nelle coordinate del fotogramma che ci e' stato dato.

        Dentro la pipeline le bbox stanno nello spazio del buffer ridotto
        (`lato_analisi`): li' ci lavorano `cella_di`, la maschera e il filtro
        di persistenza, e li' sono coerenti. Ma fuori di qui la bbox la usa
        solo chi disegna -- l'anteprima e la foto che parte su Telegram -- e
        quella gente ha in mano il fotogramma intero. Restituirgliela nello
        spazio ridotto significa un riquadro rimpicciolito e schiacciato verso
        l'alto a sinistra: con 2048 px di fotogramma e 960 di analisi, al 47%
        della posizione vera, cioe' sul cielo vuoto invece che sul fumo.
        """
        bbox = (persistenza.bbox_unione if persistenza else None) or campione.bbox
        bbox = _riporta_bbox(bbox, campione.frame.shape[1], forma_piena[1])
        larghezza = forma_piena[1]
        azimut = azimut_da_x((bbox[0] + bbox[2]) / 2.0, larghezza,
                             self.fov_gradi, self.azimut_centro) if bbox else None
        return {
            "stato": stato,
            "allerta": allerta,
            "istante": campione.istante,
            "confidenza_a": campione.confidenza,
            "bbox": bbox,
            "azimut": round(azimut, 1) if azimut is not None else None,
            "persistenza": persistenza.descrizione() if persistenza else "n/d",
            "conteggio": persistenza.conteggio if persistenza else 0,
            "verifica_b": temporale.riassunto() if temporale else "n/d",
            "punteggio_b": temporale.punteggio if temporale else 0.0,
            "metriche_b": temporale.metriche if temporale else {},
            "motivo_b": temporale.motivo if temporale else "",
            "minuti_persistenza": persistenza.minuti_dal_primo if persistenza else 0.0,
            "forma": tuple(forma_piena[:2]),
        }


# =============================================================================
# 9. AUTOTEST  --  scene sintetiche per verificare che il filtro discrimini
# =============================================================================

def _scena_base(w: int = 960, h: int = 540, seme: int = 7) -> "np.ndarray":
    """Paesaggio finto: cielo azzurro, crinale verde, un po' di texture."""
    rng = np.random.default_rng(seme)
    img = np.zeros((h, w, 3), np.uint8)
    orizzonte = int(h * 0.55)
    for y in range(orizzonte):                       # cielo con gradiente
        t = y / max(1, orizzonte)
        img[y, :] = (int(200 - 40 * t), int(150 - 30 * t), int(90 - 20 * t))
    for y in range(orizzonte, h):                    # bosco
        t = (y - orizzonte) / max(1, h - orizzonte)
        img[y, :] = (int(40 + 20 * t), int(95 - 30 * t), int(35 + 10 * t))
    rumore = rng.integers(-12, 12, (h, w, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + rumore, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(img, (3, 3), 0)


def _disegna_pennacchio(img, cx: int, base_y: int, raggio: int, altezza: int, opacita: float = 0.55):
    """Colonna grigia ancorata a terra: piu' larga e piu' alta col tempo."""
    velo = img.copy()
    passi = max(3, altezza // 12)
    for i in range(passi):
        t = i / float(passi - 1)
        y = int(base_y - t * altezza)
        r = int(raggio * (0.5 + 1.1 * t))
        dx = int(math.sin(t * 2.2) * raggio * 0.35)
        cv2.circle(velo, (cx + dx, y), r, (168, 168, 170), -1)
    velo = cv2.GaussianBlur(velo, (41, 41), 0)
    return cv2.addWeighted(velo, opacita, img, 1.0 - opacita, 0)


def _disegna_nuvola(img, cx: int, cy: int, raggio: int, opacita: float = 0.5):
    """Massa grigia che trasla: stessa dimensione, non ancorata."""
    velo = img.copy()
    for dx, dy, r in ((0, 0, raggio), (-raggio, 6, int(raggio * 0.7)), (raggio, -4, int(raggio * 0.8))):
        cv2.circle(velo, (cx + dx, cy + dy), r, (175, 175, 178), -1)
    velo = cv2.GaussianBlur(velo, (41, 41), 0)
    return cv2.addWeighted(velo, opacita, img, 1.0 - opacita, 0)


class _RisultatoFinto:
    def __init__(self, conf, bbox):
        self.confidenza = conf
        self.rilevamenti = [type("R", (), {"confidenza": conf, "bbox": bbox, "classe": "smoke"})()] if bbox else []


def _sequenza(tipo: str, minuti: int = 9):
    """Genera (istante, frame, risultato_finto) per tre scenari realistici."""
    t0 = datetime(2026, 8, 30, 14, 0, 0)
    base = _scena_base()
    h, w = base.shape[:2]
    orizzonte = int(h * 0.55)
    for i in range(minuti):
        img = base.copy()
        bbox = None
        if tipo == "incendio":
            if i >= 2:                                  # ignizione al minuto 2
                k = i - 2
                raggio = 9 + 5 * k
                altezza = 26 + 22 * k
                img = _disegna_pennacchio(img, 380, orizzonte + 12, raggio, altezza)
                bbox = (380 - raggio * 2, orizzonte + 12 - altezza, 380 + raggio * 2, orizzonte + 20)
        elif tipo == "nuvola":
            cx = 120 + 62 * i                           # trasla di 62 px al minuto
            img = _disegna_nuvola(img, cx, int(h * 0.30), 42)
            bbox = (cx - 60, int(h * 0.30) - 45, cx + 60, int(h * 0.30) + 45)
        elif tipo == "esposizione":
            delta = 18 if i % 2 else -14                # auto-esposizione ballerina
            img = np.clip(img.astype(np.int16) + delta, 0, 255).astype(np.uint8)
            bbox = (300, orizzonte - 40, 460, orizzonte + 20) if i % 3 == 0 else None
        conf = 0.72 if bbox else 0.11
        yield t0 + timedelta(minutes=i), img, _RisultatoFinto(conf, bbox)


def autotest(verboso: bool = True) -> int:
    attesi = {"incendio": True, "nuvola": False, "esposizione": False}
    esiti = {}
    for tipo in ("incendio", "nuvola", "esposizione"):
        pipeline = PipelineTemporale()
        allertato, righe = False, []
        for istante, frame, risultato in _sequenza(tipo):
            e = pipeline.passo(istante, frame, risultato)
            righe.append(
                f"  {istante:%H:%M}  {e['stato']:<16} A={e['confidenza_a']:.2f} "
                f"pers={e['conteggio']} B={e['punteggio_b']:.2f} az={e['azimut']}"
            )
            allertato = allertato or e["allerta"]
        esiti[tipo] = allertato
        if verboso:
            atteso = "ALLERTA" if attesi[tipo] else "SILENZIO"
            reale = "ALLERTA" if allertato else "SILENZIO"
            segno = "OK " if allertato == attesi[tipo] else "KO "
            print(f"\n[{segno}] scenario '{tipo}'  atteso={atteso}  ottenuto={reale}")
            print("\n".join(righe))
    falliti = [t for t, v in esiti.items() if v != attesi[t]]
    print("\n" + "=" * 62)
    if falliti:
        print("AUTOTEST FALLITO su:", ", ".join(falliti))
        return 1
    print("AUTOTEST SUPERATO: allerta sul fumo, silenzio su nuvola ed esposizione.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analisi temporale Project VESTA")
    parser.add_argument("--autotest", action="store_true", help="esegue gli scenari sintetici")
    args = parser.parse_args()
    if args.autotest:
        sys.exit(autotest())
    parser.print_help()
