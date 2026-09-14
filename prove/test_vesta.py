#!/usr/bin/env python3
# -*- coding: utf-8 -*-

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
    for i, box in enumerate([(10, 10, 60, 60), (800, 400, 860, 460), (400, 20, 460, 80)]):
        buffer.aggiungi(t0 + timedelta(minutes=i), frame, _R(0.9, box), 0.3)
    assert not filtro.valuta(buffer).confermato, "ha allertato su rilevazioni sparse"
    buffer2 = BufferTemporale()
    for i in range(3):
        buffer2.aggiungi(t0 + timedelta(minutes=i), frame, _R(0.9, (400, 200, 470, 300)), 0.3)
    assert filtro.valuta(buffer2).confermato, "non ha allertato su una zona persistente"


@prova("bbox: esce nelle coordinate del fotogramma, non del buffer di analisi")
def _bbox_coordinate():
    from datetime import datetime
    from vesta.motore import _disegna
    from vesta.temporale import PipelineTemporale

    class _R:
        def __init__(s, c, b):
            s.confidenza = c
            s.rilevamenti = [type("D", (), {"confidenza": c, "bbox": b, "classe": "smoke"})()]

    LATO = 960
    frame = np.zeros((1536, 2048, 3), np.uint8)
    atteso = (1400, 300, 1700, 700)

    pipeline = PipelineTemporale(lato_analisi=LATO, soglia_modello_a=0.3)
    esito = pipeline.passo(datetime(2026, 1, 1, 12, 0), frame, _R(0.9, atteso))

    ottenuta = esito["bbox"]
    assert ottenuta is not None, "la pipeline non ha restituito nessuna bbox"
    scarto = max(abs(a - b) for a, b in zip(ottenuta, atteso))
    assert scarto <= 3, (
        f"bbox nello spazio sbagliato: {ottenuta} invece di ~{atteso} "
        f"(scarto {scarto} px; col difetto usciva "
        f"{tuple(round(v * LATO / 2048) for v in atteso)})")

    assert tuple(esito["forma"]) == frame.shape[:2], (
        f"'forma' non descrive il fotogramma restituito: {esito['forma']}")

    disegnato = _disegna(frame, esito)
    x1, y1, x2, y2 = atteso
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    assert disegnato[y1, cx].any(), "il lato superiore non e' dove doveva essere"
    assert disegnato[cy, x2].any(), "il lato destro non e' dove doveva essere"
    assert not disegnato[cy // 4, cx // 4].any(),         "c'e' del disegno in alto a sinistra: il riquadro e' rimasto rimpicciolito"


@prova("catena completa: cattura -> allerta -> cooldown -> storico")
def _catena():
    import time
    import vesta.motore as motoremod
    from vesta.config import Config, Telecamera
    from vesta.motore import MotoreVesta
    from vesta.rilevatori import costruisci_rilevatore
    c = Config(telecamere=[Telecamera(sorgente="sintetica")],
               soglia_modello_a=0.30, tiling=False,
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
        import shutil
        import time
        from vesta.config import Config, Telecamera
        from vesta.motore import MotoreVesta

        cartella, ignizione = _finestra_figlib()
        immagini = sorted(cartella.glob("*.jpg"))
        finestra = immagini[ignizione:ignizione + 16]
        assert len(finestra) >= 8, "sequenza troppo corta dopo l'ignizione"

        temporanea = Path(os.environ["VESTA_DATI"]) / "incendio-vero"
        shutil.rmtree(temporanea, ignore_errors=True)
        temporanea.mkdir(parents=True)
        for i, f in enumerate(finestra):
            shutil.copy2(f, temporanea / f"{i:03d}.jpg")

        c = Config(telecamere=[Telecamera(sorgente=str(temporanea))],
                   invio_reale=False, persistenza_k=3, persistenza_n=10)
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


@prova("configurazione: una richiesta impossibile viene rifiutata in blocco")
def _config_valida():
    from vesta.config import Config
    c = Config(persistenza_k=3, persistenza_n=10, intervallo_sec=60)

    for impossibile in ({"persistenza_k": 1},
                        {"soglia_modello_a": 5.0},
                        {"intervallo_sec": 0}):
        try:
            c.aggiorna(impossibile)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accettato {impossibile}, non doveva")

    assert c.persistenza_k == 3 and c.soglia_modello_a == Config().soglia_modello_a, \
        "un valore rifiutato ha comunque toccato la configurazione"

    try:
        c.aggiorna({"intervallo_sec": 600})
    except ValueError as exc:
        assert "nessuna allerta" in str(exc), f"messaggio poco chiaro: {exc}"
    else:
        raise AssertionError("accettata una cadenza che rende l'allerta impossibile")

    cambiati = c.aggiorna({"persistenza_k": 4, "persistenza_n": 20})
    assert cambiati == ["persistenza_k", "persistenza_n"], cambiati


@prova("configurazione: un file scritto a mano fuori scala viene riparato e detto")
def _config_ripara():
    from vesta.config import Config
    percorso = Path(os.environ["VESTA_DATI"]) / "config-storto.json"
    percorso.write_text(
        '{"persistenza_k": 1, "soglia_modello_a": 5.0}',
        encoding="utf-8")
    c = Config.carica(percorso)
    assert c.persistenza_k >= 2, "K=1 e' passato: il filtro temporale era spento"
    assert 0.0 < c.soglia_modello_a <= 0.99, c.soglia_modello_a
    assert not c.errori(), c.errori()


@prova("configurazione: le avvertenze dicono quando VESTA e' viva ma muta")
def _config_avvertenze():
    from vesta.config import Config
    testo = " ".join(Config(invio_reale=True, telegram_token="", telegram_chat_id="").avvertenze())
    assert "token" in testo, testo


@prova("storico: l'evidenza si trova per id anche oltre i mille eventi")
def _storico_per_id():
    from datetime import datetime
    from vesta.motore import Storico
    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-per-id.db")
    primo = st.registra({"istante": datetime.now(), "stato": "allerta",
                         "allerta": True, "evidenza": "foto-della-prima-allerta.jpg"})
    with st._connetti() as c:
        c.executemany(
            "INSERT INTO eventi (istante, stato, allerta) VALUES (?, 'in_osservazione', 0)",
            [(datetime.now().isoformat(),) for _ in range(1100)])

    assert not [e for e in st.ultimi(1000) if e["id"] == primo], \
        "la prova non prova niente: il primo evento e' ancora dentro ultimi(1000)"
    trovato = st.per_id(primo)
    assert trovato and trovato["evidenza"] == "foto-della-prima-allerta.jpg", trovato
    assert st.per_id(999999) is None


@prova("archivio: la potatura toglie la diagnostica vecchia e non tocca le allerte")
def _storico_pota():
    from datetime import datetime, timedelta
    from vesta.config import CARTELLA_EVIDENZE
    from vesta.motore import Storico

    CARTELLA_EVIDENZE.mkdir(parents=True, exist_ok=True)
    vecchio = datetime.now() - timedelta(days=100)
    antico = (datetime.now() - timedelta(days=100)).timestamp()

    def foto(nome, invecchiata):
        f = CARTELLA_EVIDENZE / nome
        f.write_bytes(b"finta")
        if invecchiata:
            os.utime(f, (antico, antico))
        return f

    allerta_vecchia = foto("pota-allerta.jpg", True)
    diagnostica_vecchia = foto("pota-diagnostica.jpg", True)
    diagnostica_nuova = foto("pota-recente.jpg", False)
    orfana_vecchia = foto("pota-orfana.jpg", True)
    orfana_nuova = foto("pota-orfana-nuova.jpg", False)

    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-pota.db")
    id_allerta = st.registra({"istante": vecchio, "stato": "allerta", "allerta": True,
                              "evidenza": str(allerta_vecchia)})
    id_vecchia = st.registra({"istante": vecchio, "stato": "in_osservazione",
                              "evidenza": str(diagnostica_vecchia)})
    id_nuova = st.registra({"istante": datetime.now(), "stato": "in_osservazione",
                            "evidenza": str(diagnostica_nuova)})

    tolto = st.pota(60)

    assert st.per_id(id_allerta), "POTATA UN'ALLERTA: sparito il verbale"
    assert allerta_vecchia.exists(), "cancellata la foto di un'allerta"
    assert st.per_id(id_vecchia) is None, "la diagnostica vecchia e' rimasta"
    assert not diagnostica_vecchia.exists(), "la foto della diagnostica vecchia e' rimasta"
    assert st.per_id(id_nuova) and diagnostica_nuova.exists(), "potato dentro la finestra"
    assert not orfana_vecchia.exists(),         "foto orfana mai cancellata: il processo morto fra la foto e la riga la lascia li' per sempre"
    assert orfana_nuova.exists(),         "cancellata una foto appena scritta: la riga poteva essere ancora in volo"

    assert tolto["righe"] == 1 and tolto["file"] == 2, tolto
    assert tolto["byte"] > 0, tolto
    assert st.pota(60)["righe"] == 0, "la seconda potatura ha ricancellato qualcosa"


@prova("storico: la cache del riepilogo non nasconde un'allerta appena entrata")
def _storico_cache():
    from datetime import datetime
    from vesta.motore import Storico
    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-cache.db")
    prima = st.riepilogo(7)
    assert st.riepilogo(7) is prima, "la cache non e' entrata in funzione"
    st.registra({"istante": datetime.now(), "stato": "allerta", "allerta": True})
    dopo = st.riepilogo(7)
    assert dopo["allerte"] == prima["allerte"] + 1, (prima, dopo)


@prova("sorgenti: la fabbrica riconosce quello che le passi")
def _sorgenti():
    from vesta.sorgenti import (SorgenteSintetica, SorgenteTelecamera,
                                costruisci_sorgente)
    assert isinstance(costruisci_sorgente("sintetica"), SorgenteSintetica)
    assert isinstance(costruisci_sorgente("rtsp://x/y"), SorgenteTelecamera)
    assert isinstance(costruisci_sorgente("0"), SorgenteTelecamera)
    assert isinstance(costruisci_sorgente("remota"), SorgenteSintetica), \
        "una sorgente 'remota' stantia non deve far morire l'avvio"


@prova("interfaccia: i limiti dei campi li detta il motore, non la pagina")
def _limiti_una_tabella_sola():
    import re
    from vesta.config import LIMITI, Config

    sorgente = (RADICE / "vesta" / "nativa" / "pagine" / "impostazioni.py"
                ).read_text(encoding="utf-8")

    for riga_n, riga in enumerate(sorgente.splitlines(), 1):
        if "setRange(" in riga:
            assert re.search(r"setRange\(0(\.0)?, 999999(\.0)?\)", riga), (
                f"impostazioni.py:{riga_n}: intervallo scritto a mano ({riga.strip()}). "
                f"Si divergera' di nuovo: li applica _applica_limiti() da "
                f"Config.pubblica()['limiti'].")

    corpo = sorgente[sorgente.index("def _applica_limiti"):]
    corpo = corpo[:corpo.index(chr(10) + "    def ", 1)]
    fuori = (sorgente.count("setMinimum(") + sorgente.count("setMaximum(")
             - corpo.count("setMinimum(") - corpo.count("setMaximum("))
    assert fuori == 0, (
        f"{fuori} chiamate a setMinimum/setMaximum fuori da _applica_limiti: "
        f"e' la seconda tabella che non deve esistere.")

    numerici = set(re.findall(r"self\._(?:intero|reale)\(\s*[\"']([a-z_]+)[\"']",
                              sorgente))
    scoperti = sorted(numerici - set(LIMITI))
    assert not scoperti, (
        f"campi numerici senza limite in config.LIMITI: {scoperti}. "
        f"Restano sul segnaposto 0-999999 e accettano qualunque valore.")

    assert "limiti" in Config().pubblica(), (
        "Config.pubblica() non espone piu' i limiti: _applica_limiti riceve {}")


@prova("notifiche: il messaggio contiene azimut, persistenza e confidenze")
def _notifiche():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram
    n = NotificatoreTelegram(postazione="sez. C.M.")
    testo = n.componi({"istante": datetime(2026, 8, 30, 3, 14), "azimut": 212.4,
                       "conteggio": 4, "minuti_persistenza": 6.0,
                       "confidenza_a": 0.68, "punteggio_b": 0.81})
    for atteso in ("sez. C.M.", "212", "SSO", "4 rilevazioni", "0.68", "0.81"):
        assert atteso in testo, f"manca '{atteso}' nel messaggio"


@prova("configurazione: un file rovinato non fa perdere la calibrazione")
def _config_atomica():
    from vesta.config import Config, Telecamera
    base = Path(os.environ["VESTA_DATI"]) / "prova-atomica"
    base.mkdir(exist_ok=True)
    f = base / "config.json"

    c = Config(postazione="sez. C.M.", telegram_token="segreto",
               telecamere=[Telecamera(azimut_centro=212.0)])
    c.salva(f)
    assert not f.with_name(f.name + ".tmp").exists(), "il file temporaneo e' rimasto li'"
    c.postazione = "sez. C.M. 2"
    c.salva(f)
    riserva = f.with_name(f.name + ".bak")
    assert riserva.exists(), "nessuna copia di riserva dopo il secondo salvataggio"

    f.write_text('{"postazione": "Come', encoding="utf-8")
    riletta = Config.carica(f)
    assert riletta.telegram_token == "segreto", "token perso"
    assert riletta.telecamere[0].azimut_centro == 212.0, "azimut di calibrazione perso"
    assert Config._da_file(f).telecamere[0].azimut_centro == 212.0, \
        "il file non e' stato risanato"


@prova("archivio: le foto degli scarti si campionano, le allerte no")
def _foto_scarti_campionate():
    import threading
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import MotoreVesta, SCARTO_FOTO_MINUTI

    m = MotoreVesta.__new__(MotoreVesta)
    m.config = Config()
    m._ultima_foto_scarto = None
    m._lucchetto = threading.Lock()

    inizio = datetime(2026, 9, 1, 12, 0)
    tenute = sum(1 for i in range(60)
                 if m._vale_una_foto({"stato": "scartato_da_B"},
                                     inizio + timedelta(minutes=i)))
    attese = 60 // SCARTO_FOTO_MINUTI
    assert tenute == attese, f"su un'ora di scarti ne ha tenute {tenute}, attese {attese}"

    assert m._vale_una_foto({"stato": "allerta"}, inizio) is False, \
        "l'allerta non deve essere gestita qui (si salva sempre, a monte)"


@prova("notifiche: quattro messaggi diversi hanno quattro intestazioni diverse")
def _quattro_intestazioni():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram
    n = NotificatoreTelegram(postazione="sez. C.M.")
    base = {"istante": datetime(2026, 8, 30, 3, 14), "confidenza_a": 0.6,
            "punteggio_b": 0.7, "conteggio": 3, "minuti_persistenza": 4.0}
    prime = {
        "allerta": n.componi({**base, "azimut": 10.0}).splitlines()[0],
        "tecnico": n.componi({**base, "avviso_tecnico": "camera muta"}).splitlines()[0],
        "prova": n.componi({**base, "prova": True}).splitlines()[0],
        "battito": n.componi({**base, "battito": "tutto bene"}).splitlines()[0],
        "battito_guasto": n.componi({**base, "battito": "male",
                                     "battito_ok": False}).splitlines()[0],
    }
    assert len(set(prime.values())) == len(prime), f"intestazioni ripetute: {prime}"
    assert "ALLERTA FUMO" in prime["allerta"]
    assert "ALLERTA" not in prime["tecnico"] and "ALLERTA" not in prime["battito"], prime


@prova("notifiche: l'invio non tiene fermo il motore, e l'esito torna nella riga")
def _coda_invio():
    import time
    from vesta.notifiche import CodaInvio, EsitoInvio, NotificatoreTelegram

    class Lento(NotificatoreTelegram):
        def invia(self, evento, immagine=None):
            time.sleep(0.4)
            return EsitoInvio(True, "consegnato")

    coda = CodaInvio(Lento(token="x", chat_id="y", invio_reale=True))
    conclusi = []
    coda.alla_consegna = lambda ev, es: conclusi.append((ev, es))
    coda.avvia()
    try:
        evento = {"id": 7, "dettaglio": "in consegna"}
        t0 = time.monotonic()
        assert coda.accoda(evento), "il deposito e' stato rifiutato"
        deposito = time.monotonic() - t0
        assert deposito < 0.05, f"il motore e' rimasto fermo {deposito:.3f} s"

        scadenza = time.monotonic() + 5
        while not conclusi and time.monotonic() < scadenza:
            time.sleep(0.05)
        assert conclusi, "la consegna non si e' mai conclusa"
        assert conclusi[0][1].consegnato
        assert conclusi[0][0] is evento, "l'esito e' tornato su un altro evento"
    finally:
        coda.ferma()


def _motore_finto(errori: int = 0, ultimo=None, nome: str = "Telecamera 1"):
    return type("MotoreFinto", (), {
        "errori_consecutivi": errori, "ultimo_errore": ultimo, "cicli": 0,
        "telecamera": type("TelecameraFinta", (), {"nome": nome})(),
    })()


@prova("battito: un messaggio al giorno a ora fissa, e non due")
def _battito():
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore
    from vesta.notifiche import CodaInvio, NotificatoreTelegram

    c = Config(battito=True, battito_ora=8)
    m = Supervisore.__new__(Supervisore)
    m._config = c
    m.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-battito.db")
    m.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    m.coda = CodaInvio(m.notificatore)
    m.motori = {"Telecamera 1": _motore_finto()}
    m.memoria_mb = 0.0
    m._memoria_avvio = 0.0
    partiti = []
    m.coda.accoda = lambda ev, immagine=None: partiti.append(ev) or True

    giorno = datetime(2026, 9, 1)
    def battuta(quando, simulato=False):
        prima = len(partiti)
        m._battito_se_e_ora(quando, simulato)
        return len(partiti) - prima

    assert battuta(giorno.replace(hour=7, minute=59)) == 0, "partito prima dell'ora"
    assert battuta(giorno.replace(hour=8)) == 1, "il battito non e' partito"
    assert battuta(giorno.replace(hour=8, minute=1)) == 0, "battito ripetuto"
    assert battuta(giorno.replace(hour=23, minute=59)) == 0, "battito ripetuto"
    assert battuta((giorno + timedelta(days=1)).replace(hour=8)) == 1, "saltato il giorno dopo"
    assert battuta((giorno + timedelta(days=2)).replace(hour=8), simulato=True) == 0

    m.motori = {"Telecamera 1": _motore_finto(47, "timeout RTSP")}
    battuta((giorno + timedelta(days=2)).replace(hour=9))
    assert partiti[-1]["battito_ok"] is False, "battito 'tutto regolare' con la camera muta"
    assert "47" in partiti[-1]["battito"], partiti[-1]["battito"]


@prova("watchdog: la telecamera morta lo ripete, non lo dice una volta sola")
def _watchdog_ripete():
    from vesta.motore import WATCHDOG_RICORDA, WATCHDOG_SOGLIA
    avvisi = [n for n in range(1, 1441)
              if (n - WATCHDOG_SOGLIA) >= 0 and (n - WATCHDOG_SOGLIA) % WATCHDOG_RICORDA == 0]
    assert avvisi[0] == WATCHDOG_SOGLIA, f"il primo avviso non e' alla soglia: {avvisi[:3]}"
    assert len(avvisi) >= 3, f"in un giorno di camera morta avvisa {len(avvisi)} volte"
    assert len(avvisi) <= 8, f"{len(avvisi)} avvisi al giorno sono rumore, non allarme"


@prova("registro: la password della telecamera non compare mai in una riga di log")
def _registro_maschera_credenziali():
    from vesta.config import maschera_credenziali_ovunque

    riga = "INFO sorgente=telecamera rtsp://mario:segretissima@10.0.0.5:554/s1"
    mascherata = maschera_credenziali_ovunque(riga)
    assert "segretissima" not in mascherata, "la password della telecamera esce dal registro!"
    assert "mario:***@" in mascherata, "l'URL non e' stato mascherato, e' stato tolto"


@prova("scatola nera: registra tutto e non ci lascia dentro una password")
def _scatola_nera():
    import json
    from strumenti import scatola_nera as sn

    atteso = "C--Users-Mario-Rossi-Desktop-VESTA"
    trovato = sn.cartella_sessioni(Path(r"C:/Users/Mario Rossi/Desktop/VESTA")).name
    assert trovato == atteso, trovato

    segreti = ('rtsp://vab:CorriereDelFuoco9@192.168.1.9:554/main '
               'e 8123456789:AAF-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx '
               'con "telegram_token": "abcdefgh12345678"')
    pulito = sn.maschera(segreti)
    for perso in ("CorriereDelFuoco9", "AAF-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
                  "abcdefgh12345678"):
        assert perso not in pulito, f"'{perso}' e' uscito in chiaro: {pulito}"
    assert "192.168.1.9" in pulito and "rtsp://vab:" in pulito, \
        f"mascherato troppo, non si capisce piu' di che telecamera si parla: {pulito}"

    finta = Path(os.environ["VESTA_DATI"]) / "sessione-finta.jsonl"
    def riga(**d):
        return json.dumps(d, ensure_ascii=False)
    finta.write_text("\n".join([
        riga(type="user", uuid="u1", timestamp="2026-08-30T10:00:00Z",
             origin={"kind": "human"},
             message={"role": "user", "content": "usa rtsp://a:b@1.2.3.4/x"}),
        "{ questa riga e' rotta",
        riga(type="assistant", uuid="a1", timestamp="2026-08-30T10:01:00Z", message={
            "role": "assistant", "content": [
                {"type": "thinking", "thinking": "ci penso"},
                {"type": "text", "text": "fatto"},
                {"type": "tool_use", "id": "t1", "name": "Bash",
                 "input": {"command": "riga uno\nriga due"}}]}),
        riga(type="user", uuid="u2", timestamp="2026-08-30T10:02:00Z", message={
            "role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": "esito qui"}]}),
        riga(type="user", uuid="u3", timestamp="2026-08-30T10:03:00Z",
             origin={"kind": "task-notification"},
             message={"role": "user", "content": "<task-notification>finito</task-notification>"}),
        riga(type="user", uuid="u1", timestamp="2026-08-30T10:00:00Z",
             origin={"kind": "human"},
             message={"role": "user", "content": "usa rtsp://a:b@1.2.3.4/x"}),
        riga(type="mode", timestamp="2026-08-30T10:04:00Z"),
    ]), encoding="utf-8")

    letta = sn.leggi(finta)
    assert letta["righe_illeggibili"] == 1, "la riga rotta non e' stata contata"
    generi = [e["genere"] for e in letta["eventi"]]
    assert generi == ["richiesta", "ragionamento", "messaggio", "azione", "sistema"], generi
    assert "a:***@" in letta["eventi"][0]["testo"], letta["eventi"][0]["testo"]

    capi = sn.capitoli(letta)
    assert len(capi) == 1, [c["richiesta"] for c in capi]
    assert capi[0]["azioni"] == 1 and capi[0]["risposta"] == "fatto", capi[0]

    azione = next(e for e in letta["eventi"] if e["genere"] == "azione")
    assert azione["esito"] == "esito qui", azione
    assert azione["parametri"].splitlines() == ["command:", "    riga uno", "    riga due"], \
        repr(azione["parametri"])

    pagina = sn.scrivi_html([letta], Path(os.environ["VESTA_DATI"]) / "scatola.html")
    testo = pagina.read_text(encoding="utf-8")
    assert "CorriereDelFuoco9" not in testo
    import re as _re
    esterne = _re.findall(r'(?:src|href)="https?://', testo)
    assert not esterne, f"la pagina chiama {len(esterne)} risorse da internet"


@prova("avvio automatico: il compito e' valido e riavvia VESTA se muore")
def _avvio_automatico():
    import xml.etree.ElementTree as ET
    from strumenti import avvio_automatico as aa

    NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    radice = ET.fromstring(aa.xml_compito())

    esegui = radice.find(".//t:Exec", NS)
    comando = Path(esegui.find("t:Command", NS).text)
    assert comando.exists(), f"il compito punta a un eseguibile che non c'e': {comando}"
    assert comando.name.lower() in ("pythonw.exe", "python.exe", "vesta.exe"), comando.name

    argomenti = esegui.find("t:Arguments", NS).text
    assert argomenti.endswith("avvia"), argomenti
    if argomenti.strip() != "avvia":
        assert Path(argomenti.rsplit(" avvia", 1)[0].strip('"')).exists(), argomenti
    assert Path(esegui.find("t:WorkingDirectory", NS).text).exists()

    # congelata l'exe e' l'eseguibile, e vesta.py non esiste piu' da nessuna parte
    import vesta.percorsi as perc
    vero = perc.congelato
    perc.congelato = lambda: True
    try:
        eseguibile, argomenti, cartella = aa.comando_compito()
        assert argomenti == "avvia", (
            f"congelata il compito passa {argomenti!r}: sono gli argomenti di "
            f"un interprete, e VESTA.exe non li capisce")
        assert eseguibile == Path(sys.executable).resolve()
        assert cartella == eseguibile.parent
    finally:
        perc.congelato = vero

    assert radice.find(".//t:RestartOnFailure/t:Interval", NS) is not None,         "senza RestartOnFailure il compito non riavvia niente: tanto vale un collegamento"
    assert radice.find(".//t:ExecutionTimeLimit", NS).text == "PT0S",         "con un limite di durata Windows ferma VESTA dopo tre giorni"
    assert radice.find(".//t:LogonTrigger", NS) is not None, "nessun innesco: non parte mai"

    vera, aa.RADICE = aa.RADICE, Path("C:/Progetti & Prove/VESTA")
    try:
        ET.fromstring(aa.xml_compito())
    finally:
        aa.RADICE = vera


@prova("vesta.py: l'instradatore non si tira dietro le dipendenze pesanti")
def _instradatore_leggero():
    sorgente = (Path(__file__).resolve().parent.parent / "vesta.py").read_text(encoding="utf-8")
    testa = sorgente.split("\ndef _avvia", 1)[0]
    for pesante in ("import cv2", "import numpy", "import onnxruntime",
                    "import PySide6", "from vesta", "from PySide6"):
        assert pesante not in testa, (
            f"vesta.py importa '{pesante}' in cima: l'installatore non partira' "
            f"su una macchina senza dipendenze")


@prova("tiling: il tempo di analisi mostrato e' quello del fotogramma, non di un tile")
def _tempo_tutti_i_tile():
    import numpy as np
    from vesta.temporale import RilevatoreATile

    class UnTile:
        def __init__(self):
            self.confidenza = 0.0
            self.millisecondi = 40.0
            self.rilevamenti = []

    class FintoRilevatore:
        nome = "finto"
        def analizza(self, ritaglio):
            return UnTile()

    tiler = RilevatoreATile(FintoRilevatore())
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    quanti = len(tiler.tile(frame.shape))
    assert quanti > 1, "senza piu' di un tile questa prova non prova niente"

    esito = tiler.analizza(frame)
    atteso = 40.0 * quanti
    assert abs(esito.millisecondi - atteso) < 0.01, (
        f"su {quanti} tile riporta {esito.millisecondi:.0f} ms invece di {atteso:.0f}: "
        f"l'interfaccia mostra un {quanti}esimo del costo vero")


@prova("memoria: si misura davvero, e la salita si vede nel battito")
def _memoria_processo():
    from vesta.config import Config, memoria_processo_mb
    from vesta.motore import Supervisore

    mb = memoria_processo_mb()
    assert mb > 5.0, (
        f"la memoria del processo risulta {mb} MB: la misura non funziona su "
        f"questa macchina, e una perdita non si vedrebbe mai")

    def righe_battito(adesso_mb, avvio_mb):
        m = Supervisore.__new__(Supervisore)
        m._config = Config()
        m.motori = {"Telecamera 1": _motore_finto()}
        m.memoria_mb = adesso_mb
        m._memoria_avvio = avvio_mb
        registrati = []
        m.storico = type("S", (), {
            "ultimo_istante": lambda self, stato: None,
            "registra": lambda self, evento: registrati.append(evento),
            "riepilogo": lambda self, giorni=7: {"cicli": 1440, "allerte": 0},
        })()
        inviati = []
        m.coda = type("C", (), {"accoda": lambda self, ev, img=None: inviati.append(ev)})()
        from datetime import datetime
        m._battito_se_e_ora(datetime(2026, 9, 1, 9, 0), False)
        assert inviati, "il battito non e' partito"
        return inviati[0]["battito"], inviati[0]["battito_ok"]

    testo, sano = righe_battito(520.0, 480.0)
    assert "520 MB" in testo, f"la memoria non compare nel battito: {testo!r}"
    assert sano is True, "40 MB di assestamento non sono una perdita"

    testo, sano = righe_battito(1400.0, 480.0)
    assert sano is False, "memoria triplicata e +900 MB: il battito deve dirlo"

    testo, sano = righe_battito(90.0, 40.0)
    assert sano is True, "un raddoppio da 40 a 90 MB non e' una perdita"


@prova("dimostrazione: la sorgente finta vive in RAM, non nella configurazione")
def _dimostrazione():
    from vesta.config import Telecamera
    from vesta.motore import MotoreVesta

    m = MotoreVesta.__new__(MotoreVesta)
    m.telecamera = Telecamera(sorgente="rtsp://camera/stream")
    m._sorgente_dimostrazione = "C:/VESTA-dati/figlib/20160604_FIRE_rm-n-mobo-c"
    assert m.telecamera.sorgente == "rtsp://camera/stream", \
        "la dimostrazione ha riscritto la sorgente configurata"


@prova("output: con il registro su file l'avanzamento si vede subito")
def _output_riga_per_riga():
    import subprocess, time

    radice = Path(__file__).resolve().parent.parent
    programma = (
        "import sys, time; "
        f"sys.path.insert(0, r'{radice}'); "
        "from vesta.config import forza_utf8; forza_utf8(); "
        "print('avanzamento 1/30'); "
        "time.sleep(20.0)"
    )
    uscita = Path(os.environ["VESTA_DATI"]) / "prova-buffer.txt"
    with open(uscita, "w", encoding="utf-8") as f:
        proc = subprocess.Popen([sys.executable, "-c", programma], stdout=f, stderr=f)
    try:
        visto = ""
        scadenza = time.monotonic() + 8.0
        while time.monotonic() < scadenza:
            visto = uscita.read_text(encoding="utf-8", errors="replace")
            if "avanzamento" in visto:
                break
            time.sleep(0.25)
        assert "avanzamento" in visto, (
            "un'ora di benchmark scrive su file e non si vede una riga: "
            "l'output e' tornato a essere bufferizzato")
    finally:
        proc.kill()
        proc.wait(timeout=5)


@prova("zone da ignorare: un disegno storto non puo' accecare VESTA")
def _zone_valide():
    from vesta.config import Config, Telecamera

    buona = [[[0.1, 0.1], [0.4, 0.1], [0.4, 0.3], [0.1, 0.3]]]
    assert not Config(telecamere=[Telecamera(zone_ignorate=buona)]).errori(), \
        "un rettangolo normale rifiutato"

    storte = {
        "due soli punti":      [[[0.1, 0.1], [0.4, 0.1]]],
        "fuori inquadratura":  [[[0.1, 0.1], [0.4, 0.1], [2.0, 0.3]]],
        "punto a una sola coordinata": [[[0.1], [0.4, 0.1], [0.4, 0.3]]],
        "non e' nemmeno una lista": "una stringa",
    }
    for che, zone in storte.items():
        assert Config(telecamere=[Telecamera(zone_ignorate=zone)]).errori(), \
            f"accettata una zona {che}"

    from vesta.temporale import MascheraStatica
    m = MascheraStatica(buona)
    assert m.contiene((100, 100, 140, 140), (1000, 1000)) is True, "zona ignorata non copre"
    assert m.contiene((900, 900, 940, 940), (1000, 1000)) is False, "zona ignorata copre troppo"


@prova("fascia: il motore piantato non puo' dire CALMO")
def _fermo_non_e_calmo():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import stato_operativo

    base = {"attivo": True, "intervallo_sec": 60,
            "ultimo_evento": {"esito": "nessun_rilevamento"}, "soglie": {}}

    assert stato_operativo({**base, "fermo_da": 5}).classe == "calmo", (
        "un giro appena concluso deve restare CALMO")
    assert stato_operativo({**base, "fermo_da": 120}).classe == "calmo", (
        "due giri di ritardo sono un giro lento, non un guasto")

    piantato = stato_operativo({**base, "fermo_da": 3600})
    assert piantato.classe == "guasto", (
        f"un'ora senza un fotogramma analizzato e la fascia dice "
        f"{piantato.parola}")
    assert "60" in piantato.spiega, (
        "la spiegazione deve dire da quanto, non solo che qualcosa non va")

    fra_un_ora = (datetime.now() + timedelta(hours=1)).isoformat()
    coperto = stato_operativo({**base, "fermo_da": 3600,
                               "cooldown_fino": fra_un_ora,
                               "ultimo_evento": {"esito": "allerta"}})
    assert coperto.classe == "guasto", (
        f"il cooldown di un motore piantato non scade mai: la fascia resta su "
        f"{coperto.parola} con nessuno che guarda")


@prova("installazione: setup.py non puo' chiedere un modulo che la diagnostica non pubblica")
def _setup_e_diagnostica_daccordo():
    import re
    from vesta.config import diagnostica

    sorgente = (RADICE / "strumenti" / "setup.py").read_text(encoding="utf-8")
    chiavi = set(re.findall(r"""d\["moduli"\]\["([^"]+)"\]""", sorgente))
    assert chiavi, "nessuna chiave letta da setup.py: la regex non trova piu' niente"

    pubblicate = set(diagnostica()["moduli"])
    orfane = chiavi - pubblicate
    assert not orfane, (
        f"setup.py chiede {sorted(orfane)} a diagnostica(), che pubblica "
        f"{sorted(pubblicate)}: verifica() muore con KeyError e l'installazione "
        f"si ferma prima di scaricare qualsiasi cosa")


@prova("ultimo errore: il motivo del guasto non porta fuori la password")
def _ultimo_errore_mascherato():
    import threading
    from datetime import datetime
    from vesta.config import Config
    from vesta.motore import MotoreVesta, Storico, Supervisore
    from vesta.notifiche import CodaInvio, NotificatoreTelegram
    from vesta.sorgenti import SorgenteTelecamera

    url = "rtsp://vigile:Segret0Vero@192.168.1.64:554/Streaming/Channels/101"

    m = MotoreVesta.__new__(MotoreVesta)
    m.ultimo_errore = f"cv2.error: OpenCV(4.9.0) non riesce ad aprire {url}"
    assert "Segret0Vero" not in (m.ultimo_errore or ""), (
        f"la password esce dal motore: {m.ultimo_errore}")
    assert "192.168.1.64" in m.ultimo_errore, (
        "mascherato troppo: senza l'indirizzo il messaggio non aiuta piu' "
        "nessuno a capire quale telecamera e' muta")

    s = SorgenteTelecamera.__new__(SorgenteTelecamera)
    s.nome = "telecamera"
    s.catture_fallite = 3
    s.ultimo_errore = f"OSError: timeout su {url}"
    assert "Segret0Vero" not in s.stato()["ultimo_errore"], s.stato()

    sup = Supervisore.__new__(Supervisore)
    sup._config = Config(battito=True, battito_ora=8)
    sup.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-segreto.db")
    sup.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    sup.coda = CodaInvio(sup.notificatore)
    sup.motori = {"Telecamera 1": _motore_finto(5, m.ultimo_errore)}
    sup.memoria_mb = 0.0
    sup._memoria_avvio = 0.0
    partiti = []
    sup.coda.accoda = lambda ev, immagine=None: partiti.append(ev) or True
    sup._battito_se_e_ora(datetime(2026, 9, 1, 8), False)
    assert partiti, "il battito non e' partito: la prova non sta guardando niente"
    assert "Segret0Vero" not in partiti[-1]["battito"], partiti[-1]["battito"]


@prova("fascia: un'anteprima congelata non puo' passare per fresca")
def _anteprima_ferma_e_un_guasto():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import stato_operativo

    ora = datetime(2026, 9, 1, 8, 0, 0)
    base = {"attivo": True, "intervallo_sec": 60, "adesso": ora.isoformat(),
            "fermo_da": 5, "ultimo_evento": {"esito": "nessun_rilevamento"}, "soglie": {}}

    fresca = stato_operativo({**base, "anteprima_ora": (ora - timedelta(seconds=30)).isoformat()})
    assert fresca.classe == "calmo", (
        f"un'anteprima di trenta secondi fa e' normale, non {fresca.parola}")

    vecchia = stato_operativo({**base, "anteprima_ora": (ora - timedelta(minutes=30)).isoformat()})
    assert vecchia.classe == "guasto", (
        f"il ciclo gira ma la foto e' di mezz'ora fa e la fascia dice {vecchia.parola}")
    assert "30" in vecchia.spiega, (
        "la spiegazione deve dire da quanto l'immagine e' ferma")

    assert stato_operativo(base).classe == "calmo", (
        "senza nessuna anteprima ancora scattata non si puo' gridare al guasto")


@prova("anteprima: se la codifica fallisce l'ora non avanza")
def _anteprima_fallita_non_muove_l_ora():
    from datetime import datetime
    from vesta.motore import MotoreVesta

    m = MotoreVesta.__new__(MotoreVesta)
    m.ultimo_jpeg = b"vecchio"
    m.ultimo_jpeg_ora = datetime(2026, 9, 1, 8, 0, 0)
    m.anteprima_fallita = 0

    # frame senza .shape: imencode non ci arriva nemmeno
    m._aggiorna_anteprima(object(), None, datetime(2026, 9, 1, 9, 0, 0))

    assert m.ultimo_jpeg_ora == datetime(2026, 9, 1, 8, 0, 0), (
        "l'ora e' avanzata su un'anteprima mai aggiornata: la finestra direbbe "
        "che la foto e' di adesso")
    assert m.ultimo_jpeg == b"vecchio", "l'immagine vecchia non va persa, va solo datata bene"
    assert m.anteprima_fallita == 1, "il fallimento deve restare contato"

    # l'ora si scrive in UN posto solo: un chiamante che la timbra da se' rifa' il difetto
    righe = (RADICE / "vesta" / "motore.py").read_text(encoding="utf-8").splitlines()
    scritture = [i for i, r in enumerate(righe)
                 if r.strip().startswith("self.ultimo_jpeg_ora =")]
    assert len(scritture) == 1, (
        f"ultimo_jpeg_ora e' assegnata in {len(scritture)} punti: deve restare uno solo, "
        f"dentro _aggiorna_anteprima (righe {[i + 1 for i in scritture]})")
    apre = max(i for i, r in enumerate(righe) if r.startswith("    def ") and i < scritture[0])
    assert "_aggiorna_anteprima" in righe[apre], (
        f"ultimo_jpeg_ora viene scritta dentro {righe[apre].strip()}: "
        f"cosi' l'ora avanza anche quando l'anteprima non si aggiorna")


@prova("segnalazione a mano: si marca anche senza mouse")
def _marcatura_da_tastiera():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import cv2
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.nativa.stile import palette_preferita
    from vesta.nativa.widget.cornice import Cornice

    cornice = Cornice(palette_preferita())
    cornice.resize(640, 400)
    cornice.show()
    app.processEvents()
    ok, buffer = cv2.imencode(".jpg", np.zeros((360, 640, 3), np.uint8))
    assert ok
    cornice.imposta_jpeg(buffer.tobytes(), "")
    app.processEvents()

    def freccia(tasto, modificatori=Qt.NoModifier):
        cornice.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, tasto, modificatori))

    cornice.inizia_marcatura()
    assert cornice.rettangolo_normalizzato() is None, (
        "il rettangolo compare da solo: Invia si accenderebbe senza che nessuno abbia marcato")

    freccia(Qt.Key_Right)
    primo = cornice.rettangolo_normalizzato()
    assert primo is not None, "da tastiera non si riesce a far comparire il rettangolo"

    for _ in range(200):
        freccia(Qt.Key_Right)
    x1, y1, x2, y2 = cornice.rettangolo_normalizzato()
    assert x2 <= 1.0 and x1 >= 0.0, f"il rettangolo esce dall'immagine: {(x1, y1, x2, y2)}"
    assert round(x2 - x1, 4) == round(primo[2] - primo[0], 4), (
        "spostandolo contro il bordo il rettangolo si e' deformato")

    largo_prima = cornice.rettangolo_normalizzato()[2] - cornice.rettangolo_normalizzato()[0]
    freccia(Qt.Key_Left)
    freccia(Qt.Key_Right, Qt.ShiftModifier)
    r = cornice.rettangolo_normalizzato()
    assert r[2] - r[0] > largo_prima, "Maiusc+freccia non allarga il rettangolo"
    assert r[2] <= 1.0, f"allargandolo il rettangolo esce dall'immagine: {r}"

    cornice.ferma_marcatura()
    assert cornice.rettangolo_normalizzato() is None
    cornice.close()


@prova("riavvio: le chiavi pesanti devono esistere davvero")
def _chiavi_pesanti_vive():
    from vesta.config import Config
    from vesta.motore import CHIAVI_PESANTI

    campi = set(Config.__dataclass_fields__)
    morte = sorted(CHIAVI_PESANTI - campi)
    assert not morte, (
        f"CHIAVI_PESANTI nomina campi che Config non ha piu': {morte}. "
        f"Restano li' a far credere che qualcosa imponga un riavvio del motore, "
        f"e non riavviano niente")


@prova("fascia: non cambia altezza mentre la si legge")
def _fascia_altezza_costante():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.nativa.stato import Operativo
    from vesta.nativa.stile import palette_preferita
    from vesta.nativa.widget.fascia_stato import FasciaStato

    fascia = FasciaStato(palette_preferita())
    fascia.resize(900, 0)
    fascia.show()
    app.processEvents()

    casi = [
        Operativo("calmo", "CALMO", "nessun fumo persistente nel settore sorvegliato"),
        Operativo("fermo", "FERMO", "la vigilanza non e' in corso — premi Avvia vigilanza"),
        Operativo("guasto", "GUASTO",
                  "la vigilanza e' piantata: nessun fotogramma analizzato da 60 minuti. "
                  "Quello che vedi qui sotto e' vecchio di altrettanto."),
        Operativo("guasto", "GUASTO", "la telecamera non risponde: " + "errore lunghissimo " * 40),
    ]
    altezze = []
    for op in casi:
        fascia.aggiorna(op, "12:00")
        app.processEvents()
        altezze.append(fascia.sizeHint().height())

    assert len(set(altezze)) == 1, (
        f"la fascia cambia altezza fra uno stato e l'altro ({altezze}): la foto qui "
        f"sotto si sposta proprio mentre l'utente legge la spiegazione")

    fascia.aggiorna(casi[-1], "12:00")
    app.processEvents()
    assert fascia._spiega.text().endswith("…"), (
        "un errore senza fine non viene tagliato: sfonda la fascia")
    assert fascia._spiega.toolTip() == casi[-1].spiega, (
        "il testo tagliato deve restare leggibile per intero da qualche parte")
    fascia.close()


@prova("comandi: il segnale del worker non puo' morire prima di arrivare")
def _worker_non_si_perde_per_strada():
    import gc
    from PySide6.QtCore import QCoreApplication, QThreadPool, QTimer

    app = QCoreApplication.instance() or QCoreApplication([])
    from vesta.nativa.lavoro import ComandoWorker

    arrivati = []
    worker = ComandoWorker(lambda: "fatto")
    worker.segnali.finito.connect(arrivati.append)
    QThreadPool.globalInstance().start(worker)
    # QThreadPool distrugge il QRunnable a fine run(): se nessuno lo tiene, il
    # segnale in coda muore con lui e chi lo aspettava resta spento per sempre
    del worker
    gc.collect()

    QThreadPool.globalInstance().waitForDone(5000)
    QTimer.singleShot(300, app.quit)
    app.exec()

    assert arrivati == ["fatto"], (
        "il segnale finito non e' arrivato: i bottoni dell'interfaccia restano "
        "spenti e l'unico rimedio e' riaprire il programma")


@prova("segnalazione a mano: parte anche con le notifiche sospese")
def _segnalazione_manuale():
    import cv2
    import numpy as np
    from vesta.config import Config
    from vesta.motore import MotoreVesta

    scena = np.full((360, 640, 3), 90, np.uint8)
    ok, buf = cv2.imencode(".jpg", scena)
    assert ok

    config = Config()
    config.pausa_admin = True
    config.telecamere[0].fov_gradi = 90.0
    config.telecamere[0].azimut_centro = 180.0
    motore = MotoreVesta(config)

    accodati = []
    motore.coda.accoda = lambda evento, immagine=None: accodati.append((evento, immagine))
    registrati = []
    motore._registra = lambda evento: registrati.append(evento)
    motore._salva_evidenza = lambda frame, esito, adesso: None

    esito = motore.segnala_a_mano((0.25, 0.30, 0.45, 0.70), buf.tobytes())

    assert accodati, ("la pausa amministrativa ha fermato una segnalazione fatta a "
                      "mano: la pausa vale per il sistema automatico, non per chi preme")
    evento = accodati[0][0]
    assert evento["manuale"] is True and evento["allerta"] is True
    assert evento["stato"] == "allerta_manuale", evento["stato"]
    assert evento["bbox"] == (160, 108, 288, 252), evento["bbox"]
    # centro in x a 224/640 = 0.35, cioe' 0.15 a sinistra del centro: 180 - 13.5
    assert abs(evento["azimut"] - 166.5) < 0.1, evento["azimut"]
    assert registrati, "una segnalazione manuale deve restare nello storico"
    assert motore.cooldown_fino is not None, (
        "dopo un'allerta manuale il cooldown deve scattare, o la rete ripete subito")

    for storto in ((0.5, 0.5, 0.5, 0.5), (0.2, 0.2, 0.2001, 0.9)):
        try:
            motore.segnala_a_mano(storto, buf.tobytes())
        except RuntimeError:
            pass
        else:
            raise AssertionError(f"rettangolo {storto} accettato: e' troppo piccolo")


@prova("segnalazione a mano: nessuno la puo' scambiare per una rilevazione della rete")
def _segnalazione_manuale_si_dichiara():
    import cv2
    import numpy as np
    from datetime import datetime
    from vesta.motore import _disegna
    from vesta.notifiche import NotificatoreTelegram

    testo = NotificatoreTelegram(postazione="VAB sez. C.M.").componi({
        "istante": datetime(2026, 9, 4, 14, 0), "manuale": True, "azimut": 212.4,
        "confidenza_a": 0.0, "punteggio_b": 0.0, "conteggio": 0})
    assert "A MANO" in testo.upper(), testo
    assert "operatore" in testo, testo
    assert "Confidenza" not in testo, (
        "una segnalazione manuale non ha punteggi della rete: mostrarli la "
        "farebbe passare per una rilevazione automatica")

    scena = np.full((200, 400, 3), 0, np.uint8)
    a_mano = _disegna(scena, {"bbox": (50, 50, 150, 150), "manuale": True})
    rete = _disegna(scena, {"bbox": (50, 50, 150, 150)})
    assert tuple(int(v) for v in a_mano[50, 100]) == (40, 210, 250), (
        f"il riquadro tracciato a mano deve essere giallo, non {a_mano[50, 100]}")
    assert not np.array_equal(a_mano[50, 100], rete[50, 100]), (
        "a mano e rete disegnano dello stesso colore: nella foto non si "
        "distingue chi ha segnato la zona")


@prova("exe: i percorsi, la revisione incisa e i pesi del pacchetto")
def _percorsi_congelati():
    import sys
    from pathlib import Path
    from vesta import percorsi

    assert not percorsi.congelato(), "da sorgente non siamo congelati"
    assert percorsi.risorsa("vesta/nativa/risorse").is_dir(), (
        "risorsa() non trova le risorse dell'interfaccia da sorgente: "
        "congelata l'interfaccia partirebbe senza icona ne' frecce")
    assert percorsi.pesi_inclusi() is None, "da sorgente non ci sono pesi nel pacchetto"

    # _MEIPASS e' l'unica cosa che PyInstaller garantisce: se risorsa() non lo
    # legge, nel pacchetto ogni percorso punta all'albero di sviluppo che non c'e'
    finto = Path(os.environ["VESTA_DATI"]) / "finto-meipass"
    (finto / percorsi.CARTELLA_PESI_INCLUSI).mkdir(parents=True, exist_ok=True)
    (finto / percorsi.CARTELLA_PESI_INCLUSI / "best.onnx").write_bytes(b"x")
    sys._MEIPASS = str(finto)
    sys.frozen = True
    try:
        assert percorsi.congelato()
        assert percorsi.risorsa("qualunque") == finto / "qualunque", percorsi.risorsa("qualunque")
        trovati = percorsi.pesi_inclusi()
        assert trovati == finto / percorsi.CARTELLA_PESI_INCLUSI / "best.onnx", trovati
    finally:
        del sys._MEIPASS
        del sys.frozen

    # la scatola nera esiste per dire QUALE VESTA ha prodotto un evento: senza
    # .git nel pacchetto, la revisione la incide la build
    import vesta.config as cfgmod
    modulo = type(sys)("vesta._inciso")
    modulo.REVISIONE = "abc1234"
    sys.modules["vesta._inciso"] = modulo
    try:
        assert cfgmod.revisione() == "abc1234", (
            f"revisione() ignora l'incisione della build e risponde "
            f"{cfgmod.revisione()!r}: nel pacchetto sarebbe None")
    finally:
        del sys.modules["vesta._inciso"]


@prova("exe: da sorgente la revisione e' quella della .git, non di una build vecchia")
def _revisione_non_stantia():
    import subprocess
    import vesta.config as cfgmod

    radice = Path(cfgmod.__file__).resolve().parent.parent
    # il confronto coi valori non basta: un file inciso da una build pulita
    # all'HEAD di oggi direbbe la cosa giusta, e comincerebbe a mentire al
    # commit dopo. Da sorgente quel file non deve proprio esserci
    inciso = radice / "vesta" / "_inciso.py"
    assert not inciso.exists(), (
        f"{inciso} e' rimasto da una compilazione, e revisione() lo preferisce "
        "alla .git: da adesso ogni evento di questo albero viene attribuito alla "
        "revisione di quella build. Siccome il file e' in .gitignore non lo vede "
        "nemmeno git status. Cancellalo.")

    # .exists() e non .is_dir(): dentro un git worktree .git e' un file
    if not (radice / ".git").exists():
        return
    try:
        testa = subprocess.run(["git", "rev-parse", "HEAD"], cwd=radice, timeout=20,
                               capture_output=True, text=True).stdout.strip()[:7]
    except (OSError, subprocess.SubprocessError):
        return
    if not testa:
        return
    detto = cfgmod.revisione()
    assert detto == testa, (
        f"revisione() dice {detto!r} ma la .git dice {testa!r}")


@prova("exe: il controllo del pacchetto morde davvero")
def _controllo_pacchetto():
    from strumenti.impacchetta import _coda, guasti_del_pacchetto

    # quando il pacchetto muore, il motivo e' nell'ULTIMA riga che ha stampato
    assert _coda("prima\nin mezzo\nultima", righe=2) == "in mezzo / ultima", \
        _coda("prima\nin mezzo\nultima", righe=2)
    assert "non ha detto niente" in _coda(""), _coda("")
    sporca = _coda("rtsp://tizio:parolasegreta@10.0.0.5/s non raggiungibile")
    assert "parolasegreta" not in sporca, (
        f"la coda dell'errore non passa dalla maschera: {sporca}")

    uscita = Path(os.environ["VESTA_DATI"]) / "finto-dist"
    dentro = uscita / "_internal" / "pesi" / "best.onnx"
    dentro.parent.mkdir(parents=True, exist_ok=True)
    dentro.write_bytes(b"x")
    sano = {"vesta": "9.9.9-alpha", "revisione": "abc1234", "pesi": str(dentro),
            "moduli": {"opencv": "5.0.0", "requests": "2.34.2"}}

    def _guasti(**cambia):
        return guasti_del_pacchetto({**sano, **cambia}, "abc1234", "9.9.9-alpha", uscita)

    assert _guasti() == [], f"un pacchetto sano viene bocciato: {_guasti()}"
    assert _guasti(revisione="ffffff0"), (
        "una revisione diversa da quella incisa passa il controllo: il pacchetto "
        "spedito direbbe di venire da un commit che non e' il suo")
    assert _guasti(vesta="1.0.0"), "una versione sbagliata passa il controllo"
    assert _guasti(pesi=""), (
        "un pacchetto senza pesi passa il controllo: il rilevatore sarebbe finto "
        "e la finestra sembrerebbe sorvegliare")
    assert _guasti(pesi=str(uscita.parent / "altrove" / "best.onnx")), (
        "pesi fuori dal pacchetto passano il controllo: sulla macchina di chi lo "
        "riceve quel percorso non esiste")
    assert _guasti(moduli={"opencv": "5.0.0", "requests": None}), (
        "un modulo mancante passa il controllo")


@prova("exe: i pesi del pacchetto si usano per ultimi, non al posto degli altri")
def _pesi_pacchetto_per_ultimi():
    from pathlib import Path
    import vesta.config as cfgmod
    from vesta import percorsi
    from vesta.config import Config
    from vesta.config import percorso_pesi_configurati

    banco = Path(os.environ["VESTA_DATI"]) / "ordine-pesi"
    inclusi = banco / "pacchetto" / "best.onnx"
    scaricati = banco / "scaricati" / "rapid-raccoon" / "onnx_cpu.tar.gz"
    personali = banco / "miei" / "riallenato.onnx"
    for f in (inclusi, scaricati, personali):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")

    vera_cartella, vera_funzione = cfgmod.CARTELLA_PESI, percorsi.pesi_inclusi
    cfgmod.CARTELLA_PESI = banco / "vuota"
    percorsi.pesi_inclusi = lambda: inclusi
    try:
        config = Config(pesi="rapid-raccoon", pesi_personali="")
        assert percorso_pesi_configurati(config) == inclusi, (
            "senza altri pesi l'exe non ripiega su quelli del pacchetto: il "
            "rilevatore diventa finto e la finestra sembra sorvegliare")

        # chi si riallena la rete non deve ricompilare niente: i pesi del
        # pacchetto sono l'ultima spiaggia, non la prima scelta
        cfgmod.CARTELLA_PESI = scaricati.parent.parent
        assert percorso_pesi_configurati(config) == scaricati, (
            "i pesi del pacchetto scavalcano quelli scaricati in VESTA-dati: "
            "aggiornare la rete non servirebbe a niente finche' non si ricompila")

        config.pesi_personali = str(personali)
        assert percorso_pesi_configurati(config) == personali, (
            "i pesi personali non vincono piu' su niente")
    finally:
        cfgmod.CARTELLA_PESI = vera_cartella
        percorsi.pesi_inclusi = vera_funzione


@prova("exe: senza i pesi la fascia non puo' dire CALMO")
def _finto_non_dice_calmo():
    from vesta.nativa.stato import stato_operativo

    base = {"attivo": True, "intervallo_sec": 60, "ultimo_evento": {},
            "adesso": "2026-09-12T12:00:00"}
    sano = stato_operativo(dict(base))
    assert sano.parola == "CALMO", f"la prova parte da uno stato sbagliato: {sano.parola}"

    finto = stato_operativo(dict(base, finto=True))
    assert finto.parola != "CALMO", (
        "con il modello finto la fascia dice ancora CALMO: dentro l'exe non "
        "c'e' nessuna console che legga l'avviso, e chi guarda crede che VESTA "
        "stia sorvegliando")
    assert finto.classe == "guasto", finto.classe
    assert "non sta sorvegliando" in finto.spiega.lower(), finto.spiega


@prova("banco: dice chi ha fermato l'allerta, e scrive man mano invece che alla fine")
def _banco_diagnostico_e_progressivo():
    import csv, os
    from pathlib import Path
    from strumenti.benchmark_completo import COLONNE, ScrittoreProgressivo, percorso_parametri
    from strumenti.collauda import misura

    esiti = [
        {"minuto": 0, "allerta": False, "stato": "in_osservazione", "conteggio": 0},
        {"minuto": 1, "allerta": False, "stato": "oggetto_fermo", "conteggio": 6},
        {"minuto": 2, "allerta": False, "stato": "scartato_da_B", "conteggio": 6},
        {"minuto": 3, "allerta": False, "stato": "oggetto_fermo", "conteggio": 6},
        {"minuto": 4, "allerta": True, "stato": "allerta", "conteggio": 6},
    ]
    m = misura(esiti, ignizione=2)
    assert (m["scartati_fermo"], m["scartati_da_B"]) == (2, 1), (
        f"gli scarti non sono contati: {m['scartati_fermo']}, {m['scartati_da_B']} -- "
        f"senza questi, un peggioramento dice che c'e' ma non di chi e' la colpa")
    assert m["ritardo_minuti"] == 2 and m["rilevato"]

    # un giro dura due ore: se il CSV esce solo alla fine, un crash le butta via
    percorso = Path(os.environ["VESTA_DATI"]) / "banco-progressivo.csv"
    scrittore = ScrittoreProgressivo(percorso, {"persistenza_k": 6})
    try:
        scrittore({"sequenza": "prima", "ritardo_minuti": 3, "scartati_fermo": 2})
        righe = list(csv.DictReader(open(percorso, newline="", encoding="utf-8")))
        assert [r["sequenza"] for r in righe] == ["prima"], (
            "la riga non e' ancora su disco a giro aperto: il CSV si scrive "
            "solo alla fine e un crash costa tutto il calcolo")
        assert righe[0]["scartati_fermo"] == "2"
    finally:
        scrittore.chiudi()
    assert percorso_parametri(percorso).exists(), "i parametri non sono stati salvati"
    for colonna in ("scartati_fermo", "scartati_da_B", "confermati"):
        assert colonna in COLONNE, f"{colonna} non e' fra le colonne del banco"


@prova("impostazioni: i valori di fabbrica si possono rimettere in un colpo")
def _valori_provati_si_rimettono():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.nativa.finestra import MainWindow
    from vesta.nativa.pagine.impostazioni import VALORI_PROVATI
    from vesta.nativa.stile import carica_tipografia

    # la configurazione che aveva la postazione la sera del cespuglio: una
    # config.json gia' scritta non riceve mai un valore predefinito nuovo
    fabbrica = Config()
    sbandata = Config(telecamere=[Telecamera(nome="Nord", sorgente="sintetica")],
                      soglia_modello_a=0.05, persistenza_k=3)
    finestra = MainWindow(Supervisore(sbandata), carica_tipografia())
    app.processEvents()
    imp = finestra._pagina_impostazioni
    assert imp._campi["soglia_modello_a"].value() == 0.05, "la pagina non mostra il valore vero"

    imp._valori_provati()
    for nome in VALORI_PROVATI:
        assert imp._campi[nome].value() == getattr(fabbrica, nome), (
            f"{nome} e' rimasto a {imp._campi[nome].value()} invece di "
            f"{getattr(fabbrica, nome)}: il pulsante non serve a niente")
    assert "0.05" in imp._esito.text() or "0,05" in imp._esito.text(), (
        f"il pulsante non dice che cosa ha cambiato: {imp._esito.text()!r}")

    finestra.close()


@prova("guida: i capitoli non saltano un numero")
def _guida_numerata():
    import re
    from vesta.nativa.guida_contenuto import sezioni_html
    from vesta.nativa.stile import palette_preferita

    sezioni = sezioni_html(palette_preferita())
    numeri = []
    for ancora, _etichetta, html in sezioni:
        titolo = re.search(r"<h3>.*?</a>\s*(\d+)\.", html, re.S)
        assert titolo, f"il capitolo {ancora} non comincia con il suo numero"
        numeri.append(int(titolo.group(1)))
    atteso = list(range(1, len(sezioni) + 1))
    assert numeri == atteso, (
        f"i capitoli della guida sono numerati {numeri}: chi legge trova un "
        f"salto e crede di essersi perso un pezzo")


@prova("storico: ogni stato che il motore sa scrivere ha un nome in italiano")
def _stati_tutti_etichettati():
    import re
    from pathlib import Path
    from vesta.nativa.stato import ETICHETTE_EVENTO, etichetta_evento

    radice = Path(__file__).resolve().parent.parent / "vesta"
    sorgente = "".join((radice / f).read_text(encoding="utf-8")
                       for f in ("temporale.py", "motore.py"))
    stati = set()
    for schema in (r'_esito\(\s*"([A-Za-z_]+)"',
                   r'"stato":\s*"([A-Za-z_]+)"',
                   r'\["stato"\]\s*=\s*"([A-Za-z_]+)"'):
        stati |= set(re.findall(schema, sorgente))

    # "fermo" non finisce nello storico: e' lo stato del motore in istantanea(),
    # e lo rende stato_operativo() dal campo attivo, non etichetta_evento()
    senza = sorted(stati - set(ETICHETTE_EVENTO) - {"fermo"})
    assert not senza, (
        f"questi stati finiscono nella tabella dello storico senza etichetta e "
        f"si leggono come identificatori grezzi: {senza}")

    testo, classe = etichetta_evento({"stato": "allerta_manuale"})
    assert classe == "allerta", (
        f"una segnalazione a mano si colora '{classe}': nello storico la "
        f"chiamata di un volontario non puo' sembrare un'osservazione qualsiasi")
    assert "MANO" in testo.upper(), testo


def _pipeline_che_B_boccia(scadenza, n=10, fermo=False, statico=False):
    import numpy as np
    from vesta.temporale import PipelineTemporale, EsitoTemporale
    pipe = PipelineTemporale(lato_analisi=480, soglia_modello_a=0.3,
                             k=2, n=n, scadenza_verifica=scadenza)
    pipe.verificatore.verifica = lambda *a, **k: EsitoTemporale(
        0.0, {}, "bocciata per prova", statico=statico)
    frame = np.zeros((480, 854, 3), np.uint8)

    class _R:
        # il pennacchio CRESCE, come fa il fumo vero: un riquadro identico a se
        # stesso e' un sasso, e la pipeline lo scarta prima di arrivare a B
        passo = 0

        def __init__(self, visto):
            su = 0 if fermo else _R.passo * 8
            _R.passo += 1
            self.confidenza = 0.9 if visto else 0.0
            bbox = (300 - su // 4, 150 - su, 420 + su // 4, 260)
            self.rilevamenti = ([type("D", (), {"confidenza": 0.9, "bbox": bbox,
                                                "classe": "smoke"})()] if visto else [])
    return pipe, frame, _R


@prova("verifica fisica: il veto scade, il fumo persistente passa lo stesso")
def _veto_scade():
    from datetime import datetime, timedelta
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=3)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.passo(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(6)]
    assert "allerta_per_scadenza" in stati, (
        f"B ha vietato per sempre nonostante la persistenza: {stati}")
    primo = stati.index("allerta_per_scadenza")
    assert stati[:primo].count("scartato_da_B") == 2, (
        f"la scadenza non ha aspettato 3 cicli confermati: {stati}")


@prova("verifica fisica: a scadenza zero il veto resta assoluto")
def _veto_assoluto():
    from datetime import datetime, timedelta
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=0)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.passo(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(8)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"scadenza_verifica_b=0 doveva lasciare il veto assoluto: {set(stati)}")


@prova("verifica fisica: il contatore riparte se la persistenza cade")
def _contatore_riparte():
    from datetime import datetime, timedelta
    # finestra corta: due minuti senza rilevazione e la persistenza cade davvero
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=3, n=2)
    t0 = datetime(2026, 1, 1, 12, 0)
    sequenza = [True, True, False, False, True, True]
    esiti = [pipe.passo(t0 + timedelta(minutes=i), frame, _R(v))
             for i, v in enumerate(sequenza)]
    stati = [e["stato"] for e in esiti]
    assert stati[3] == "in_osservazione", (
        f"la persistenza non e' caduta con la finestra corta: {stati}")
    assert esiti[3]["consecutivi"] == 0, "il contatore non si e' azzerato"
    assert not any(s.startswith("allerta") for s in stati), (
        f"il contatore ha continuato a contare attraverso il buco: {stati}")


@prova("verifica fisica: un'allerta senza B lo dichiara a chi la riceve")
def _allerta_dichiarata():
    from datetime import datetime, timedelta
    from vesta.notifiche import NotificatoreTelegram
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=2)
    t0 = datetime(2026, 1, 1, 12, 0)
    esito = None
    for i in range(5):
        e = pipe.passo(t0 + timedelta(minutes=i), frame, _R(True))
        if e["stato"] == "allerta_per_scadenza":
            esito = e
            break
    assert esito is not None, "nessuna allerta per scadenza da esaminare"
    assert esito["b_daccordo"] is False, "l'allerta si spaccia per confermata da B"

    testo = NotificatoreTelegram(postazione="prova").componi(esito)
    assert "verifica fisica non ha confermato" in testo, (
        f"il messaggio non distingue le due allerte: {testo}")


@prova("piu' telecamere: un config.json di prima non perde la telecamera")
def _migrazione_telecamera_unica():
    import json
    from vesta.config import Config

    f = Path(os.environ["VESTA_DATI"]) / "prova-migrazione.json"
    f.write_text(json.dumps({
        "postazione": "sez. C.M. - sede",
        "sorgente": "rtsp://vigile:Segret0@10.0.0.7:554/s1",
        "fov_gradi": 90.0, "azimut_centro": 212.0,
        "zone_ignorate": [[[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]],
    }), encoding="utf-8")

    c = Config.carica(f)
    assert len(c.telecamere) == 1, f"telecamere dopo la migrazione: {c.telecamere}"
    t = c.telecamere[0]
    assert t.sorgente == "rtsp://vigile:Segret0@10.0.0.7:554/s1", "sorgente persa"
    assert (t.fov_gradi, t.azimut_centro) == (90.0, 212.0), "calibrazione persa"
    assert len(t.zone_ignorate) == 1, "zone da ignorare perse"
    assert "Segret0" not in json.dumps(c.pubblica()), (
        f"la password RTSP esce dalla configurazione pubblica: {c.pubblica()}")


@prova("piu' telecamere: due nomi uguali, o nessuna accesa, non passano")
def _telecamere_sbagliate():
    from vesta.config import MAX_TELECAMERE, Config, Telecamera

    doppie = Config(telecamere=[Telecamera(nome="Nord", sorgente="0"),
                                Telecamera(nome="Nord", sorgente="1")])
    assert doppie.errori(), (
        "due telecamere con lo stesso nome: lo storico e le notifiche non "
        "saprebbero piu' di chi parlano")

    spente = Config(telecamere=[Telecamera(nome="Nord", attiva=False)])
    assert spente.errori(), "nessuna telecamera accesa e VESTA parte lo stesso"

    troppe = Config(telecamere=[Telecamera(nome=f"T{i}") for i in range(MAX_TELECAMERE + 1)])
    assert troppe.errori(), f"accettate piu' di {MAX_TELECAMERE} telecamere"

    assert not Config(telecamere=[Telecamera(nome="Nord", sorgente="0"),
                                  Telecamera(nome="Sud", sorgente="1")]).errori(), \
        "due telecamere buone rifiutate"


@prova("piu' telecamere: un solo rilevatore, e nessuno lo usa in due")
def _rilevatore_condiviso():
    import threading
    from vesta.config import Config, Telecamera
    from vesta.motore import MotoreVesta

    c = Config(telecamere=[Telecamera(nome="Nord", sorgente="sintetica"),
                           Telecamera(nome="Sud", sorgente="sintetica")])
    rete = object()
    lucchetto = threading.Lock()
    motori = [MotoreVesta(c, t, rilevatore=rete, lucchetto_rilevatore=lucchetto)
              for t in c.telecamere]
    assert motori[0].rilevatore is motori[1].rilevatore is rete, (
        "ogni telecamera si e' caricata la sua rete: la RAM va per il numero "
        "di telecamere e su una macchina da 8 GB non ci sta")
    assert motori[0]._lucchetto_rilevatore is lucchetto is motori[1]._lucchetto_rilevatore

    # la sessione ONNX non e' rientrante: analizza() va chiamata dentro il lucchetto
    righe = (RADICE / "vesta" / "motore.py").read_text(encoding="utf-8").splitlines()
    chiamate = [i for i, r in enumerate(righe) if "self.rilevatore.analizza(" in r]
    assert chiamate, "nessuna chiamata al rilevatore: la prova non guarda niente"
    for i in chiamate:
        prima = [r.strip() for r in righe[max(0, i - 4):i]]
        assert any(r.startswith("with self._lucchetto_rilevatore") for r in prima), (
            f"riga {i + 1}: analizza() chiamata fuori dal lucchetto, due "
            f"telecamere possono entrare insieme nella stessa sessione ONNX")


@prova("piu' telecamere: una con la sorgente sbagliata non ferma le altre")
def _sorgente_rotta_non_ferma_le_altre():
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.sorgenti import SorgenteSconosciuta, costruisci_sorgente

    # SystemExit e' una BaseException: scavalcava l'except Exception del
    # supervisore, e una cartella rinominata spegneva tutta la postazione
    try:
        costruisci_sorgente("Z:/questa/cartella/non/esiste")
    except SorgenteSconosciuta:
        pass
    except BaseException as errore:
        raise AssertionError(
            f"sorgente ignota alza {type(errore).__name__}: se non discende da "
            f"Exception, il supervisore non la prende e le altre telecamere "
            f"non partono") from None
    else:
        raise AssertionError("una sorgente inventata non ha alzato niente")

    config = Config(telecamere=[Telecamera(nome="Rotta", sorgente="Z:/non/esiste"),
                                Telecamera(nome="Buona", sorgente="sintetica")])
    supervisore = Supervisore(config)
    try:
        supervisore.avvia()
        assert supervisore.motori["Buona"].istantanea().get("attivo"), (
            "la telecamera sana non e' partita: quella rotta si e' portata "
            "dietro tutta la postazione")
        assert not supervisore.motori["Rotta"].istantanea().get("attivo")
        assert supervisore._guardiano is not None and supervisore._guardiano.is_alive(), (
            "il guardiano non e' partito: niente battito, niente potatura, "
            "niente sorveglianza della memoria")
    finally:
        supervisore.ferma(attesa=2.0)


@prova("piu' telecamere: la fascia mostra la peggiore, non quella che guardi")
def _fascia_peggiore():
    from datetime import datetime
    from vesta.nativa.stato import stato_postazione

    ora = datetime(2026, 9, 1, 8, 0, 0)
    def voce(nome, **extra):
        base = {"nome": nome, "attivo": True, "intervallo_sec": 60,
                "adesso": ora.isoformat(), "fermo_da": 5,
                "anteprima_ora": ora.isoformat(),
                "ultimo_evento": {"esito": "nessun_rilevamento"}, "soglie": {}}
        base.update(extra)
        return base

    calma = voce("Nord")
    rotta = voce("Sud", fermo_da=3600)
    s = {**calma, "telecamera_corrente": "Nord", "telecamere": [calma, rotta]}
    op = stato_postazione(s)
    assert op.classe != "calmo", (
        "una telecamera piantata e la fascia dice ancora CALMO perche' quella "
        "selezionata sta bene")
    assert "Sud" in op.spiega, f"la fascia non dice quale telecamera: {op.spiega}"

    tutte_bene = {**calma, "telecamera_corrente": "Nord",
                  "telecamere": [calma, voce("Sud")]}
    assert stato_postazione(tutte_bene).classe == "calmo", (
        f"due telecamere regolari e la fascia si allarma: "
        f"{stato_postazione(tutte_bene).spiega}")


@prova("piu' telecamere: la colonna nuova si aggiunge, lo storico non si butta")
def _storico_migrato():
    import sqlite3
    from vesta.motore import Storico

    f = Path(os.environ["VESTA_DATI"]) / "prova-storico-vecchio.db"
    if f.exists():
        f.unlink()
    with sqlite3.connect(f) as c:
        c.execute("""CREATE TABLE eventi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            istante TEXT NOT NULL, stato TEXT, allerta INTEGER,
            confidenza_a REAL, punteggio_b REAL, conteggio INTEGER,
            minuti REAL, azimut REAL, bbox TEXT, evidenza TEXT,
            consegnato INTEGER, dettaglio TEXT)""")
        c.execute("INSERT INTO eventi (istante, stato, allerta) "
                  "VALUES ('2026-01-01T10:00:00', 'allerta', 1)")

    storico = Storico(f)
    eventi = storico.ultimi(10)
    assert len(eventi) == 1, (
        f"lo storico di prima delle piu' telecamere e' sparito: {eventi}")
    assert eventi[0]["telecamera"] is None, (
        "una riga vecchia non puo' inventarsi da quale telecamera veniva")
    assert storico.telecamere_viste() == [], "una riga senza telecamera conta come telecamera"


@prova("piu' telecamere: il nome scritto a mano non rompe il salvataggio")
def _nome_evidenza_sicuro():
    from vesta.motore import _nome_file

    assert _nome_file("Nord/Est: crinale") == "Nord-Est-crinale", (
        f"due punti e barre nel nome del file: su Windows il salvataggio "
        f"dell'evidenza fallisce ({_nome_file('Nord/Est: crinale')})")
    assert _nome_file("   ") == "telecamera", "un nome di soli spazi lascia il file senza nome"
    assert len(_nome_file("x" * 200)) <= 40, "nome di file senza freno: MAX_PATH"


@prova("posizione: l'allerta manda una direzione, mai una distanza inventata")
def _messaggio_con_posizione():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram

    n = NotificatoreTelegram(postazione="sez. C.M.")
    evento = {"istante": datetime(2026, 9, 5, 14, 30), "allerta": True,
              "telecamera": "Nord", "azimut": 212.4,
              "azimut_min": 208.1, "azimut_max": 216.9,
              "posizione": (43.812345, 11.012345),
              "conteggio": 6, "minuti_persistenza": 7.0}
    testo = n.componi(evento)
    assert "settore 208°-217°" in testo, f"il settore non compare: {testo}"
    assert "maps?q=43.812345,11.012345" in testo, f"manca il punto di vista: {testo}"
    # la mappa porta dove GUARDA la telecamera: un punto sulla direzione sarebbe
    # una distanza inventata, e chi lo apre lo leggerebbe come il fuoco
    assert " km]" not in testo and " km)" not in testo, (
        f"il messaggio mette distanze che VESTA non conosce: {testo}")

    senza = n.componi({k: v for k, v in evento.items() if k != "posizione"})
    assert "maps?q=" not in senza, (
        f"telecamera senza coordinate e il messaggio manda lo stesso una mappa: {senza}")
    assert "settore" in senza, "il settore non dipende dalle coordinate"


@prova("posizione: il settore sono i bordi del riquadro, non il centro")
def _settore_dal_riquadro():
    from vesta.temporale import azimut_da_x

    larghezza, fov, centro = 1280, 60.0, 180.0
    sinistra = azimut_da_x(320, larghezza, fov, centro)
    destra = azimut_da_x(960, larghezza, fov, centro)
    mezzo = azimut_da_x(640, larghezza, fov, centro)
    assert (sinistra, mezzo, destra) == (165.0, 180.0, 195.0), (
        f"un quarto di inquadratura non vale un quarto di campo visivo: "
        f"{(sinistra, mezzo, destra)}")


@prova("posizione: mezza coordinata, o fuori dal mondo, non si salva")
def _coordinate_valide():
    from vesta.config import Config, Telecamera
    from vesta.nativa.pagine.impostazioni import _leggi_coordinate

    def errori(**kwargs):
        return Config(telecamere=[Telecamera(**kwargs)]).errori()

    assert errori(latitudine=43.8), "una latitudine senza longitudine passa"
    assert errori(longitudine=11.0), "una longitudine senza latitudine passa"
    assert errori(latitudine=91.0, longitudine=11.0), "latitudine 91 accettata"
    assert errori(latitudine=43.8, longitudine=181.0), "longitudine 181 accettata"
    assert not errori(latitudine=43.8, longitudine=11.0), "coordinate buone rifiutate"
    assert Telecamera().posizione() is None, (
        "una telecamera non calibrata si presenta a (0, 0), in mezzo all'oceano")

    assert _leggi_coordinate("43.812345, 11.012345")[:2] == (43.812345, 11.012345)
    assert _leggi_coordinate("43,812345 11,012345")[:2] == (43.812345, 11.012345), \
        "la virgola decimale italiana non viene letta"
    assert _leggi_coordinate("")[:2] == (None, None), "vuoto deve voler dire 'nessuna'"
    assert _leggi_coordinate("da qualche parte")[2], "un testo qualunque passa per coordinate"


@prova("impostazioni: si chiede di riavviare solo quando serve davvero")
def _riavvio_solo_se_serve():
    from dataclasses import replace
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore

    def supervisore(config):
        s = Supervisore.__new__(Supervisore)
        s._config = config
        s.motori = {}
        s.notificatore = type("N", (), {"token": "", "chat_id": "",
                                        "invio_reale": False, "postazione": ""})()
        return s

    base = Config(telecamere=[Telecamera(nome="Nord", sorgente="rtsp://a/1"),
                              Telecamera(nome="Sud", sorgente="rtsp://a/2")])

    def cambiando(**campi):
        nuova = replace(base, telecamere=[replace(base.telecamere[0], **campi),
                                          base.telecamere[1]])
        return supervisore(base).applica_config(nuova)

    assert "telecamere" not in cambiando(azimut_centro=212.0), (
        "cambiare l'azimut chiede di riavviare la vigilanza: si applica al volo, "
        "e un avviso che compare sempre e' un avviso che nessuno legge piu'")
    assert "telecamere" not in cambiando(zone_ignorate=[[[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]])
    assert "telecamere" not in cambiando(latitudine=43.8, longitudine=11.0)

    assert "telecamere" in cambiando(sorgente="rtsp://b/9"), (
        "cambiata la sorgente e nessuno dice che il motore va riavviato: "
        "la telecamera vecchia continua a girare fino al riavvio")
    assert "telecamere" in cambiando(attiva=False), "una telecamera spenta senza riavvio"
    assert "telecamere" in cambiando(nome="Nord-Est"), "una telecamera rinominata senza riavvio"
    assert supervisore(base).applica_config(base) == [], "niente cambiato, riavvio chiesto"


@prova("falsi allarmi: un riquadro che non si muove non e' fumo")
def _oggetto_fermo_non_allerta():
    from datetime import datetime, timedelta
    # il caso vero: la rete propone un cespuglio, sempre nello stesso punto.
    # La persistenza da sola lo PREMIA -- centra la stessa cella tutte le volte
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=3, fermo=True)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.passo(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(12)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"allerta su un oggetto immobile: e' il falso allarme sul cespuglio, "
        f"e dodici minuti di persistenza non lo rendono fumo. {stati}")
    assert "oggetto_fermo" in stati, f"scartato, ma senza dire perche': {set(stati)}"


@prova("falsi allarmi: se nella zona non si muove niente, la scadenza non scavalca B")
def _statico_niente_scadenza():
    from datetime import datetime, timedelta
    # B a zero per 'variazione troppo piccola' non e' indecisione: e' un no
    pipe, frame, _R = _pipeline_che_B_boccia(scadenza=2, statico=True)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.passo(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(10)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"la scadenza ha scavalcato un no esplicito di B: la verifica fisica "
        f"dice che nella zona non si muove niente. {stati}")


@prova("impostazioni: una soglia della rete troppo bassa viene detta, non subita")
def _soglia_bassa_avvisata():
    from vesta.config import Config

    testo = " ".join(Config(soglia_modello_a=0.05).avvertenze())
    assert "Soglia della rete" in testo, (
        "soglia a 0,05 e nessuno avvisa: a quel livello quasi ogni sasso diventa "
        "una rilevazione e la persistenza non lo scarta")
    assert "Soglia della rete" not in " ".join(Config().avvertenze()),         "avviso anche sulla soglia di serie"


@prova("fascia: su un'immagine in bianco e nero VESTA non puo' dire CALMO")
def _bianco_e_nero_non_e_calmo():
    import cv2
    from datetime import datetime
    from vesta.nativa.stato import stato_operativo
    from vesta.temporale import PipelineTemporale, VerificatoreTemporale

    colori = np.zeros((540, 960, 3), np.uint8)
    colori[:270] = (200, 150, 90)
    colori[270:] = (40, 95, 35)
    grigio = cv2.cvtColor(cv2.cvtColor(colori, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)

    # il motivo dell'avviso: se un giorno B imparera' a vedere il fumo senza
    # colore, questa riga fallisce e l'avviso nella fascia va tolto
    fumo = grigio.copy()
    cv2.rectangle(fumo, (400, 150), (560, 300), (215, 215, 215), -1)
    vuota = cv2.countNonZero(VerificatoreTemporale._maschera_variazione(fumo, grigio)) == 0
    assert vuota, "B vede una variazione su un'immagine senza colore: l'avviso e' vecchio"

    t0 = datetime(2026, 1, 1, 12, 0)
    assert PipelineTemporale().passo(t0, grigio)["senza_colore"] is True, (
        "immagine in bianco e nero non riconosciuta")
    assert PipelineTemporale().passo(t0, colori)["senza_colore"] is False, (
        "un paesaggio a colori scambiato per bianco e nero: la fascia sarebbe rossa sempre")

    base = {"attivo": True, "intervallo_sec": 60, "fermo_da": 5, "soglie": {}}
    calma = stato_operativo({**base, "ultimo_evento": {"stato": "in_osservazione"}})
    assert calma.classe == "calmo", f"a colori e senza fumo deve dire CALMO, non {calma.parola}"
    cieca = stato_operativo({**base, "ultimo_evento": {"stato": "in_osservazione",
                                                        "senza_colore": True}})
    assert cieca.classe == "guasto", (
        f"in bianco e nero nessuna allerta automatica puo' partire e la fascia dice "
        f"{cieca.parola}")
    allerta = stato_operativo({**base, "ultimo_evento": {"stato": "allerta_manuale",
                                                          "allerta": True,
                                                          "senza_colore": True}})
    assert allerta.classe == "allerta", "una segnalazione a mano non puo' sparire sotto l'avviso"


@prova("memoria: il riferimento si prende a buffer pieni, non a VESTA appena accesa")
def _memoria_a_buffer_pieni():
    from datetime import datetime, timedelta
    from vesta.motore import Supervisore
    from vesta.temporale import FINESTRA_MINUTI

    def riferimento(cicli, accesa_da_minuti):
        s = Supervisore.__new__(Supervisore)
        s.memoria_mb = 900.0
        s._memoria_avvio = 0.0
        s._giorno_memoria = None
        s.avviato_il = datetime.now() - timedelta(minutes=accesa_da_minuti)
        finto = _motore_finto()
        finto.cicli = cicli
        s.motori = {"Telecamera 1": finto}
        s._memoria_se_e_ora()
        return s._memoria_avvio

    assert riferimento(0, 1) == 0.0, (
        "riferimento preso a buffer vuoti: dodici fotogrammi a 2048 px per "
        "telecamera diventano 'la memoria continua a salire' nel battito")
    assert riferimento(FINESTRA_MINUTI, 13) == 900.0, "buffer pieni e nessun riferimento preso"
    assert riferimento(0, 45) == 900.0, (
        "una telecamera piantata toglie per sempre la misura della memoria")


@prova("benchmark: i parametri dicono il lato di analisi usato davvero")
def _parametri_con_lato():
    from strumenti.benchmark_completo import parametri
    from vesta.config import Config

    p = parametri(Config())
    assert p.get("lato_analisi") == Config().lato_analisi_effettivo() and p["lato_analisi"], (
        f"lato_analisi registrato come {p.get('lato_analisi')!r}: a 0 lo sceglie la "
        f"RAM, e due baseline di macchine diverse sembrerebbero confrontabili")


def main() -> int:
    print("\n  PROVE PROJECT VESTA\n")
    coda = f", {saltate} saltate" if saltate else ""
    print(f"  {superate} superate, {fallite} fallite{coda}")
    print()
    return 1 if fallite else 0


if __name__ == "__main__":
    sys.exit(main())
