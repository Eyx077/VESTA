# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import csv
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod

# i buffer della verifica temporale a 2048 px: dodici fotogrammi per telecamera
BUFFER_MB_PER_TELECAMERA = 115
TELECAMERE = 2
FINESTRA_GIUDICE = 20
LOTTO_BACKBONE = 4
# dal config.yaml del modello temporale v0.6.1
TUBI = dict(iou_threshold=0.2, max_misses=2, min_tube_length=2, min_detected_entries=2,
            interpolate_gaps=True, merge_iomin=0.3, merge_prox_factor=1.0, merge_max_gap=10)


def _memoria_mb(chiave: str) -> float:
    try:
        with open("/proc/self/status") as f:
            for riga in f:
                if riga.startswith(chiave):
                    return int(riga.split()[1]) / 1024
    except OSError:
        pass
    try:
        import psutil
        info = psutil.Process().memory_info()
        return (getattr(info, "peak_wset", 0) if chiave == "VmHWM" else info.rss) / 1_048_576
    except Exception:
        return 0.0


def _sessione(percorso: Path, arena: bool = True):
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    o.intra_op_num_threads = 1
    o.inter_op_num_threads = 1
    o.enable_cpu_mem_arena = arena
    return ort.InferenceSession(str(percorso), sess_options=o, providers=["CPUExecutionProvider"])


def _p95(valori: List[float]) -> float:
    v = sorted(valori)
    return v[min(len(v) - 1, int(0.95 * len(v)))]


def tempi(rilevatore: Path, giudice: Path, sospetti: List[int], minuti: int,
          arena: bool, lotto: int, cache: bool) -> Dict:
    import cv2
    import numpy as np
    from vesta.rilevatori import estrai_onnx, letterbox

    base = _memoria_mb("VmRSS")
    det = _sessione(estrai_onnx(rilevatore))
    bb = _sessione(giudice / "backbone.onnx", arena)
    testa = _sessione(giudice / "head.onnx", arena)
    caricato = _memoria_mb("VmRSS") - base
    buffer = [np.ones((BUFFER_MB_PER_TELECAMERA * 1_048_576,), np.uint8) for _ in range(TELECAMERE)]

    rng = np.random.default_rng(0)
    frame = rng.integers(0, 255, (2048, 3072, 3), dtype=np.uint8)
    ingresso = det.get_inputs()[0].name
    ingresso_bb = bb.get_inputs()[0].name
    ingressi_testa = [a.name for a in testa.get_inputs()]

    def rileva():
        tela, *_ = letterbox(frame, 1024)
        x = cv2.cvtColor(tela, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        det.run(None, {ingresso: np.ascontiguousarray(x.transpose(2, 0, 1)[None])})

    def giudica(t: int):
        # con la cache ogni sospetto aggiunge un ritaglio al minuto, senza li ricalcola tutti
        ritagli = t if cache else FINESTRA_GIUDICE * t
        if not ritagli:
            return
        x = rng.standard_normal((ritagli, 3, 224, 224)).astype(np.float32)
        for a in range(0, ritagli, lotto):
            bb.run(None, {ingresso_bb: x[a:a + lotto]})
        feat = rng.standard_normal((t, FINESTRA_GIUDICE, 384)).astype(np.float32)
        testa.run(None, {ingressi_testa[0]: feat, ingressi_testa[1]: np.ones((t, FINESTRA_GIUDICE), bool)})

    for _ in range(2):
        rileva()
        giudica(1)
    u = []
    for _ in range(10):
        a = time.perf_counter()
        rileva()
        u.append(time.perf_counter() - a)
    U = statistics.median(u)

    per_sospetti = {}
    for t in sospetti:
        durate = []
        for _ in range(minuti):
            a = time.perf_counter()
            for _telecamera in range(TELECAMERE):
                rileva()
                giudica(t)
            durate.append(time.perf_counter() - a)
        per_sospetti[t] = {"mediana_s": round(statistics.median(durate), 2),
                           "p95_s": round(_p95(durate), 2), "p95_in_U": round(_p95(durate) / U, 1)}
    del buffer
    return {"U_s": round(U, 3), "mb_giudice_caricato": round(caricato),
            "mb_picco_processo": round(_memoria_mb("VmHWM")), "minuto": per_sospetti}


def sospetti(rilevatore: Path, sequenze: Path, elenco: List[str], uscita: Path) -> List[Dict]:
    import cv2
    from temporal_model.core.inference import build_tubes_for_inference
    from temporal_model.core.types import Detection, FrameDetections
    from vesta.rilevatori import RilevatoreONNX

    ril = RilevatoreONNX(rilevatore, soglia=0.10, soglia_iou=0.2)
    ril.carica()
    righe = []
    for nome in elenco:
        per_fotogramma = []
        for f in sorted((sequenze / nome).glob("*.jpg")):
            img = cv2.imread(str(f))
            if img is None:
                per_fotogramma.append([])
                continue
            h, w = img.shape[:2]
            per_fotogramma.append([Detection(0, (b[0] + b[2]) / 2 / w, (b[1] + b[3]) / 2 / h,
                                             (b[2] - b[0]) / w, (b[3] - b[1]) / h, r.confidenza)
                                   for r in ril.analizza(img).rilevamenti if r.bbox
                                   for b in [r.bbox]])
        conteggi = []
        for t in range(len(per_fotogramma)):
            finestra = per_fotogramma[max(0, t - FINESTRA_GIUDICE + 1):t + 1]
            fd = [FrameDetections(frame_idx=i, frame_id=str(i), timestamp=None, detections=d)
                  for i, d in enumerate(finestra)]
            conteggi.append(len(build_tubes_for_inference(fd, **TUBI)))
        righe.append({"sequenza": nome, "minuti": len(conteggi),
                      "sospetti_mediana": statistics.median(conteggi) if conteggi else 0,
                      "sospetti_max": max(conteggi, default=0),
                      "minuti_senza_sospetti": sum(1 for c in conteggi if c == 0),
                      "_conteggi": conteggi})
        print(f"  {nome}: massimo {righe[-1]['sospetti_max']} sospetti", flush=True)
    with open(uscita, "w", newline="", encoding="utf-8") as f:
        scrittore = csv.DictWriter(f, fieldnames=[k for k in righe[0] if not k.startswith("_")])
        scrittore.writeheader()
        for r in righe:
            scrittore.writerow({k: v for k, v in r.items() if not k.startswith("_")})
    return righe


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="strumenti/costo_giudice.py",
        description="Costo su CPU del modello temporale di Pyronear accanto al rilevatore, "
                    "con 2 telecamere e 1 thread")
    p.add_argument("--rilevatore", required=True, help="pesi del rilevatore (.onnx o onnx_cpu.tar.gz)")
    p.add_argument("--giudice", required=True,
                   help="cartella estratta da model_onnx.zip (backbone.onnx, head.onnx)")
    p.add_argument("--sorgente-tubi",
                   help="cartella core/src del repository pyronear/temporal-model: "
                        "con questa conta i sospetti per minuto sulle sequenze")
    p.add_argument("--sequenze", help="cartella delle sequenze (predefinita: VESTA-dati/figlib)")
    p.add_argument("--elenco", default="misure/baseline_30.csv",
                   help="CSV con la colonna 'sequenza' (predefinito: le 30 della baseline)")
    p.add_argument("--uscita", default="misure/costo_giudice_30.csv")
    p.add_argument("--minuti", type=int, default=20, help="minuti simulati per ogni carico")
    p.add_argument("--sospetti", default="0,1,3,5,8", help="sospetti per telecamera da simulare")
    p.add_argument("--arena", action="store_true", help="arena di memoria ONNX accesa nel giudice")
    p.add_argument("--lotto", type=int, default=LOTTO_BACKBONE)
    p.add_argument("--senza-cache", action="store_true",
                   help="ricalcola tutti i ritagli a ogni minuto invece di uno per sospetto")
    a = p.parse_args(argv)

    uscita = Path(a.uscita)
    parametri = {"rilevatore": Path(a.rilevatore).name, "giudice": Path(a.giudice).name,
                 "telecamere": TELECAMERE, "thread": 1, "arena": a.arena, "lotto": a.lotto,
                 "cache_embedding": not a.senza_cache, "tubi": TUBI,
                 "computer": platform.processor() or platform.machine(),
                 "sistema": platform.platform(), "python": platform.python_version()}
    try:
        import cv2
        import numpy
        import onnxruntime
        parametri.update(onnxruntime=onnxruntime.__version__, numpy=numpy.__version__,
                         opencv=cv2.__version__)
    except ImportError:
        pass

    risultato = {"tempi": tempi(Path(a.rilevatore), Path(a.giudice),
                                [int(x) for x in a.sospetti.split(",")], a.minuti,
                                a.arena, a.lotto, not a.senza_cache)}
    print(json.dumps(risultato["tempi"], indent=1, ensure_ascii=False))

    if a.sorgente_tubi:
        sys.path.insert(0, a.sorgente_tubi)
        cartella = Path(a.sequenze) if a.sequenze else cfgmod.CARTELLA_DATI / "figlib"
        with open(a.elenco, encoding="utf-8") as f:
            elenco = [r["sequenza"] for r in csv.DictReader(f)]
        righe = sospetti(Path(a.rilevatore), cartella, elenco, uscita)
        tutti = sorted(c for r in righe for c in r["_conteggi"])
        risultato["sospetti"] = {"minuti": len(tutti), "mediana": tutti[len(tutti) // 2],
                                 "p95": tutti[int(0.95 * len(tutti))], "max": tutti[-1],
                                 "quota_senza": round(sum(1 for c in tutti if c == 0) / len(tutti), 3)}
        print(json.dumps(risultato["sospetti"], ensure_ascii=False))
        uscita.with_suffix(".parametri.json").write_text(
            json.dumps({**parametri, **risultato}, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
