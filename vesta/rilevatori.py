# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import tarfile
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np


@dataclass
class Rilevamento:
    classe: str
    confidenza: float
    bbox: Optional[Tuple[int, int, int, int]] = None


@dataclass
class RisultatoInferenza:
    modello: str
    confidenza: float = 0.0
    rilevamenti: List[Rilevamento] = field(default_factory=list)
    millisecondi: float = 0.0
    errore: Optional[str] = None


class Rilevatore:
    nome: str = "rilevatore"
    pronto: bool = False
    simulato: bool = False

    def carica(self) -> None:
        raise NotImplementedError

    def analizza(self, frame: "np.ndarray") -> RisultatoInferenza:
        raise NotImplementedError

    def chiudi(self) -> None:
        pass


def letterbox(frame: "np.ndarray", lato: int) -> Tuple["np.ndarray", float, int, int]:
    h, w = frame.shape[:2]
    scala = min(lato / w, lato / h)
    nw, nh = max(1, int(round(w * scala))), max(1, int(round(h * scala)))
    ridotta = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
    tela = np.full((lato, lato, 3), 114, dtype=np.uint8)
    dx, dy = (lato - nw) // 2, (lato - nh) // 2
    tela[dy:dy + nh, dx:dx + nw] = ridotta
    return tela, scala, dx, dy


def decodifica_yolo(
    uscita: "np.ndarray",
    scala: float,
    dx: int,
    dy: int,
    forma_originale: Tuple[int, int],
    soglia_confidenza: float,
    soglia_iou: float,
    nomi_classi: Optional[Dict[int, str]] = None,
) -> List[Rilevamento]:
    a = np.asarray(uscita)
    if a.ndim == 3:
        a = a[0]
    if a.ndim != 2:
        return []
    if a.shape[0] < a.shape[1]:
        a = a.T
    if a.shape[1] < 5:
        return []

    riquadri = a[:, :4]
    punteggi = a[:, 4:]
    classi = np.argmax(punteggi, axis=1)
    confidenze = punteggi[np.arange(punteggi.shape[0]), classi]

    tieni = confidenze >= soglia_confidenza
    if not np.any(tieni):
        return []
    riquadri, classi, confidenze = riquadri[tieni], classi[tieni], confidenze[tieni]

    cx, cy, w, h = riquadri[:, 0], riquadri[:, 1], riquadri[:, 2], riquadri[:, 3]
    x1 = cx - w / 2.0
    y1 = cy - h / 2.0

    caselle = np.stack([x1, y1, w, h], axis=1).astype(np.float32)
    indici = cv2.dnn.NMSBoxes(
        caselle.tolist(), confidenze.astype(np.float32).tolist(),
        score_threshold=float(soglia_confidenza), nms_threshold=float(soglia_iou),
    )
    if indici is None or len(indici) == 0:
        return []
    indici = np.array(indici).reshape(-1)

    alt_o, lar_o = forma_originale[:2]
    fuori: List[Rilevamento] = []
    for i in indici:
        bx1 = (x1[i] - dx) / scala
        by1 = (y1[i] - dy) / scala
        bx2 = (x1[i] + w[i] - dx) / scala
        by2 = (y1[i] + h[i] - dy) / scala
        bx1 = int(max(0, min(lar_o - 1, bx1)));  by1 = int(max(0, min(alt_o - 1, by1)))
        bx2 = int(max(0, min(lar_o,     bx2)));  by2 = int(max(0, min(alt_o,     by2)))
        if bx2 <= bx1 or by2 <= by1:
            continue
        etichetta = (nomi_classi or {}).get(int(classi[i]), "smoke")
        fuori.append(Rilevamento(classe=str(etichetta), confidenza=float(confidenze[i]),
                                 bbox=(bx1, by1, bx2, by2)))
    fuori.sort(key=lambda r: r.confidenza, reverse=True)
    return fuori


class RilevatoreONNX(Rilevatore):
    def __init__(
        self,
        percorso: Path,
        nome: str = "Rilevatore ONNX (CPU)",
        risoluzione_inferenza: int = 1024,
        soglia: float = 0.20,
        soglia_iou: float = 0.01,
        thread: Optional[int] = None,
    ) -> None:
        self.percorso = Path(percorso)
        self.nome = nome
        self.risoluzione_inferenza = risoluzione_inferenza
        self.soglia = soglia
        self.soglia_iou = soglia_iou
        self.thread = thread
        self._sessione = None
        self._ingresso = None
        self._nomi_classi: Dict[int, str] = {0: "smoke"}

    def carica(self) -> None:
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise SystemExit("Modulo onnxruntime mancante. Per installarlo: pip install onnxruntime") from exc

        percorso = estrai_onnx(self.percorso)
        opzioni = ort.SessionOptions()
        opzioni.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        if self.thread:
            opzioni.intra_op_num_threads = int(self.thread)
        self._sessione = ort.InferenceSession(
            str(percorso), sess_options=opzioni, providers=["CPUExecutionProvider"]
        )
        ingresso = self._sessione.get_inputs()[0]
        self._ingresso = ingresso.name
        forma = list(ingresso.shape)
        if len(forma) == 4 and isinstance(forma[2], int) and forma[2] > 0:
            if forma[2] != self.risoluzione_inferenza:
                print(f"[{self.nome}] il modello richiede {forma[2]} px: risoluzione di inferenza adeguata")
                self.risoluzione_inferenza = int(forma[2])
        self._leggi_metadati()
        self.pronto = True
        print(f"[{self.nome}] pronto: {percorso.name} risoluzione={self.risoluzione_inferenza} soglia={self.soglia}")

    def _leggi_metadati(self) -> None:
        try:
            meta = self._sessione.get_modelmeta().custom_metadata_map or {}
            grezzo = meta.get("names")
            if grezzo:
                import ast
                mappa = ast.literal_eval(grezzo)
                if isinstance(mappa, dict):
                    self._nomi_classi = {int(k): str(v) for k, v in mappa.items()}
        except Exception:
            pass

    def analizza(self, frame: "np.ndarray") -> RisultatoInferenza:
        if self._sessione is None:
            self.carica()
        avvio = time.perf_counter()
        try:
            tela, scala, dx, dy = letterbox(frame, self.risoluzione_inferenza)
            x = cv2.cvtColor(tela, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            x = np.ascontiguousarray(x.transpose(2, 0, 1)[None])
            uscite = self._sessione.run(None, {self._ingresso: x})
            rilevamenti = decodifica_yolo(
                uscite[0], scala, dx, dy, frame.shape, self.soglia, self.soglia_iou, self._nomi_classi
            )
        except Exception as exc:
            return RisultatoInferenza(modello=self.nome, errore=f"{type(exc).__name__}: {exc}")
        return RisultatoInferenza(
            modello=self.nome,
            confidenza=rilevamenti[0].confidenza if rilevamenti else 0.0,
            rilevamenti=rilevamenti,
            millisecondi=(time.perf_counter() - avvio) * 1000.0,
        )


def estrai_onnx(percorso: Path) -> Path:
    percorso = Path(percorso)
    if percorso.suffix == ".onnx":
        return percorso
    if not percorso.exists():
        raise SystemExit(f"Pesi non trovati: {percorso}. Per scaricarli: python vesta.py scarica --pesi")

    percorso.parent.mkdir(parents=True, exist_ok=True)
    cartella = percorso.parent / (percorso.name.split(".")[0] + "_estratto")
    esistenti = sorted(cartella.glob("**/*.onnx")) if cartella.exists() else []
    if esistenti:
        return esistenti[0]

    cartella.mkdir(parents=True, exist_ok=True)
    if percorso.suffixes[-2:] == [".tar", ".gz"] or percorso.suffix == ".tgz":
        with tarfile.open(percorso, "r:gz") as t:
            # senza filter, fino a Python 3.14 un archivio con percorsi come
            # ../ o assoluti scrive fuori dalla cartella: i pesi personalizzati
            # possono arrivare da chiunque
            try:
                t.extractall(cartella, filter="data")
            except TypeError:
                t.extractall(cartella)
    elif percorso.suffix == ".zip":
        with zipfile.ZipFile(percorso) as z:
            z.extractall(cartella)
    else:
        raise SystemExit(f"Formato pesi non riconosciuto: {percorso.name}")

    trovati = sorted(cartella.glob("**/*.onnx"))
    if not trovati:
        raise SystemExit(f"Nessun .onnx dentro {percorso.name}")
    return trovati[0]


class RilevatoreSimulato(Rilevatore):
    simulato = True

    def __init__(self, nome: str = "Rilevatore simulato (solo prove)") -> None:
        self.nome = nome
        self.pronto = True

    def carica(self) -> None:
        self.pronto = True

    def analizza(self, frame: "np.ndarray") -> RisultatoInferenza:
        avvio = time.perf_counter()
        piccolo = cv2.resize(frame, (480, max(1, int(frame.shape[0] * 480 / frame.shape[1]))))
        hsv = cv2.cvtColor(piccolo, cv2.COLOR_BGR2HSV)
        maschera = cv2.inRange(hsv, (0, 0, 110), (179, 85, 252))
        maschera = cv2.morphologyEx(maschera, cv2.MORPH_OPEN,
                                    cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        n, _, stats, _ = cv2.connectedComponentsWithStats(maschera, connectivity=8)
        rilevamenti: List[Rilevamento] = []
        if n > 1:
            idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            x, y, w, h, area = stats[idx]
            frazione = area / float(maschera.size)
            if frazione > 0.0012:
                k = frame.shape[1] / float(piccolo.shape[1])
                rilevamenti.append(Rilevamento(
                    classe="smoke",
                    confidenza=float(min(0.95, 0.25 + frazione * 6.0)),
                    bbox=(int(x * k), int(y * k), int((x + w) * k), int((y + h) * k)),
                ))
        return RisultatoInferenza(
            modello=self.nome,
            confidenza=rilevamenti[0].confidenza if rilevamenti else 0.0,
            rilevamenti=rilevamenti,
            millisecondi=(time.perf_counter() - avvio) * 1000.0,
        )


def costruisci_rilevatore(config, percorso_pesi: Optional[Path], forza_simulato: bool = False) -> Rilevatore:
    if forza_simulato or percorso_pesi is None or not Path(percorso_pesi).exists():
        motivo = "richiesto" if forza_simulato else "pesi non disponibili"
        print(f"[rilevatore] uso il rilevatore simulato ({motivo}). "
              f"Per il modello reale: python vesta.py scarica --pesi")
        return RilevatoreSimulato()

    return RilevatoreONNX(
        Path(percorso_pesi),
        risoluzione_inferenza=config.risoluzione_inferenza,
        soglia=config.soglia_inferenza,
        soglia_iou=config.soglia_iou,
    )
