#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/addestra.py
Fine-tuning del rilevatore sul dataset Pyro-SDIS. Da eseguire sul PC con la GPU.

    python -m strumenti.addestra --prepara          scarica e prepara il dataset
    python -m strumenti.addestra --allena           addestra (ore, non minuti)
    python -m strumenti.addestra --allena --epoche 30 --batch 4
    python -m strumenti.addestra --valuta PESI.pt   metriche sul set di validazione
    python -m strumenti.addestra --tutto            prepara, allena, valuta, esporta

IL DATASET
----------
pyronear/pyro-sdis: 33.636 immagini (28.103 con fumo, 31.975 istanze) riprese
da telecamere di torri di avvistamento francesi e annotate insieme ai vigili
del fuoco. Licenza Apache-2.0, formato YOLO gia' pronto. ~3,3 GB.

PERCHE' NON FLAME
-----------------
FLAME e' ripreso da drone, su incendi gia' sviluppati, da vicino. Addestrarci
sopra un rilevatore per una telecamera fissa che deve vedere un pennacchio
nascente a 8 km e' un errore di dominio: il modello valida benissimo e sul
campo non vede niente. E' l'errore piu' comune di questo tipo di progetto.

COSA ASPETTARSI DA UNA RTX 3070 (8 GB)
--------------------------------------
    yolo11s, imgsz 1024, batch 4, AMP attiva
    ~6-9 minuti per epoca su 29.500 immagini
    50 epoche = 6-8 ore. Si lancia la sera.
    Con batch 8 va in OOM: 8 GB a 1024 px sono contati.

Se non hai fretta di riaddestrare, i pesi gia' pronti di Pyronear vanno
benissimo: questo script serve quando vorrai specializzarli sul TUO panorama,
aggiungendo i fotogrammi raccolti dalla tua telecamera.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vesta import config as cfgmod
from vesta.config import CARTELLA_DATI, DATASET_ADDESTRAMENTO

CARTELLA_DATASET = CARTELLA_DATI / "dataset" / "pyro-sdis"
CARTELLA_ADDESTRAMENTO = CARTELLA_DATI / "addestramento"


# =============================================================================
# PREPARAZIONE DEL DATASET
# =============================================================================

def prepara(limite: int = 0) -> Path:
    """Scarica da Hugging Face e riversa nella struttura che vuole Ultralytics."""
    try:
        from datasets import load_dataset
        from huggingface_hub import hf_hub_download
    except ImportError:
        raise SystemExit(
            "Servono i moduli del Hub:\n"
            "    pip install datasets huggingface_hub"
        )

    cartella_img = CARTELLA_DATASET / "images"
    cartella_lab = CARTELLA_DATASET / "labels"
    for split in ("train", "val"):
        (cartella_img / split).mkdir(parents=True, exist_ok=True)
        (cartella_lab / split).mkdir(parents=True, exist_ok=True)

    print(f"\n  Scarico {DATASET_ADDESTRAMENTO} (~3,3 GB, la prima volta e' lenta) …")
    dataset = load_dataset(DATASET_ADDESTRAMENTO)

    for split in ("train", "val"):
        parte = dataset[split]
        totale = len(parte) if not limite else min(limite, len(parte))
        print(f"  {split}: {totale} immagini")
        for i, esempio in enumerate(parte):
            if limite and i >= limite:
                break
            nome = esempio["image_name"]
            percorso_img = cartella_img / split / nome
            if not percorso_img.exists():
                esempio["image"].save(percorso_img)
            nome_lab = Path(nome).with_suffix(".txt").name
            (cartella_lab / split / nome_lab).write_text(esempio["annotations"], encoding="utf-8")
            if (i + 1) % 2000 == 0:
                print(f"    … {i+1}/{totale}")

    # data.yaml: lo prendiamo dal repo cosi' resta coerente con le annotazioni
    yaml_finale = CARTELLA_DATASET / "data.yaml"
    try:
        scaricato = hf_hub_download(repo_id=DATASET_ADDESTRAMENTO, filename="data.yaml",
                                    repo_type="dataset", local_dir=str(CARTELLA_DATASET))
        testo = Path(scaricato).read_text(encoding="utf-8")
    except Exception:
        testo = "names:\n  0: smoke\nnc: 1\n"
    # i percorsi devono puntare a dove abbiamo davvero messo le immagini
    righe = [r for r in testo.splitlines()
             if not r.strip().startswith(("path:", "train:", "val:"))]
    righe = [f"path: {CARTELLA_DATASET.as_posix()}", "train: images/train", "val: images/val"] + righe
    yaml_finale.write_text("\n".join(righe) + "\n", encoding="utf-8")

    print(f"\n  Dataset pronto in {CARTELLA_DATASET}")
    print(f"  Configurazione: {yaml_finale}\n")
    return yaml_finale


def aggiungi_frame_tuoi(cartella_immagini: Path, cartella_etichette: Path, quota_val: float = 0.15) -> None:
    """
    Aggiunge i TUOI fotogrammi annotati al dataset.

    E' il passaggio che fa la differenza fra un modello generico e un modello
    che conosce il tuo panorama: le tue colline, la tua foschia mattutina, i
    tuoi camini. Le annotazioni si fanno con LabelImg o Label Studio in formato
    YOLO (una riga per box: "0 cx cy w h" normalizzati).

    Regola pratica: 200-500 fotogrammi tuoi ben annotati, meta' con fumo e
    meta' senza ma "difficili" (nebbia, controluce, polvere), spostano
    l'accuratezza sul TUO sito piu' di altre 10.000 immagini generiche.
    """
    import random
    cartella_immagini, cartella_etichette = Path(cartella_immagini), Path(cartella_etichette)
    immagini = [p for p in sorted(cartella_immagini.iterdir())
                if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    if not immagini:
        raise SystemExit(f"nessuna immagine in {cartella_immagini}")
    random.seed(7)
    random.shuffle(immagini)
    taglio = int(len(immagini) * (1 - quota_val))
    for indice, percorso in enumerate(immagini):
        split = "train" if indice < taglio else "val"
        etichetta = cartella_etichette / percorso.with_suffix(".txt").name
        if not etichetta.exists():
            print(f"    salto {percorso.name}: manca l'annotazione")
            continue
        shutil.copy2(percorso, CARTELLA_DATASET / "images" / split / f"vesta_{percorso.name}")
        shutil.copy2(etichetta, CARTELLA_DATASET / "labels" / split / f"vesta_{etichetta.name}")
    print(f"  aggiunte {len(immagini)} immagini tue al dataset")


# =============================================================================
# ADDESTRAMENTO
# =============================================================================

def allena(epoche: int = 50, batch: int = 4, imgsz: int = 1024,
           base: str = "yolo11s.pt", nome: str = "vesta") -> Path:
    try:
        from ultralytics import YOLO
    except ImportError:
        raise SystemExit("Serve ultralytics:  pip install ultralytics")
    import torch

    yaml = CARTELLA_DATASET / "data.yaml"
    if not yaml.exists():
        raise SystemExit(f"dataset non preparato: manca {yaml}\n"
                         f"esegui prima:  python -m strumenti.addestra --prepara")

    cuda = torch.cuda.is_available()
    if not cuda:
        print("\n  ATTENZIONE: nessuna GPU. Su CPU questo addestramento richiede giorni.\n"
              "  Usa i pesi gia' pronti di Pyronear (strumenti.setup --scarica).\n")
        if input("  Procedo comunque? [s/N] ").strip().lower() != "s":
            return Path()

    print(f"\n  Addestro {base} su {yaml}")
    print(f"  epoche={epoche} batch={batch} imgsz={imgsz} device={'cuda' if cuda else 'cpu'}\n")

    modello = YOLO(base)
    modello.train(
        data=str(yaml),
        epochs=epoche,
        imgsz=imgsz,
        batch=batch,
        device=0 if cuda else "cpu",
        optimizer="AdamW",
        lr0=0.001,
        single_cls=True,          # una sola classe: fumo
        cache="disk",             # 16 GB di RAM non bastano a tenere 3,3 GB + torch
        workers=4,
        amp=True,                 # meta' precisione: dimezza la memoria sulla 3070
        patience=15,              # si ferma da solo se smette di migliorare
        project=str(CARTELLA_ADDESTRAMENTO),
        name=nome,
        exist_ok=True,
        # aumentazioni pensate per il fumo lontano da telecamera FISSA:
        degrees=0.0,              # la telecamera non ruota
        translate=0.08,
        scale=0.35,               # la distanza del pennacchio varia molto
        shear=0.0,
        perspective=0.0,
        flipud=0.0,               # il fumo sale sempre: capovolgere insegna il falso
        fliplr=0.5,
        mosaic=0.6,
        mixup=0.05,
        hsv_h=0.012, hsv_s=0.5, hsv_v=0.35,   # alba, tramonto, foschia
    )
    pesi = CARTELLA_ADDESTRAMENTO / nome / "weights" / "best.pt"
    print(f"\n  Pesi migliori: {pesi}\n")
    return pesi


def valuta(pesi: Path, imgsz: int = 1024) -> dict:
    try:
        from ultralytics import YOLO
    except ImportError:
        raise SystemExit("Serve ultralytics:  pip install ultralytics")
    yaml = CARTELLA_DATASET / "data.yaml"
    modello = YOLO(str(pesi))
    metriche = modello.val(data=str(yaml), imgsz=imgsz, conf=0.20, iou=0.01)
    riassunto = {
        "mAP50": round(float(metriche.box.map50), 4),
        "mAP50-95": round(float(metriche.box.map), 4),
        "precisione": round(float(metriche.box.mp), 4),
        "richiamo": round(float(metriche.box.mr), 4),
    }
    print("\n  METRICHE SUL SET DI VALIDAZIONE")
    for k, v in riassunto.items():
        print(f"    {k:<12} {v}")
    print("\n  Attenzione: sono metriche PER FOTOGRAMMA. Quelle che contano davvero")
    print("  sono il tempo dall'ignizione all'allerta e i falsi allarmi per")
    print("  telecamera-giorno: si misurano con  python -m strumenti.collauda\n")
    return riassunto


# =============================================================================
# CLI
# =============================================================================

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Fine-tuning del rilevatore VESTA")
    p.add_argument("--prepara", action="store_true", help="scarica e prepara Pyro-SDIS")
    p.add_argument("--limite", type=int, default=0, help="usa solo N immagini per split (prove veloci)")
    p.add_argument("--aggiungi", nargs=2, metavar=("IMMAGINI", "ETICHETTE"),
                   help="aggiunge i tuoi fotogrammi annotati al dataset")
    p.add_argument("--allena", action="store_true")
    p.add_argument("--epoche", type=int, default=50)
    p.add_argument("--batch", type=int, default=4, help="4 e' il massimo sicuro su 8 GB a 1024 px")
    p.add_argument("--imgsz", type=int, default=1024)
    p.add_argument("--base", default="yolo11s.pt")
    p.add_argument("--valuta", metavar="PESI.pt")
    p.add_argument("--tutto", action="store_true", help="prepara, allena, valuta ed esporta in ONNX")
    args = p.parse_args(argv)

    cfgmod.prepara_cartelle()

    if args.prepara or args.tutto:
        prepara(args.limite)
    if args.aggiungi:
        aggiungi_frame_tuoi(Path(args.aggiungi[0]), Path(args.aggiungi[1]))
    if args.allena or args.tutto:
        pesi = allena(args.epoche, args.batch, args.imgsz, args.base)
        if pesi and pesi.exists():
            valuta(pesi, args.imgsz)
            from strumenti.setup import esporta_onnx
            esporta_onnx(pesi, args.imgsz)
            print("  Ora punta VESTA ai tuoi pesi: Impostazioni -> pesi_personali\n")
    elif args.valuta:
        valuta(Path(args.valuta), args.imgsz)
    elif not (args.prepara or args.aggiungi or args.tutto):
        p.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
