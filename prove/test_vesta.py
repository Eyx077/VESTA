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

from vesta.config import forza_utf8
forza_utf8()

superate, fallite, saltate = 0, 0, 0

# Le prove lente girano solo con 'vesta.py prove --lento': fanno inferenza vera
# su fotogrammi veri e costano minuti, non secondi. Restare fuori dalla suite
# rapida e' quello che la tiene usabile dopo ogni modifica.
LENTE = os.environ.get("VESTA_PROVE_LENTE") == "1"


def salta(nome, perche):
    global saltate
    print(f"  --   {nome}")
    print(f"         saltata: {perche}")
    saltate += 1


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


@prova("catena completa: cattura -> allerta -> cooldown -> storico")
def _catena():
    """
    Prova la CATENA, non il modello: cattura, filtro temporale, allerta,
    cooldown, registrazione. Per questo il rilevatore e' forzato a quello
    finto.

    Prima non lo era, e la prova era rossa su qualsiasi macchina con i pesi
    veri installati: il modello Pyronear e' addestrato su fumo fotografato e
    sul pennacchio disegnato di 'sorgente sintetica' non vede niente (zero
    rilevazioni su tutti i fotogrammi, verificato). La prova diceva "catena
    rotta" quando la catena era intatta -- e quel falso rosso nascondeva un
    guasto vero (l'emoji che faceva saltare la registrazione nello storico).

    Che il modello VERO veda il fumo VERO e' un'altra domanda, e ha un'altra
    risposta: la misura su FIgLib qui sotto, e 'vesta.py collauda'.
    """
    import time
    import vesta.motore as motoremod
    from vesta.config import Config
    from vesta.motore import MotoreVesta
    from vesta.rilevatori import costruisci_rilevatore
    c = Config(sorgente="sintetica", soglia_modello_a=0.30, tiling=False,
               soglia_verifica_b=0.45, persistenza_k=3, persistenza_n=10)
    m = MotoreVesta(c)
    originale = motoremod.costruisci_rilevatore
    motoremod.costruisci_rilevatore = lambda cfg, pesi, forza_finto=False:         originale(cfg, pesi, forza_finto=True)
    try:
        m.avvia()
    finally:
        motoremod.costruisci_rilevatore = originale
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


def _finestra_figlib():
    """
    Ritorna (cartella_sequenza, indice_ignizione) del primo incendio FIgLib
    scaricato su questa macchina, oppure None.
    """
    from vesta.config import CARTELLA_DATI
    from strumenti.collauda import ignizione_dal_nome
    radice = CARTELLA_DATI / "figlib"
    if not radice.is_dir():
        return None
    for c in sorted(radice.glob("*")):
        if c.is_dir() and len(list(c.glob("*.jpg"))) > 20:
            ign = ignizione_dal_nome(c)
            if ign is not None:
                return c, ign
    return None


_NOME_LENTA = "catena su incendio VERO: motore -> allerta -> messaggio -> storico"
if not LENTE:
    salta(_NOME_LENTA, "prova lenta, serve 'vesta.py prove --lento'")
elif _finestra_figlib() is None:
    salta(_NOME_LENTA, "nessun incendio FIgLib scaricato ('vesta.py dati --figlib')")
else:
    @prova(_NOME_LENTA)
    def _catena_incendio_vero():
        """
        L'unica prova che percorre tutto con dati veri: fotogrammi di un
        incendio reale (FIgLib, HPWREN / UC San Diego) dentro il MOTORE --
        non dentro la pipeline isolata che usa 'collauda' -- fino al messaggio
        composto e alla riga nello storico.

        Serve perche' fra 'il modello vede il fumo' e 'il volontario riceve
        l'avviso' ci sono il filtro temporale, la verifica fisica, la
        registrazione e la notifica, e nessuna delle altre prove li attraversa
        con qualcosa di vero davanti.
        """
        import shutil
        import time
        from vesta.config import Config
        from vesta.motore import MotoreVesta

        cartella, ignizione = _finestra_figlib()
        immagini = sorted(cartella.glob("*.jpg"))
        # dall'ignizione in poi: la prova chiede "l'ha visto?", non "quanto ci
        # mette?" (quella e' 'collauda', e li' i minuti prima servono).
        finestra = immagini[ignizione:ignizione + 16]
        assert len(finestra) >= 8, "sequenza troppo corta dopo l'ignizione"

        temporanea = Path(os.environ["VESTA_DATI"]) / "incendio-vero"
        shutil.rmtree(temporanea, ignore_errors=True)
        temporanea.mkdir(parents=True)
        for i, f in enumerate(finestra):
            shutil.copy2(f, temporanea / f"{i:03d}.jpg")

        c = Config(sorgente=str(temporanea), invio_reale=False,
                   persistenza_k=3, persistenza_n=10)
        m = MotoreVesta(c)
        m.avvia()
        try:
            scadenza = time.time() + 600
            while time.time() < scadenza:
                if any(e["stato"] == "allerta" for e in m.eventi_recenti):
                    break
                if m.cicli >= len(finestra):
                    break
                time.sleep(0.5)
        finally:
            m.ferma()

        stati = [e["stato"] for e in m.eventi_recenti]
        assert "allerta" in stati, (
            f"nessuna allerta su un incendio vero in {m.cicli} fotogrammi "
            f"({cartella.name}): {sorted(set(stati))}")
        assert m.storico.riepilogo()["totale_storico"] >= m.cicli,             "lo storico non ha registrato tutti i cicli"
        allerta = next(e for e in m.eventi_recenti if e["stato"] == "allerta")
        assert allerta.get("azimut") is not None, "allerta senza direzione"
        assert "dettaglio" in allerta, "l'esito della notifica non e' finito nell'evento"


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
    coda = f", {saltate} saltate" if saltate else ""
    print(f"  {superate} superate, {fallite} fallite{coda}")
    print()
    return 1 if fallite else 0


if __name__ == "__main__":
    sys.exit(main())
