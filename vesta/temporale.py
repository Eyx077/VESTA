# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import math
import sys
from collections import deque
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Deque, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


FINESTRA_MINUTI = 12
PERSISTENZA_K = 3
PERSISTENZA_N = 10
SCADENZA_VERIFICA = 5
GRIGLIA_COLONNE = 16
GRIGLIA_RIGHE = 9
RAGGIO_CELLE = 1

RITARDO_RIFERIMENTO = 4
SOGLIA_DESATURAZIONE = 12
SOGLIA_LUMINANZA = 8
# a 5 px l'apertura cancella il fumo lontano, largo pochi pixel (docs/MISURE.md)
APERTURA_MASCHERA = 3
# la verifica riconosce il fumo dal calo di saturazione: su un'immagine
# monocromatica la maschera resta sempre vuota
SATURAZIONE_MINIMA_COLORE = 8.0
# sotto questa luminosità media allerte_sospese_al_buio sospende le allerte
# (misure di Montalbano in docs/MISURE.md)
LUMINOSITA_BUIO = 45.0
AREA_MINIMA_FRAZIONE = 0.004
# criterio della luminosità, in prova: si registra nello storico e non genera
# allerte. Una soglia di un'unità diversa ne annulla l'effetto (docs/MISURE.md)
SOGLIA_LUMINOSITA_LOCALE = 3.0
CAMPIONI_LUMINOSITA_LOCALE = 6
SOVRAPPOSIZIONE_IMMOBILE = 0.92
VARIANZA_LAPLACIANO_RIFERIMENTO = 180.0
PESI_VERIFICA = {
    "crescita": 0.28,
    "ancoraggio": 0.26,
    "salita": 0.14,
    "morbidezza": 0.12,
    "specificita": 0.20,
}

LATO_TASSELLO = 640
SOVRAPPOSIZIONE_TASSELLI = 0.25
BANDA_ORIZZONTE = (0.25, 0.85)

CAMPO_VISIVO_GRADI = 60.0
AZIMUT_CENTRO_GRADI = 0.0


@dataclass
class Campione:
    istante: datetime
    frame: "np.ndarray"
    confidenza: float = 0.0
    bbox: Optional[Tuple[int, int, int, int]] = None
    cella: Optional[Tuple[int, int]] = None
    etichetta: str = ""
    # tutti i riquadri sopra soglia, dal più sicuro: fermarsi al primo lascia che
    # un falso positivo fisso nasconda il fumo altrove
    candidati: List[Tuple[float, Tuple[int, int, int, int], str]] = field(default_factory=list)

    @property
    def positivo(self) -> bool:
        return self.bbox is not None


@dataclass
class EsitoPersistenza:
    confermato: bool
    conteggio: int
    richiesti: int
    cella: Optional[Tuple[int, int]]
    bbox_unione: Optional[Tuple[int, int, int, int]]
    minuti_dal_primo: float
    istanti: List[datetime] = field(default_factory=list)
    immobile: bool = False
    ultima_confidenza: float = 0.0

    def descrizione(self) -> str:
        if self.cella is None:
            return f"nessuna zona persistente ({self.conteggio}/{self.richiesti})"
        return (
            f"zona {self.cella} -> {self.conteggio}/{self.richiesti} rilevamenti "
            f"in {self.minuti_dal_primo:.0f} min"
        )


@dataclass
class EsitoVerifica:
    punteggio: float
    metriche: Dict[str, Any]
    motivo: str = ""
    area_frazione: float = 0.0
    statico: bool = False

    @property
    def confidenza(self) -> float:
        return self.punteggio

    def riassunto(self) -> str:
        parti = " ".join(f"{k}={v:.2f}" for k, v in self.metriche.items()
                         if not isinstance(v, bool))
        return f"punteggio={self.punteggio:.3f} [{parti}]"


class BufferTemporale:
    def __init__(self, capacita: int = FINESTRA_MINUTI, larghezza_analisi: int = 960) -> None:
        self.capacita = capacita
        self.larghezza_analisi = larghezza_analisi
        self._campioni: Deque[Campione] = deque(maxlen=capacita)


    def aggiungi(
        self,
        istante: datetime,
        frame: "np.ndarray",
        risultato: Any = None,
        soglia_minima: float = 0.0,
    ) -> Campione:
        piccolo = self._riduci(frame)
        conf = float(getattr(risultato, "confidenza", 0.0) or 0.0)
        candidati = [c for c in self._estrai(risultato, frame.shape, piccolo.shape)
                     if c[0] >= soglia_minima]
        campione = Campione(istante=istante, frame=piccolo, confidenza=conf)
        self.scegli(campione, candidati)
        self._campioni.append(campione)
        return campione

    def scegli(self, campione: Campione, candidati) -> None:
        campione.candidati = candidati
        campione.bbox = candidati[0][1] if candidati else None
        campione.cella = self.cella_di(campione.bbox, campione.frame.shape) if campione.bbox else None
        campione.etichetta = candidati[0][2] if candidati else ""

    def _riduci(self, frame: "np.ndarray") -> "np.ndarray":
        h, w = frame.shape[:2]
        if w <= self.larghezza_analisi:
            return frame.copy()
        scala = self.larghezza_analisi / float(w)
        return cv2.resize(frame, (self.larghezza_analisi, max(1, int(round(h * scala)))))

    @staticmethod
    def _estrai(risultato: Any, forma_orig, forma_ridotta) -> List[Tuple[float, Tuple[int, int, int, int], str]]:
        scala = forma_ridotta[1] / float(forma_orig[1])
        candidati = []
        for r in (getattr(risultato, "rilevamenti", []) or []):
            bbox = getattr(r, "bbox", None)
            if bbox is None:
                continue
            candidati.append((float(getattr(r, "confidenza", 0.0) or 0.0),
                              tuple(int(round(v * scala)) for v in bbox),
                              str(getattr(r, "classe", "") or "")))
        return sorted(candidati, key=lambda c: c[0], reverse=True)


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
        return [
            c for c in self.in_finestra(minuti)
            if c.cella is not None and _celle_vicine(c.cella, cella, RAGGIO_CELLE)
        ]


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


def _sovrapposizione(a, b) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    dentro = max(0, x2 - x1) * max(0, y2 - y1)
    unione = ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - dentro)
    return dentro / float(unione) if unione > 0 else 0.0


# il fumo cambia forma a ogni fotogramma: un riquadro uguale dopo K minuti è un
# oggetto fermo, che la persistenza da sola confermerebbe
def _immobile(riquadri: Sequence[Tuple[int, int, int, int]]) -> bool:
    riquadri = [r for r in riquadri if r]
    if len(riquadri) < 3:
        return False
    return all(_sovrapposizione(riquadri[0], r) >= SOVRAPPOSIZIONE_IMMOBILE
               for r in riquadri[1:])


class FiltroPersistenza:
    def __init__(self, k: int = PERSISTENZA_K, n: int = PERSISTENZA_N, raggio: int = RAGGIO_CELLE) -> None:
        self.k = k
        self.n = n
        self.raggio = raggio

    def valuta(self, buffer: BufferTemporale) -> EsitoPersistenza:
        return self.valuta_zone(buffer)[0]

    def valuta_zone(self, buffer: BufferTemporale) -> List[EsitoPersistenza]:
        """Un esito per zona: prima quelle confermate e non ferme, poi le più frequenti."""
        gruppi: List[List[Tuple[datetime, float, Tuple[int, int, int, int], Tuple[int, int]]]] = []
        for c in buffer.in_finestra(self.n):
            for conf, bbox, _ in c.candidati:
                cella = buffer.cella_di(bbox, c.frame.shape)
                for g in gruppi:
                    # un riquadro per fotogramma: il secondo nella stessa zona apre
                    # un'altra zona, e così il fumo accanto a un oggetto fermo conta
                    if g[-1][0] != c.istante and _celle_vicine(cella, g[0][3], self.raggio):
                        g.append((c.istante, conf, bbox, cella))
                        break
                else:
                    gruppi.append([(c.istante, conf, bbox, cella)])

        if not gruppi:
            return [EsitoPersistenza(False, 0, self.k, None, None, 0.0)]

        esiti = []
        for g in gruppi:
            istanti = [m[0] for m in g]
            riquadri = [m[2] for m in g]
            esiti.append(EsitoPersistenza(
                immobile=len(g) >= self.k and _immobile(riquadri),
                confermato=len(g) >= self.k,
                conteggio=len(g),
                richiesti=self.k,
                cella=g[0][3],
                bbox_unione=_unione_bbox(riquadri),
                minuti_dal_primo=(istanti[-1] - istanti[0]).total_seconds() / 60.0,
                istanti=istanti,
                ultima_confidenza=g[-1][1],
            ))
        return sorted(esiti, key=lambda e: (not (e.confermato and not e.immobile), -e.conteggio))


def _unione_bbox(boxes: Sequence[Tuple[int, int, int, int]]) -> Optional[Tuple[int, int, int, int]]:
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    x1 = min(b[0] for b in boxes); y1 = min(b[1] for b in boxes)
    x2 = max(b[2] for b in boxes); y2 = max(b[3] for b in boxes)
    return (x1, y1, x2, y2)


class VerificatoreTemporale:
    nome = "Verifica temporale"

    def __init__(self, pesi: Optional[Dict[str, float]] = None) -> None:
        self.pesi = dict(pesi or PESI_VERIFICA)

    def carica(self) -> None:
        pass


    def verifica(
        self,
        buffer: BufferTemporale,
        roi: Optional[Tuple[int, int, int, int]] = None,
        ritardo: int = RITARDO_RIFERIMENTO,
    ) -> EsitoVerifica:
        attuale = buffer.ultimo
        if attuale is None:
            return EsitoVerifica(0.0, {}, "buffer vuoto")

        storia = [c for c in buffer.campioni()][-(ritardo + 1):]
        if len(storia) < 3:
            return EsitoVerifica(0.0, {}, f"storico insufficiente ({len(storia)} fotogrammi, ne servono 3)")

        riferimento = storia[0]
        roi = roi or attuale.bbox
        h, w = attuale.frame.shape[:2]
        roi = _espandi_roi(roi, w, h, fattore=1.6) if roi else (0, 0, w, h)

        maschere = [
            self._maschera_variazione(c.frame, riferimento.frame)
            for c in storia[1:]
        ]
        if not maschere:
            return EsitoVerifica(0.0, {}, "nessuna maschera calcolabile")

        aree, riquadri = [], []
        for m in maschere:
            box, area = _componente_principale(m, roi)
            riquadri.append(box)
            aree.append(area)

        area_roi = float(max(1, (roi[2] - roi[0]) * (roi[3] - roi[1])))
        frazione = aree[-1] / area_roi
        if frazione < AREA_MINIMA_FRAZIONE:
            return EsitoVerifica(
                0.0, {"area": frazione}, "variazione troppo piccola: rumore",
                frazione, statico=True
            )

        metriche = {
            "crescita": self._crescita(aree),
            "ancoraggio": self._ancoraggio(riquadri, roi),
            "salita": self._salita(riquadri, roi),
            "morbidezza": self._morbidezza(attuale.frame, maschere[-1], roi),
            "specificita": self._specificita(maschere[-1], roi),
        }
        punteggio = sum(self.pesi.get(k, 0.0) * v for k, v in metriche.items())
        return EsitoVerifica(
            punteggio=round(float(punteggio), 4),
            metriche={k: round(float(v), 3) for k, v in metriche.items()},
            motivo="",
            area_frazione=frazione,
        )


    @staticmethod
    def _maschera_variazione(frame: "np.ndarray", riferimento: "np.ndarray") -> "np.ndarray":
        if frame.shape != riferimento.shape:
            riferimento = cv2.resize(riferimento, (frame.shape[1], frame.shape[0]))
        a = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV).astype(np.int16)
        b = cv2.cvtColor(cv2.GaussianBlur(riferimento, (5, 5), 0), cv2.COLOR_BGR2HSV).astype(np.int16)

        calo_saturazione = b[:, :, 1] - a[:, :, 1]
        variazione_luce = np.abs(a[:, :, 2] - b[:, :, 2])

        maschera = ((calo_saturazione > SOGLIA_DESATURAZIONE) &
                    (variazione_luce > SOGLIA_LUMINANZA)).astype(np.uint8) * 255
        apertura = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (APERTURA_MASCHERA, APERTURA_MASCHERA))
        maschera = cv2.morphologyEx(maschera, cv2.MORPH_OPEN, apertura)
        nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        maschera = cv2.morphologyEx(maschera, cv2.MORPH_CLOSE, nucleo, iterations=2)
        return maschera


    @staticmethod
    def _crescita(aree: Sequence[float]) -> float:
        if len(aree) < 2 or aree[-1] <= 0:
            return 0.0
        meta = max(1, len(aree) // 2)
        prima = float(np.mean(aree[:meta])) + 1.0
        dopo = float(np.mean(aree[meta:])) + 1.0
        rapporto = dopo / prima
        return float(np.clip((rapporto - 1.0), 0.0, 1.0))

    @staticmethod
    def _ancoraggio(riquadri: Sequence[Optional[Tuple[int, int, int, int]]], roi) -> float:
        validi = [b for b in riquadri if b]
        if len(validi) < 2:
            return 0.0
        larghezza = max(1.0, float(roi[2] - roi[0]))
        altezza = max(1.0, float(roi[3] - roi[1]))
        basi = [b[3] for b in validi]
        centri = [(b[0] + b[2]) / 2.0 for b in validi]
        deriva_base = (max(basi) - min(basi)) / altezza
        deriva_oriz = (max(centri) - min(centri)) / larghezza
        p_base = 1.0 - np.clip(deriva_base / 0.20, 0.0, 1.0)
        p_oriz = 1.0 - np.clip(deriva_oriz / 0.25, 0.0, 1.0)
        return float(min(p_base, p_oriz))

    @staticmethod
    def _salita(riquadri: Sequence[Optional[Tuple[int, int, int, int]]], roi) -> float:
        validi = [b for b in riquadri if b]
        if len(validi) < 2:
            return 0.0
        altezza = max(1.0, float(roi[3] - roi[1]))
        salita = (validi[0][1] - validi[-1][1]) / altezza
        return float(np.clip(salita / 0.15, 0.0, 1.0))

    @staticmethod
    def _morbidezza(frame: "np.ndarray", maschera: "np.ndarray", roi) -> float:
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
        return float(np.clip(1.0 - varianza / VARIANZA_LAPLACIANO_RIFERIMENTO, 0.0, 1.0))

    @staticmethod
    def _specificita(maschera: "np.ndarray", roi) -> float:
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


def immagine_monocromatica(frame: "np.ndarray") -> bool:
    campione = np.ascontiguousarray(frame[::8, ::8])
    if campione.size == 0 or campione.ndim != 3:
        return True
    saturazione = cv2.cvtColor(campione, cv2.COLOR_BGR2HSV)[:, :, 1]
    return float(saturazione.mean()) < SATURAZIONE_MINIMA_COLORE


def _espandi_roi(roi, w: int, h: int, fattore: float = 1.5) -> Tuple[int, int, int, int]:
    x1, y1, x2, y2 = roi
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    lw = (x2 - x1) * fattore / 2.0
    lh = (y2 - y1) * fattore / 2.0
    return (
        int(max(0, cx - lw)), int(max(0, cy - lh)),
        int(min(w, cx + lw)), int(min(h, cy + lh)),
    )


def variazione_luminosita_locale(attuale: "np.ndarray", riferimento: "np.ndarray",
                                  roi) -> Optional[float]:
    h, w = attuale.shape[:2]
    zona = _espandi_roi(roi, w, h, fattore=1.6)
    x1, y1, x2, y2 = zona
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    lw, lh = x2 - x1, y2 - y1
    ex1, ey1, ex2, ey2 = max(0, x1 - lw), max(0, y1 - lh), min(w, x2 + lw), min(h, y2 + lh)
    anello = np.ones((ey2 - ey1, ex2 - ex1), bool)
    anello[y1 - ey1:y2 - ey1, x1 - ex1:x2 - ex1] = False

    def grigio(frame, x1, y1, x2, y2):
        return cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY).astype(np.float32)

    dentro = float(grigio(attuale, *zona).mean() - grigio(riferimento, *zona).mean())
    a_fuori = grigio(attuale, ex1, ey1, ex2, ey2)[anello]
    if not a_fuori.size:
        return dentro
    r_fuori = grigio(riferimento, ex1, ey1, ex2, ey2)[anello]
    # la differenza con i dintorni toglie una nuvola o il sole che cambiano
    # l'intera scena
    return dentro - float(a_fuori.mean() - r_fuori.mean())


def _componente_principale(maschera: "np.ndarray", roi) -> Tuple[Optional[Tuple[int, int, int, int]], float]:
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


class RilevatoreATasselli:
    def __init__(
        self,
        rilevatore: Any,
        lato: int = LATO_TASSELLO,
        sovrapposizione: float = SOVRAPPOSIZIONE_TASSELLI,
        banda: Tuple[float, float] = BANDA_ORIZZONTE,
    ) -> None:
        self.rilevatore = rilevatore
        self.nome = f"{getattr(rilevatore, 'nome', 'rilevatore')}, analisi a tasselli"
        self.simulato = bool(getattr(rilevatore, "simulato", False))
        self.lato = lato
        self.passo = max(1, int(lato * (1.0 - sovrapposizione)))
        self.banda = banda

    def carica(self) -> None:
        if hasattr(self.rilevatore, "carica"):
            self.rilevatore.carica()

    def tasselli(self, forma) -> List[Tuple[int, int, int, int]]:
        h, w = forma[:2]
        y_alto = int(h * self.banda[0])
        y_basso = int(h * self.banda[1])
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
        migliore, tutti, totale_ms = None, [], 0.0
        for (x1, y1, x2, y2) in self.tasselli(frame.shape):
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


class ZoneEscluse:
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
    campo_visivo_gradi: float = CAMPO_VISIVO_GRADI,
    azimut_centro: float = AZIMUT_CENTRO_GRADI,
) -> float:
    frazione = (x / float(max(1, larghezza))) - 0.5
    return (azimut_centro + frazione * campo_visivo_gradi) % 360.0


def _scala_bbox(bbox, da_larghezza: int, a_larghezza: int):
    if not bbox or not da_larghezza or da_larghezza == a_larghezza:
        return bbox
    k = a_larghezza / float(da_larghezza)
    return tuple(int(round(v * k)) for v in bbox)


class PipelineTemporale:
    def __init__(
        self,
        soglia_rilevamento: float = 0.45,
        soglia_verifica: float = 0.55,
        k: int = PERSISTENZA_K,
        n: int = PERSISTENZA_N,
        zone_escluse: Optional[ZoneEscluse] = None,
        campo_visivo_gradi: float = CAMPO_VISIVO_GRADI,
        azimut_centro: float = AZIMUT_CENTRO_GRADI,
        finestra_minuti: int = FINESTRA_MINUTI,
        larghezza_analisi: int = 960,
        scadenza_verifica: int = SCADENZA_VERIFICA,
        modo_verifica: str = "richiesta",
        sospendi_al_buio: bool = False,
    ) -> None:
        self.buffer = BufferTemporale(capacita=finestra_minuti, larghezza_analisi=larghezza_analisi)
        self.campo_visivo_gradi = campo_visivo_gradi
        self.azimut_centro = azimut_centro
        self.filtro = FiltroPersistenza(k=k, n=n)
        self.verificatore = VerificatoreTemporale()
        self.soglia_rilevamento = soglia_rilevamento
        self.soglia_verifica = soglia_verifica
        self.scadenza_verifica = scadenza_verifica
        self.modo_verifica = modo_verifica
        self._conferme_consecutive = 0
        self._conferme_criterio_luminosita = 0
        self._allerta_criterio_precedente = False
        self.zone_escluse = zone_escluse or ZoneEscluse()
        self.monocromatica = False
        self.sospendi_al_buio = sospendi_al_buio
        self.al_buio = False

    def elabora(self, istante: datetime, frame: "np.ndarray", risultato_rilevatore: Any = None) -> Dict[str, Any]:
        campione = self.buffer.aggiungi(istante, frame, risultato_rilevatore, self.soglia_rilevamento)
        self.al_buio = float(np.mean(campione.frame)) < LUMINOSITA_BUIO
        esito = self._decidi(campione, frame)
        metriche = esito["metriche_verifica"]
        criterio = bool(metriche.get("allerta_criterio_luminosita"))
        if criterio:
            # gli episodi e non i minuti: senza la pausa dopo l'allerta, il
            # criterio resta vero per tutti i minuti seguenti
            metriche["inizio_allerta_criterio_luminosita"] = not self._allerta_criterio_precedente
        self._allerta_criterio_precedente = criterio
        # l'analisi prosegue e lo storico registra la conferma: si sospende solo
        # la notifica. Senza verifica temporale, di notte il rilevatore vede
        # soprattutto luci ferme che _immobile() non riconosce sotto i 30 pixel
        if esito["allerta"] and esito["allerte_sospese_al_buio"]:
            esito["stato"] = "allerta_sospesa_buio"
            esito["allerta"] = False
        return esito

    def _decidi(self, campione: Campione, frame: "np.ndarray") -> Dict[str, Any]:
        self.monocromatica = immagine_monocromatica(campione.frame)
        forma = frame.shape

        if campione.candidati:
            fuori = [c for c in campione.candidati
                     if not self.zone_escluse.contiene(c[1], campione.frame.shape)]
            if len(fuori) < len(campione.candidati):
                self.buffer.scegli(campione, fuori)
                if not fuori:
                    self._conferme_consecutive = 0
                    self._conferme_criterio_luminosita = 0
                    return self._esito("zona_esclusa", campione, forma_piena=forma)
                campione.confidenza = fuori[0][0]

        zone = self.filtro.valuta_zone(self.buffer)
        persistenza = zone[0]
        if persistenza.immobile:
            self._conferme_consecutive = 0
            self._conferme_criterio_luminosita = 0
            return self._esito("oggetto_fermo", campione, forma_piena=forma,
                               persistenza=persistenza)
        if not persistenza.confermato:
            self._conferme_consecutive = 0
            self._conferme_criterio_luminosita = 0
            return self._esito("in_osservazione", campione, forma_piena=forma,
                               persistenza=persistenza)

        self._conferme_consecutive += 1
        self._conferme_criterio_luminosita += 1
        # senza verifica restano il filtro K di N e lo scarto dell'oggetto fermo:
        # è la configurazione per una telecamera dove la verifica non misura
        # niente, e chi la sceglie accetta i falsi allarmi che tratteneva
        if self.modo_verifica == "disattivata":
            return self._esito("allerta_senza_verifica", campione, forma_piena=forma,
                               persistenza=persistenza, allerta=True)

        # la zona più frequente può essere respinta dalla verifica mentre il fumo
        # è in un'altra
        verificate = [(p, self.verificatore.verifica(self.buffer, roi=p.bbox_unione))
                      for p in zone if p.confermato and not p.immobile]
        persistenza, temporale = (
            next((v for v in verificate if v[1].punteggio >= self.soglia_verifica), None)
            or next((v for v in verificate if not v[1].statico), verificate[0]))
        if temporale.punteggio >= self.soglia_verifica:
            return self._esito("allerta", campione, forma_piena=forma,
                               persistenza=persistenza, temporale=temporale,
                               allerta=True, verifica_concorde=True)

        # `statico` è un esito negativo, non un'incertezza: è l'unica difesa
        # contro un falso positivo fermo, quindi la scadenza non lo supera
        if temporale.statico and self.modo_verifica != "scadenza_anche_statico":
            self._conferme_consecutive = 0
            variazione = self._variazione_luminosita(persistenza.bbox_unione or campione.bbox)
            if variazione is None or abs(variazione) < SOGLIA_LUMINOSITA_LOCALE:
                self._conferme_criterio_luminosita = 0
            return self._esito("scartato_verifica", campione, forma_piena=forma,
                               persistenza=persistenza,
                               temporale=self._con_criterio_luminosita(temporale, variazione))

        # il fumo non deve attendere la conferma della verifica: dopo tanti cicli
        # di persistenza confermata di fila, la verifica può solo aver ritardato
        # l'allerta
        if self.scadenza_verifica and self._conferme_consecutive >= self.scadenza_verifica:
            return self._esito("allerta_per_scadenza", campione, forma_piena=forma,
                               persistenza=persistenza, temporale=temporale, allerta=True)

        return self._esito("scartato_verifica", campione, forma_piena=forma,
                           persistenza=persistenza,
                           temporale=self._con_criterio_luminosita(temporale, None))

    def _variazione_luminosita(self, roi) -> Optional[float]:
        campioni = self.buffer.campioni()
        if (not roi or len(campioni) < CAMPIONI_LUMINOSITA_LOCALE
                or self.monocromatica or self.al_buio):
            return None
        variazione = variazione_luminosita_locale(campioni[-1].frame, campioni[0].frame, roi)
        return None if variazione is None else round(variazione, 2)

    def _con_criterio_luminosita(self, temporale: EsitoVerifica,
                                 variazione: Optional[float]) -> EsitoVerifica:
        metriche = dict(temporale.metriche)
        if variazione is not None:
            metriche["variazione_luminosita"] = variazione
        metriche["allerta_criterio_luminosita"] = bool(
            self.scadenza_verifica
            and self._conferme_criterio_luminosita >= self.scadenza_verifica)
        return replace(temporale, metriche=metriche)

    def _esito(self, stato, campione, *, forma_piena, persistenza=None,
               temporale=None, allerta=False, verifica_concorde=False) -> Dict[str, Any]:
        bbox = (persistenza.bbox_unione if persistenza else None) or campione.bbox
        confidenza = campione.confidenza
        # con più riquadri la confidenza è quella della zona segnalata, non del
        # più sicuro del fotogramma
        if persistenza and campione.candidati:
            confidenza = persistenza.ultima_confidenza
        bbox = _scala_bbox(bbox, campione.frame.shape[1], forma_piena[1])
        larghezza = forma_piena[1]
        azimut = azimut_da_x((bbox[0] + bbox[2]) / 2.0, larghezza,
                             self.campo_visivo_gradi, self.azimut_centro) if bbox else None
        # i due bordi del riquadro: è il settore che VESTA sa davvero, il
        # centro da solo si legge come una precisione che non c'è
        settore = [round(azimut_da_x(x, larghezza, self.campo_visivo_gradi,
                                     self.azimut_centro), 1)
                   for x in (bbox[0], bbox[2])] if bbox else None
        return {
            "stato": stato,
            "allerta": allerta,
            "istante": campione.istante,
            "confidenza_rilevatore": confidenza,
            "bbox": bbox,
            "azimut": round(azimut, 1) if azimut is not None else None,
            "azimut_min": settore[0] if settore else None,
            "azimut_max": settore[1] if settore else None,
            "persistenza": persistenza.descrizione() if persistenza else "n/d",
            "conteggio": persistenza.conteggio if persistenza else 0,
            "verifica": temporale.riassunto() if temporale else "n/d",
            "punteggio_verifica": temporale.punteggio if temporale else 0.0,
            "metriche_verifica": temporale.metriche if temporale else {},
            "motivo_verifica": temporale.motivo if temporale else "",
            "verifica_concorde": verifica_concorde,
            "conferme_consecutive": self._conferme_consecutive,
            "monocromatica": self.monocromatica,
            "allerte_sospese_al_buio": self.sospendi_al_buio and self.al_buio,
            "minuti_persistenza": persistenza.minuti_dal_primo if persistenza else 0.0,
            "forma": tuple(forma_piena[:2]),
        }


def _scena_sintetica(w: int = 960, h: int = 540, seme: int = 7) -> "np.ndarray":
    rng = np.random.default_rng(seme)
    img = np.zeros((h, w, 3), np.uint8)
    orizzonte = int(h * 0.55)
    for y in range(orizzonte):
        t = y / max(1, orizzonte)
        img[y, :] = (int(200 - 40 * t), int(150 - 30 * t), int(90 - 20 * t))
    for y in range(orizzonte, h):
        t = (y - orizzonte) / max(1, h - orizzonte)
        img[y, :] = (int(40 + 20 * t), int(95 - 30 * t), int(35 + 10 * t))
    rumore = rng.integers(-12, 12, (h, w, 3), dtype=np.int16)
    img = np.clip(img.astype(np.int16) + rumore, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(img, (3, 3), 0)


def _disegna_pennacchio(img, cx: int, base_y: int, raggio: int, altezza: int, opacita: float = 0.55):
    strato = img.copy()
    passi = max(3, altezza // 12)
    for i in range(passi):
        t = i / float(passi - 1)
        y = int(base_y - t * altezza)
        r = int(raggio * (0.5 + 1.1 * t))
        dx = int(math.sin(t * 2.2) * raggio * 0.35)
        cv2.circle(strato, (cx + dx, y), r, (168, 168, 170), -1)
    strato = cv2.GaussianBlur(strato, (41, 41), 0)
    return cv2.addWeighted(strato, opacita, img, 1.0 - opacita, 0)


def _disegna_nuvola(img, cx: int, cy: int, raggio: int, opacita: float = 0.5):
    strato = img.copy()
    for dx, dy, r in ((0, 0, raggio), (-raggio, 6, int(raggio * 0.7)), (raggio, -4, int(raggio * 0.8))):
        cv2.circle(strato, (cx + dx, cy + dy), r, (175, 175, 178), -1)
    strato = cv2.GaussianBlur(strato, (41, 41), 0)
    return cv2.addWeighted(strato, opacita, img, 1.0 - opacita, 0)


class _RisultatoSimulato:
    def __init__(self, conf, bbox):
        self.confidenza = conf
        self.rilevamenti = [type("R", (), {"confidenza": conf, "bbox": bbox, "classe": "smoke"})()] if bbox else []


def _sequenza_sintetica(tipo: str, minuti: int = 9):
    t0 = datetime(2026, 8, 30, 14, 0, 0)
    base = _scena_sintetica()
    h, w = base.shape[:2]
    orizzonte = int(h * 0.55)
    for i in range(minuti):
        img = base.copy()
        bbox = None
        if tipo == "incendio":
            if i >= 2:
                k = i - 2
                raggio = 9 + 5 * k
                altezza = 26 + 22 * k
                img = _disegna_pennacchio(img, 380, orizzonte + 12, raggio, altezza)
                bbox = (380 - raggio * 2, orizzonte + 12 - altezza, 380 + raggio * 2, orizzonte + 20)
        elif tipo == "nuvola":
            cx = 120 + 62 * i
            img = _disegna_nuvola(img, cx, int(h * 0.30), 42)
            bbox = (cx - 60, int(h * 0.30) - 45, cx + 60, int(h * 0.30) + 45)
        elif tipo == "esposizione":
            delta = 18 if i % 2 else -14
            img = np.clip(img.astype(np.int16) + delta, 0, 255).astype(np.uint8)
            bbox = (300, orizzonte - 40, 460, orizzonte + 20) if i % 3 == 0 else None
        conf = 0.72 if bbox else 0.11
        yield t0 + timedelta(minutes=i), img, _RisultatoSimulato(conf, bbox)


def autotest(verboso: bool = True) -> int:
    attesi = {"incendio": True, "nuvola": False, "esposizione": False}
    esiti = {}
    for tipo in ("incendio", "nuvola", "esposizione"):
        pipeline = PipelineTemporale()
        allertato, righe = False, []
        for istante, frame, risultato in _sequenza_sintetica(tipo):
            e = pipeline.elabora(istante, frame, risultato)
            righe.append(
                f"  {istante:%H:%M}  {e['stato']:<16} ril={e['confidenza_rilevatore']:.2f} "
                f"pers={e['conteggio']} ver={e['punteggio_verifica']:.2f} az={e['azimut']}"
            )
            allertato = allertato or e["allerta"]
        esiti[tipo] = allertato
        if verboso:
            atteso = "ALLERTA" if attesi[tipo] else "SILENZIO"
            reale = "ALLERTA" if allertato else "SILENZIO"
            verdetto = "OK " if allertato == attesi[tipo] else "KO "
            print(f"\n[{verdetto}] scenario '{tipo}'  atteso={atteso}  ottenuto={reale}")
            print("\n".join(righe))
    falliti = [t for t, v in esiti.items() if v != attesi[t]]
    print("\n" + "=" * 62)
    if falliti:
        print("AUTOTEST NON SUPERATO:", ", ".join(falliti))
        return 1
    print("AUTOTEST SUPERATO: allerta sul fumo, silenzio su nuvola ed esposizione.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Autotest dell'analisi temporale di VESTA")
    parser.add_argument("--autotest", action="store_true", help="esegue gli scenari sintetici")
    args = parser.parse_args()
    if args.autotest:
        sys.exit(autotest())
    parser.print_help()
