#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/anteprima_ui.py
Fotografa l'interfaccia senza aprire una finestra: rende le quattro pagine
nei due temi e la fascia in tutti e cinque gli stati, e salva dei PNG.

Serve a guardare il risultato di una modifica al foglio di stile senza
lanciare VESTA e senza qualcuno davanti allo schermo. Non e' una prova
automatica -- non afferma niente, non fallisce: produce immagini da guardare.
Il difetto dei rettangoli neri dietro ogni testo era rimasto in piedi
esattamente perche' mancava questo passaggio.

Tre vincoli, tutti imparati sbagliando:
  - NON si usa QT_QPA_PLATFORM=offscreen: su Windows quella piattaforma non
    apre il database dei font di sistema e ogni lettera diventa un
    quadratino vuoto. Si usa la piattaforma vera con WA_DontShowOnScreen:
    la finestra viene disposta e disegnata per intero ma non compare mai
    sullo schermo e non ruba il fuoco.
  - lo stile Qt va forzato allo stesso che usa l'app vera (app.py chiama
    setStyle("Fusion")): il predefinito su Windows e' windows11, che disegna
    i controlli a modo suo. Un'anteprima con lo stile sbagliato mente.
  - il tema si cambia con lo stesso percorso del pulsante in barra laterale
    (MainWindow._alterna_tema), che scrive in QSettings: il valore di
    partenza si rimette a posto alla fine, non e' questo strumento a dover
    cambiare le preferenze di chi lo lancia.

    python strumenti/anteprima_ui.py [cartella_di_uscita]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

RADICE = Path(__file__).resolve().parent.parent
if str(RADICE) not in sys.path:
    sys.path.insert(0, str(RADICE))

import numpy as np                                             # noqa: E402
from PySide6.QtCore import QPoint, QRect, QSettings, Qt                        # noqa: E402
from PySide6.QtWidgets import QApplication                       # noqa: E402

from vesta import config as cfgmod                              # noqa: E402
from vesta.config import Config                                  # noqa: E402
from vesta.motore import MotoreVesta                             # noqa: E402
from vesta.nativa import stile                                   # noqa: E402
from vesta.nativa.finestra import MainWindow                     # noqa: E402

LARGHEZZA = 1440
ALTEZZA = 900

# Le pagine si rendono a due misure. Quella grande e' il motivo per cui questo
# strumento esiste: a schermo intero i difetti sono altri -- contenuto
# rannicchiato in alto, vuoto sotto -- e a 1440x900 non si vedono.
MISURE = (("finestra", LARGHEZZA, ALTEZZA), ("intero", 1920, 1080))

USCITA_PREDEFINITA = Path(
    r"D:\Temp\claude\C--Users-Tommaso-Pieri-Desktop-VESTA"
    r"\f2a8cce4-e6ae-4e99-999d-3d31359d462f\scratchpad\anteprima")

PAGINE = ["sorveglianza", "storico", "guida", "impostazioni"]


SCARTO_PREFERITO = 600     # secondi dopo l'ignizione: a dieci minuti il
                           # pennacchio c'e' ed e' ancora quello che VESTA
                           # deve saper vedere, non una colonna da chilometri


def _jpeg_vero() -> Optional[bytes]:
    """
    Un fotogramma vero da una sequenza FIgLib gia' scaricata, scelto a dieci
    minuti dall'ignizione. Il disegno sintetico qui sotto serviva solo a
    misurare la cornice; per giudicare l'interfaccia bisogna guardarla con
    dentro quello che ci finisce davvero.

    I nomi dei file portano lo scarto dall'ignizione in secondi
    (`<timestamp>_+00600.jpg`, vedi FONTE.txt nella cartella figlib).
    """
    radice = cfgmod.CARTELLA_DATI / "figlib"
    if not radice.is_dir():
        return None
    for cartella in sorted(p for p in radice.glob("*") if p.is_dir()):
        fotogrammi = sorted(cartella.glob("*_[+-]*.jpg"))
        if not fotogrammi:
            continue

        def _scarto(percorso: Path) -> int:
            try:
                return int(percorso.stem.rsplit("_", 1)[1])
            except (IndexError, ValueError):
                return 10 ** 9

        scelto = min(fotogrammi, key=lambda p: abs(_scarto(p) - SCARTO_PREFERITO))
        return scelto.read_bytes()
    return None


def _jpeg_finto() -> bytes:
    """
    Ripiego per quando non c'e' nessuna sequenza FIgLib sul disco: cielo in
    alto, collina scura in basso, un pennacchio chiaro sul crinale. Non e'
    realistico, ha solo il formato giusto (16:9) e abbastanza contrasto da
    far vedere se la cornice ritaglia, stira o lascia l'immagine nel vuoto.
    """
    import cv2

    altezza, larghezza = 720, 1280
    immagine = np.zeros((altezza, larghezza, 3), dtype=np.uint8)
    for y in range(altezza):
        t = y / altezza
        immagine[y, :] = (int(190 - 40 * t), int(150 - 20 * t), int(110 + 20 * t))  # BGR
    orizzonte = int(altezza * 0.62)
    immagine[orizzonte:, :] = (48, 62, 44)
    for x in range(larghezza):
        cresta = orizzonte + int(18 * np.sin(x / 90.0) + 10 * np.sin(x / 23.0))
        immagine[cresta:orizzonte + 24, x] = (40, 54, 38)
    centro_x, centro_y = int(larghezza * 0.42), orizzonte - 30
    for raggio in range(90, 0, -6):
        cv2.circle(immagine, (centro_x, centro_y - (90 - raggio)), raggio,
                   (205, 205, 205), -1, cv2.LINE_AA)
    cv2.rectangle(immagine, (centro_x - 130, centro_y - 150),
                  (centro_x + 130, centro_y + 60), (60, 90, 220), 3)
    ok, buffer = cv2.imencode(".jpg", immagine, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    return bytes(buffer) if ok else b""


def _scenari(base: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """I cinque stati della fascia, come li vedrebbe stato_operativo()."""
    comune = {
        "attivo": True,
        "stato": "in attesa",
        "errori_consecutivi": 0,
        "ultimo_errore": None,
        "pausa_admin": False,
        "cooldown_fino": None,
        "cicli": 2557,
        "ms_inferenza": 814,
        "memoria_mb": 533,
        "anteprima_ora": "2026-09-03T14:22:07",
        "prossimo_ciclo": "2026-09-03T14:23:07",
        "riepilogo": {"cicli": 2557, "allerte": 3, "allerte_al_giorno": 0.43,
                      "scartati_da_B": 12},
        "soglie": {"modello_a": 0.20, "verifica_b": 0.35, "k": 3, "n": 15,
                   "cooldown": 15},
        "telegram": {"configurato": True, "invio_reale": True, "in_consegna": 0},
        "sorgente": {"sorgente": "rtsp://***:***@192.168.1.40/stream1",
                     "ultimo_errore": None},
    }
    evento = {"stato": "in_osservazione", "conteggio": 0, "confidenza_a": 0.31,
              "punteggio_b": None, "azimut": None, "allerta": False}

    def _con(**extra: Any) -> Dict[str, Any]:
        s = {**base, **comune, **extra}
        return s

    return {
        "fermo": _con(attivo=False, ultimo_evento=None),
        "calmo": _con(ultimo_evento={**evento}),
        "osserva": _con(ultimo_evento={**evento, "conteggio": 2,
                                        "confidenza_a": 0.44, "punteggio_b": 0.28}),
        "allerta": _con(ultimo_evento={**evento, "stato": "allerta", "allerta": True,
                                        "conteggio": 3, "confidenza_a": 0.72,
                                        "punteggio_b": 0.61, "azimut": 214.0},
                        cooldown_fino="2026-09-03T14:35:00"),
        "guasto": _con(stato="telecamera muta", errori_consecutivi=4,
                       ultimo_errore="timeout RTSP dopo 10 s",
                       ultimo_evento={**evento},
                       sorgente={"sorgente": "rtsp://***:***@192.168.1.40/stream1",
                                  "ultimo_errore": "timeout RTSP dopo 10 s"}),
    }


def _assesta(applicazione: QApplication, giri: int = 4) -> None:
    """Fa girare il ciclo eventi finche' i layout non si sono sistemati."""
    for _ in range(giri):
        applicazione.processEvents()


def main() -> int:
    uscita = Path(sys.argv[1]) if len(sys.argv) > 1 else USCITA_PREDEFINITA
    uscita.mkdir(parents=True, exist_ok=True)

    cfgmod.prepara_cartelle()
    config = Config.carica()

    applicazione = QApplication(sys.argv[:1])
    applicazione.setStyle("Fusion")
    applicazione.setApplicationName("VESTA")
    applicazione.setOrganizationName("VAB-CM")

    tipografia = stile.carica_tipografia()

    impostazioni = QSettings("VAB-CM", "VESTA")
    tema_originale = impostazioni.value(stile.NOME_IMPOSTAZIONE_TEMA)
    impostazioni.setValue(stile.NOME_IMPOSTAZIONE_TEMA, "chiaro")

    palette = stile.palette_preferita()
    applicazione.setStyleSheet(stile.foglio_qss(palette, tipografia))

    # Motore vero ma mai avviato: nessun modello caricato, nessuna telecamera
    # aperta. Serve solo perche' le pagine leggono config, storico e
    # notificatore da lui -- uno stub finirebbe per divergere.
    motore = MotoreVesta(config)
    motore.ultimo_jpeg = _jpeg_vero() or _jpeg_finto()
    base = motore.istantanea()
    scenari = _scenari(base)
    stato_corrente = {"s": scenari["calmo"]}
    motore.istantanea = lambda: stato_corrente["s"]              # type: ignore[method-assign]

    finestra = MainWindow(motore, tipografia)
    finestra.setAttribute(Qt.WA_DontShowOnScreen, True)
    finestra.resize(LARGHEZZA, ALTEZZA)
    finestra.show()
    _assesta(applicazione)

    scritti = []

    def _salva(widget, nome: str) -> None:
        percorso = uscita / f"{nome}.png"
        widget.grab().save(str(percorso))
        scritti.append(percorso)

    def _salva_ritaglio(contenitore, widget, nome: str) -> None:
        angolo = widget.mapTo(contenitore, QPoint(0, 0))
        percorso = uscita / f"{nome}.png"
        contenitore.grab(QRect(angolo, widget.size())).save(str(percorso))
        scritti.append(percorso)

    for tema in ("chiaro", "scuro"):
        if tema == "scuro":
            finestra._alterna_tema()
            _assesta(applicazione)

        # Le pagine si fotografano sempre sullo scenario tranquillo: il giro
        # sugli stati della fascia, in fondo, lascia il motore finto su
        # "guasto" e il tema successivo erediterebbe i suoi avvisi.
        stato_corrente["s"] = scenari["calmo"]
        finestra._aggiorna_stato()
        finestra._aggiorna_frame()
        _assesta(applicazione)

        for misura, larga, alta in MISURE:
            finestra.resize(larga, alta)
            _assesta(applicazione)
            for indice, nome in enumerate(PAGINE):
                finestra._vai_a(indice)
                _assesta(applicazione)
                _salva(finestra, f"{tema}-{misura}-{indice + 1}-{nome}")

        finestra.resize(LARGHEZZA, ALTEZZA)
        _assesta(applicazione)
        finestra._vai_a(0)
        for classe, istantanea in scenari.items():
            stato_corrente["s"] = istantanea
            finestra._aggiorna_stato()
            finestra._aggiorna_frame()
            _assesta(applicazione)
            # Si ritaglia dalla finestra, non si fotografa la fascia da
            # sola: la velatura e' un rgba a bassa opacita' e un grab del
            # solo widget la salva su fondo trasparente, cioe' a tinta piena
            # per chiunque guardi il PNG senza comporre l'alfa.
            fascia = finestra._fascia
            _salva_ritaglio(finestra, fascia, f"{tema}-fascia-{classe}")
        stato_corrente["s"] = scenari["calmo"]

    if tema_originale is None:
        impostazioni.remove(stile.NOME_IMPOSTAZIONE_TEMA)
    else:
        impostazioni.setValue(stile.NOME_IMPOSTAZIONE_TEMA, tema_originale)
    impostazioni.sync()

    print(f"{len(scritti)} immagini in {uscita}")
    for p in scritti:
        print(f"  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
