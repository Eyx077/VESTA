#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- vesta/server.py
L'applicazione: motore + interfaccia + endpoint per i nodi.

PERCHE' UN'INTERFACCIA WEB LOCALE E NON ELECTRON
------------------------------------------------
Electron significa un Chromium intero: ~150 MB di download e 200-300 MB di RAM
occupata prima ancora di mostrare un pixel. Su un PC datato -- che e' il
vincolo del progetto -- e' proprio la parte che non ti puoi permettere.

Un server locale piu' una pagina servita al browser costa qualche MB, usa il
motore WebView2 che su Windows c'e' gia', e in piu' ti regala tre cose che
Electron non ti da':

  - la apri dal PC in sede, dal tuo, e dal telefono in caposquadra,
    tutti sulla stessa pagina, senza installare niente
  - se il PC e' senza monitor (un fisso in un armadio) la controlli comunque
  - l'interfaccia puo' morire senza portarsi dietro la vigilanza: il motore
    e' un thread separato che continua a girare

E resta un'app desktop a tutti gli effetti, non una scheda del browser:
apri_finestra() qui sotto la apre in modalita' '--app', senza barra degli
indirizzi e con un'icona sua sulla barra delle applicazioni.
"""

from __future__ import annotations

import hmac
import os
import socket
import subprocess
import threading
import webbrowser
from pathlib import Path
from typing import Any, Dict, Optional

import cv2
import numpy as np
from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import config as cfgmod
from .config import Config, FILE_CONFIG
from .motore import MotoreVesta, configura_log, log

CARTELLA_WEB = Path(__file__).parent / "web"


# =============================================================================
# APPLICAZIONE
# =============================================================================

class ApplicazioneVesta:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.motore = MotoreVesta(config)
        self.app = FastAPI(title="Project VESTA", docs_url=None, redoc_url=None)
        self._rotte()

    # -- rotte ---------------------------------------------------------------

    def _rotte(self) -> None:
        app = self.app

        # --- pagina ---------------------------------------------------------
        @app.get("/", response_class=HTMLResponse)
        def pagina():
            f = CARTELLA_WEB / "index.html"
            if not f.exists():
                return HTMLResponse("<h1>VESTA</h1><p>Interfaccia non trovata.</p>", 500)
            return HTMLResponse(f.read_text(encoding="utf-8"))

        @app.get("/stile.css")
        def stile():
            return FileResponse(CARTELLA_WEB / "stile.css", media_type="text/css")

        @app.get("/app.js")
        def script():
            return FileResponse(CARTELLA_WEB / "app.js", media_type="application/javascript")

        # --- stato ----------------------------------------------------------
        @app.get("/api/stato")
        def stato():
            return JSONResponse(self.motore.istantanea())

        @app.get("/api/diagnostica")
        def diagnostica():
            d = cfgmod.diagnostica()
            d["cartella_dati"] = str(cfgmod.CARTELLA_DATI)
            d["pesi_trovati"] = [str(p.relative_to(cfgmod.CARTELLA_PESI))
                                 for p in sorted(cfgmod.CARTELLA_PESI.glob("**/*"))
                                 if p.is_file() and p.suffix in {".pt", ".onnx", ".gz"}]
            return JSONResponse(d)

        @app.get("/api/anteprima.jpg")
        def anteprima():
            dati = self.motore.ultimo_jpeg
            if not dati:
                return Response(_immagine_di_attesa(), media_type="image/jpeg")
            return Response(dati, media_type="image/jpeg",
                            headers={"Cache-Control": "no-store"})

        @app.get("/api/eventi")
        def eventi(limite: int = Query(80, ge=1, le=1000), solo_allerte: bool = False):
            return JSONResponse(self.motore.storico.ultimi(limite, solo_allerte))

        @app.get("/api/evidenza/{evento_id}")
        def evidenza(evento_id: int, mini: int = 0):
            """
            L'evidenza a piena risoluzione, oppure ridotta con ?mini=1.

            Le miniature nello storico sono alte 34 pixel: servirle a 750 kB
            l'una voleva dire scaricare tredici megabyte per disegnare una
            tabella, e ridisegnarla ogni tre secondi. La riduzione la fa il
            server, che il file ce l'ha gia' in mano.
            """
            evento = self.motore.storico.per_id(evento_id)
            if not evento or not evento.get("evidenza"):
                raise HTTPException(404, "nessuna evidenza per questo evento")
            percorso = Path(evento["evidenza"])
            if not percorso.exists():
                raise HTTPException(404, "file di evidenza mancante")
            if not mini:
                return FileResponse(percorso, media_type="image/jpeg")
            piccola = _miniatura(percorso)
            if piccola is None:
                return FileResponse(percorso, media_type="image/jpeg")
            return Response(content=piccola, media_type="image/jpeg",
                            headers={"Cache-Control": "public, max-age=86400"})

        # --- comandi --------------------------------------------------------
        @app.post("/api/comando")
        def comando(richiesta: Request, corpo: Dict[str, Any] = Body(...)):
            self._autorizza(richiesta)
            azione = str(corpo.get("azione", "")).lower()
            try:
                if azione == "avvia":
                    self.motore.avvia()
                    esito = "motore avviato"
                elif azione == "ferma":
                    self.motore.ferma()
                    esito = "motore fermato"
                elif azione == "ciclo":
                    self.motore.forza_ciclo()
                    esito = "analisi forzata"
                elif azione in {"pausa", "riprendi"}:
                    self.config.pausa_admin = (azione == "pausa")
                    self.motore.config.pausa_admin = self.config.pausa_admin
                    self.config.salva()
                    esito = "notifiche in pausa" if self.config.pausa_admin else "notifiche riattivate"
                elif azione == "prova_telegram":
                    e = self.motore.notificatore.prova()
                    esito = e.dettaglio
                else:
                    raise HTTPException(400, f"azione sconosciuta: {azione}")
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(500, f"{type(exc).__name__}: {exc}")
            return {"ok": True, "esito": esito, "stato": self.motore.istantanea()}

        # --- configurazione -------------------------------------------------
        @app.get("/api/config")
        def leggi_config():
            return JSONResponse(self.config.pubblica())

        @app.post("/api/config")
        def scrivi_config(richiesta: Request, corpo: Dict[str, Any] = Body(...)):
            self._autorizza(richiesta)
            # I valori mascherati (token, sorgente con password) tornano
            # indietro dal modulo cosi' come sono stati mostrati: scartarli
            # significa "lascia quello che c'e' gia'".
            corpo = {k: v for k, v in corpo.items()
                     if not (isinstance(v, str) and "***" in v)}
            nuova = Config(**{**vars(self.config), **{}})
            try:
                nuova.aggiorna(corpo)
            except ValueError as exc:
                # 400 e non 500: non e' un guasto nostro, e' una richiesta che
                # non si puo' applicare. Il messaggio e' gia' scritto per un
                # volontario e va mostrato tale e quale.
                raise HTTPException(400, str(exc))
            pesanti = self.motore.applica_config(nuova)
            self.config = nuova
            self.config.salva()
            return {
                "ok": True,
                "riavvio_necessario": pesanti,
                "config": self.config.pubblica(),
            }

        @app.get("/api/salute")
        def salute():
            return {"ok": True, "attivo": self.motore.attivo, "cicli": self.motore.cicli}

    # -- chi puo' comandare ---------------------------------------------------

    def _autorizza(self, richiesta: Request) -> None:
        """
        Leggere lo stato lo puo' fare chiunque veda l'interfaccia: e' quello
        che rende utile un monitor appeso in sede. **Cambiare** qualcosa no.

        Senza questo controllo, con `ascolta_lan` acceso chiunque sulla stessa
        rete poteva mettere `invio_reale=False` e far tacere VESTA lasciandola
        all'apparenza perfettamente sana -- il guasto peggiore che possa avere
        un sistema di sicurezza -- oppure dirottare le allerte su un altro
        gruppo Telegram.

        Da 127.0.0.1 non si chiede niente: chi sta alla consolle il file di
        configurazione lo puo' aprire comunque con un editor.
        """
        if not self.config.ascolta_lan:
            return
        cliente = richiesta.client.host if richiesta.client else ""
        if cliente in {"127.0.0.1", "::1", "localhost"}:
            return
        attesa = (self.config.chiave_accesso or "").strip()
        if not attesa:
            raise HTTPException(403,
                "VESTA e' raggiungibile in rete ma non ha una chiave di accesso: "
                "dagli altri computer si puo' guardare, non comandare. La chiave "
                "si imposta dalle Impostazioni, dal computer in sede.")
        data = (richiesta.headers.get("X-Vesta-Chiave") or "").strip()
        if not hmac.compare_digest(data, attesa):
            raise HTTPException(401,
                "Chiave di accesso mancante o sbagliata. Si inserisce una volta "
                "sola, in fondo alle Impostazioni.")

    # -- avvio ---------------------------------------------------------------

    def esegui(self) -> None:
        import uvicorn

        host = "0.0.0.0" if self.config.ascolta_lan else "127.0.0.1"
        indirizzo = f"http://127.0.0.1:{self.config.porta}"

        # La porta si prova PRIMA di tutto il resto. Senza questo controllo VESTA
        # caricava il modello, si collegava alla telecamera e stampava una
        # schermata che diceva "interfaccia http://... -- Ctrl+C per chiudere",
        # per poi morire su uvicorn dieci righe piu' sotto: chi guardava leggeva
        # che era partita. Con l'avvio automatico, che riprova ogni minuto, la
        # stessa sequenza inutile si ripeteva all'infinito contro la telecamera,
        # che di flussi contemporanei ne regge pochi.
        occupante = _chi_occupa(self.config.porta)
        if occupante is not None:
            print(_porta_occupata(self.config.porta, indirizzo, occupante))
            raise SystemExit(3)

        print(_intestazione(self.config, indirizzo))
        try:
            self.motore.avvia()
        except SystemExit as exc:
            print(f"\n[!] Il motore non e' partito: {exc}\n"
                  f"    L'interfaccia si apre comunque: usala per configurare.\n")
        except Exception as exc:
            log.exception("avvio motore fallito")
            print(f"\n[!] Il motore non e' partito: {exc}\n")

        if self.config.apri_browser:
            threading.Timer(1.2, lambda: apri_finestra(indirizzo)).start()

        try:
            uvicorn.run(self.app, host=host, port=self.config.porta, log_level="warning")
        finally:
            self.motore.ferma()


# =============================================================================
# SUPPORTO
# =============================================================================

def _chi_occupa(porta: int) -> Optional[str]:
    """
    None se la porta e' libera. Altrimenti dice chi c'e': "vesta" se all'altro
    capo risponde VESTA, "altro" se risponde qualcos'altro. La differenza conta
    per chi legge -- "e' gia' aperta" e "cambia porta" sono due azioni diverse.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # Niente SO_REUSEADDR: su Windows non fa "condividi", fa "scavalca", e
        # la prova direbbe libera una porta occupata.
        try:
            s.bind(("127.0.0.1", porta))
        except OSError:
            pass
        else:
            return None

    import json
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/stato", timeout=2) as r:
            json.loads(r.read())["stato"]
        return "vesta"
    except Exception:
        return "altro"


def _porta_occupata(porta: int, indirizzo: str, occupante: str) -> str:
    if occupante == "vesta":
        return f"""
  VESTA e' gia' in funzione su questo computer.
  Non ne parte una seconda: si apre quella che c'e' gia'.

      {indirizzo}
"""
    # Suggerire porta+1 e' facile ed e' spesso sbagliato: se qualcosa occupa la
    # 8321 di solito occupa anche la 8322. Un consiglio che non funziona al
    # primo tentativo vale meno di nessun consiglio.
    libera = next((p for p in range(porta + 1, porta + 21)
                   if _chi_occupa(p) is None), porta + 1)
    return f"""
  [!] La porta {porta} e' occupata da un altro programma.

      VESTA non e' partita. Si cambia porta dalle Impostazioni,
      oppure al volo:  vesta.py avvia --porta {libera}
"""


def apri_finestra(indirizzo: str) -> str:
    """
    Apre VESTA come una finestra sua, non come una scheda del browser.

    Edge (e Chrome) hanno una modalita' '--app' che mostra la pagina senza
    barra degli indirizzi, senza schede e con un'icona propria sulla barra
    delle applicazioni: a vederla e' un'applicazione desktop. Costa zero,
    perche' il motore WebView2 e' gia' dentro Windows -- mentre impacchettare
    un Chromium con Electron vorrebbe dire ~150 MB di scarico e 200-300 MB di
    RAM occupata prima ancora di mostrare un pixel. Su un PC datato, che e' il
    vincolo del progetto, e' proprio la parte che non ci si puo' permettere.

    Se non trova ne' Edge ne' Chrome ripiega sul browser predefinito: peggio
    esteticamente, identico come funzionamento.
    """
    candidati = [
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
        / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
        / "Google/Chrome/Application/chrome.exe",
    ]
    profilo = cfgmod.CARTELLA_DATI / "finestra"
    for esclusivo in candidati:
        if not esclusivo.exists():
            continue
        try:
            subprocess.Popen(
                [str(esclusivo), f"--app={indirizzo}",
                 f"--user-data-dir={profilo}", "--window-size=1280,860"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return esclusivo.stem
        except Exception as exc:
            log.warning("finestra con %s fallita: %s", esclusivo.name, exc)
    webbrowser.open(indirizzo)
    return "browser"


def _ip_locale() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _intestazione(config: Config, indirizzo: str) -> str:
    righe = [
        "",
        "  ┌──────────────────────────────────────────────────────────┐",
        "  │  PROJECT VESTA — rilevamento precoce di incendi boschivi │",
        "  └──────────────────────────────────────────────────────────┘",
        f"   postazione   {config.postazione}",
        f"   rilevatore   ONNX su CPU, {config.imgsz}px"
        f"{', tiling ' + str(config.tile_lato) + 'px' if config.tiling else ''}",
        f"   sorgente     {config.sorgente}",
        f"   interfaccia  {indirizzo}",
    ]
    if config.ascolta_lan:
        righe.append(f"   in rete      http://{_ip_locale()}:{config.porta}   "
                     f"(altri PC e telefono)")
        righe.append("   comandi      " + ("protetti da chiave" if config.chiave_accesso
                     else "solo da questo PC: in rete non c'e' chiave impostata"))
    # La riga 'comandi' qui sopra dice gia' la stessa cosa, e nel posto giusto:
    # attaccata all'indirizzo di rete a cui si riferisce.
    for avvertenza in config.avvertenze():
        if config.ascolta_lan and avvertenza.startswith("VESTA e' in rete senza chiave"):
            continue
        righe.append(f"   attenzione   {avvertenza}")
    righe += ["", "   Ctrl+C per chiudere.", ""]
    return "\n".join(righe)


# Le miniature dello storico si ridisegnano a ogni interrogazione: la cache
# evita di rileggere e ricomprimere gli stessi file per sempre. Sono ~4 kB
# l'una, duecento stanno in meno di un megabyte.
_CACHE_MINIATURE: Dict[int, bytes] = {}


def _miniatura(percorso: Path, lato: int = 240) -> Optional[bytes]:
    chiave = hash((str(percorso), percorso.stat().st_mtime_ns, lato))
    if chiave in _CACHE_MINIATURE:
        return _CACHE_MINIATURE[chiave]
    try:
        img = cv2.imread(str(percorso))
        if img is None:
            return None
        if img.shape[1] > lato:
            k = lato / img.shape[1]
            img = cv2.resize(img, (lato, max(1, int(img.shape[0] * k))),
                             interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 72])
        if not ok:
            return None
    except Exception:
        return None
    if len(_CACHE_MINIATURE) > 400:
        _CACHE_MINIATURE.clear()
    _CACHE_MINIATURE[chiave] = buf.tobytes()
    return _CACHE_MINIATURE[chiave]


def _immagine_di_attesa() -> bytes:
    tela = np.full((360, 640, 3), 38, np.uint8)
    cv2.putText(tela, "in attesa del primo fotogramma", (110, 190),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (150, 150, 150), 1, cv2.LINE_AA)
    ok, buf = cv2.imencode(".jpg", tela)
    return buf.tobytes() if ok else b""


def crea_applicazione(config: Optional[Config] = None) -> ApplicazioneVesta:
    configura_log()
    cfgmod.prepara_cartelle()
    return ApplicazioneVesta(config or Config.carica())
