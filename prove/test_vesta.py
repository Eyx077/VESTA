#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- prove/test_vesta.py
Prove automatiche. Nessun peso, nessuna telecamera, nessuna rete.

    python -m prove.test_vesta

Verificano le tre cose che, se si rompono, rompono tutto in silenzio:
  1. la decodifica delle uscite YOLO (una box nel posto sbagliato = azimut
     sbagliato = squadra mandata dalla parte opposta)
  2. il filtro di persistenza (deve allertare sul fumo e tacere su nuvola
     ed esposizione)
  3. la catena completa cattura -> allerta -> cooldown
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
os.environ.setdefault("VESTA_DATI", tempfile.mkdtemp(prefix="vesta-prove-"))
Path(os.environ["VESTA_DATI"]).mkdir(parents=True, exist_ok=True)

import numpy as np

superate, fallite = 0, 0


def prova(nome):
    def decoratore(funzione):
        global superate, fallite
        try:
            funzione()
            print(f"  OK   {nome}")
            superate += 1
        except Exception as exc:
            print(f"  KO   {nome}\n         {type(exc).__name__}: {exc}")
            fallite += 1
        return funzione
    return decoratore


# =============================================================================

@prova("decodifica YOLO: la box torna nel punto giusto del fotogramma")
def _decodifica():
    from prove.crea_onnx_finto import crea
    from vesta.rilevatori import RilevatoreONNX
    percorso = Path(os.environ["VESTA_DATI"]) / "finto.onnx"
    crea(str(percorso), lato=1024)
    r = RilevatoreONNX(percorso, imgsz=1024, conf=0.20, iou=0.01)
    r.carica()
    esito = r.analizza(np.zeros((1080, 1920, 3), np.uint8))
    assert not esito.errore, esito.errore
    assert len(esito.rilevamenti) == 1, f"la NMS non ha fuso le box: {len(esito.rilevamenti)}"
    scala = min(1024 / 1920, 1024 / 1080)
    dy = (1024 - int(round(1080 * scala))) // 2
    atteso = (int((512 - 50) / scala), int((512 - 100 - dy) / scala),
              int((512 + 50) / scala), int((512 + 100 - dy) / scala))
    ottenuto = esito.rilevamenti[0].bbox
    assert all(abs(a - b) <= 2 for a, b in zip(ottenuto, atteso)), f"{ottenuto} != {atteso}"


@prova("metadati ONNX: i nomi delle classi vengono letti dal modello")
def _metadati():
    from vesta.rilevatori import RilevatoreONNX
    r = RilevatoreONNX(Path(os.environ["VESTA_DATI"]) / "finto.onnx")
    r.carica()
    assert r._nomi_classi == {0: "smoke"}, r._nomi_classi


@prova("filtro temporale: allerta sul fumo, silenzio su nuvola ed esposizione")
def _temporale():
    from vesta.temporale import autotest
    assert autotest(verboso=False) == 0


@prova("letterbox: le proporzioni non vengono deformate")
def _letterbox():
    from vesta.rilevatori import letterbox
    tela, scala, dx, dy = letterbox(np.zeros((1080, 1920, 3), np.uint8), 640)
    assert tela.shape == (640, 640, 3), tela.shape
    assert abs(scala - 640 / 1920) < 1e-6
    assert dx == 0 and dy == (640 - 360) // 2, (dx, dy)


@prova("persistenza: K rilevazioni sparse non fanno scattare l'allerta")
def _persistenza():
    from datetime import datetime, timedelta
    from vesta.temporale import BufferTemporale, FiltroPersistenza

    class _R:
        def __init__(s, c, b): s.confidenza = c; s.rilevamenti = [type("D", (), {"confidenza": c, "bbox": b, "classe": "smoke"})()]

    buffer = BufferTemporale()
    filtro = FiltroPersistenza(k=3, n=10)
    t0 = datetime(2026, 1, 1, 12, 0)
    frame = np.zeros((540, 960, 3), np.uint8)
    # tre rilevazioni in tre angoli diversi: nessuna zona persistente
    for i, box in enumerate([(10, 10, 60, 60), (800, 400, 860, 460), (400, 20, 460, 80)]):
        buffer.aggiungi(t0 + timedelta(minutes=i), frame, _R(0.9, box), 0.3)
    assert not filtro.valuta(buffer).confermato, "ha allertato su rilevazioni sparse"
    # tre rilevazioni nella stessa zona: deve confermare
    buffer2 = BufferTemporale()
    for i in range(3):
        buffer2.aggiungi(t0 + timedelta(minutes=i), frame, _R(0.9, (400, 200, 470, 300)), 0.3)
    assert filtro.valuta(buffer2).confermato, "non ha allertato su una zona persistente"


@prova("catena completa: sintetica -> allerta -> cooldown -> storico")
def _catena():
    import time
    from vesta.config import Config
    from vesta.motore import MotoreVesta
    c = Config(sorgente="sintetica", soglia_modello_a=0.30, tiling=False,
               soglia_verifica_b=0.45, persistenza_k=3, persistenza_n=10)
    m = MotoreVesta(c)
    m.avvia()
    for _ in range(100):
        if m.cicli >= 16:
            break
        time.sleep(0.3)
    m.ferma()
    stati = [e["stato"] for e in m.eventi_recenti]
    assert "allerta" in stati, f"nessuna allerta in {len(stati)} cicli: {set(stati)}"
    assert "in_cooldown" in stati, "il cooldown non ha soppresso le allerte ripetute"
    assert m.storico.riepilogo()["totale_storico"] >= 16, "lo storico non ha registrato tutto"
    assert m.ultimo_jpeg, "nessuna anteprima prodotta"


@prova("configurazione: si salva, si rilegge, i segreti non escono")
def _config():
    from vesta.config import Config
    percorso = Path(os.environ["VESTA_DATI"]) / "prova-config.json"
    c = Config(postazione="Prova", telegram_token="segretissimo", persistenza_k=4)
    c.salva(percorso)
    riletta = Config.carica(percorso)
    assert riletta.postazione == "Prova" and riletta.persistenza_k == 4
    assert riletta.telegram_token == "segretissimo", "il token non e' stato salvato"
    assert c.pubblica()["telegram_token"] == "***", "il token esce dall'API!"


@prova("sorgenti: la fabbrica riconosce quello che le passi")
def _sorgenti():
    from vesta.sorgenti import (SorgenteSintetica, SorgenteTelecamera,
                                costruisci_sorgente)
    assert isinstance(costruisci_sorgente("sintetica"), SorgenteSintetica)
    assert isinstance(costruisci_sorgente("rtsp://x/y"), SorgenteTelecamera)
    assert isinstance(costruisci_sorgente("0"), SorgenteTelecamera)
    # una configurazione salvata prima che il modo a nodi sparisse non deve
    # impedire l'avvio: deve ripiegare, non uccidere la sorveglianza
    assert isinstance(costruisci_sorgente("remota"), SorgenteSintetica), \
        "una sorgente 'remota' stantia non deve far morire l'avvio"


@prova("notifiche: il messaggio contiene azimut, persistenza e confidenze")
def _notifiche():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram
    n = NotificatoreTelegram(postazione="C.M.")
    testo = n.componi({"istante": datetime(2026, 8, 30, 3, 14), "azimut": 212.4,
                       "conteggio": 4, "minuti_persistenza": 6.0,
                       "confidenza_a": 0.68, "punteggio_b": 0.81})
    for atteso in ("C.M.", "212", "SSO", "4 rilevazioni", "0.68", "0.81"):
        assert atteso in testo, f"manca '{atteso}' nel messaggio"


@prova("vesta.py: l'instradatore non si tira dietro le dipendenze pesanti")
def _instradatore_leggero():
    """
    'vesta.py installa' deve poter girare su una macchina dove non c'e'
    ancora niente. Se qualcuno mette un import di cv2 o onnxruntime in cima a
    vesta.py, l'installatore smette di partire proprio quando serve -- e il
    guasto si vede solo su una macchina pulita, cioe' mai qui.

    Si controlla il testo del file invece di importarlo, perche' importarlo
    dentro un processo che ha gia' caricato tutto non proverebbe niente.
    """
    sorgente = (Path(__file__).resolve().parent.parent / "vesta.py").read_text(encoding="utf-8")
    testa = sorgente.split("# ====", 1)[0]          # tutto cio' che sta prima dei sottocomandi
    for pesante in ("import cv2", "import numpy", "import onnxruntime",
                    "import fastapi", "from vesta", "from fastapi"):
        assert pesante not in testa, (
            f"vesta.py importa '{pesante}' in cima: l'installatore non partira' "
            f"su una macchina senza dipendenze")


def main() -> int:
    print("\n  PROVE PROJECT VESTA\n")
    print(f"  {superate} superate, {fallite} fallite\n")
    return 1 if fallite else 0


if __name__ == "__main__":
    sys.exit(main())
