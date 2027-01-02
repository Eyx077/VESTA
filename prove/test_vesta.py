# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
# sempre una cartella nuova: la VESTA_DATI di sviluppo è persistente, e i residui
# di un'esecuzione facevano fallire cinque prove alla successiva. Quella indicata
# dall'utente si legge soltanto, per FIgLib e i pesi della prova estesa
from vesta.percorsi import cartella_dati  # noqa: E402
DATI_ORIGINE = cartella_dati()
os.environ["VESTA_DATI"] = tempfile.mkdtemp(prefix="vesta-prove-")
if "vesta.config" in sys.modules:
    # 'vesta.py prove' importa vesta.config prima delle prove, per forza_utf8:
    # i percorsi sarebbero già fissati sulla cartella dell'utente
    import importlib
    importlib.reload(sys.modules["vesta.config"])

import numpy as np

from vesta.config import forza_utf8
forza_utf8()

superate, fallite, saltate = 0, 0, 0

ESTESE = os.environ.get("VESTA_PROVE_ESTESE") == "1"


def salta(nome, perche):
    global saltate
    print(f"  --   {nome}")
    print(f"         saltata: {perche}")
    saltate += 1


def solo_windows(nome):
    # schtasks, pythonw e percorsi con la lettera del disco: su Linux queste
    # prove fallirebbero sempre, e un fallimento atteso nasconde quello vero
    if os.name == "nt":
        return prova(nome)

    def decoratore(funzione):
        salta(nome, "richiede Windows")
        return funzione
    return decoratore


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


@prova("decodifica YOLO: il bbox torna nella posizione corretta del fotogramma")
def _decodifica():
    from prove.crea_onnx_di_prova import crea
    from vesta.rilevatori import RilevatoreONNX
    percorso = Path(os.environ["VESTA_DATI"]) / "modello-di-prova.onnx"
    crea(str(percorso), lato=1024)
    r = RilevatoreONNX(percorso, risoluzione_inferenza=1024, soglia=0.20, soglia_iou=0.01)
    r.carica()
    esito = r.analizza(np.zeros((1080, 1920, 3), np.uint8))
    assert not esito.errore, esito.errore
    assert len(esito.rilevamenti) == 1, f"la NMS non ha unito i bbox: {len(esito.rilevamenti)}"
    scala = min(1024 / 1920, 1024 / 1080)
    dy = (1024 - int(round(1080 * scala))) // 2
    atteso = (int((512 - 50) / scala), int((512 - 100 - dy) / scala),
              int((512 + 50) / scala), int((512 + 100 - dy) / scala))
    ottenuto = esito.rilevamenti[0].bbox
    assert all(abs(a - b) <= 2 for a, b in zip(ottenuto, atteso)), f"{ottenuto} != {atteso}"


@prova("metadati ONNX: i nomi delle classi vengono letti dal modello")
def _metadati():
    from vesta.rilevatori import RilevatoreONNX
    r = RilevatoreONNX(Path(os.environ["VESTA_DATI"]) / "modello-di-prova.onnx")
    r.carica()
    assert r._nomi_classi == {0: "smoke"}, r._nomi_classi


@prova("filtro temporale: allerta sul fumo, nessuna allerta su nuvole e cambi di esposizione")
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


@prova("persistenza: K rilevamenti sparsi non generano un'allerta")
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
    assert not filtro.valuta(buffer).confermato, "allerta generata da rilevamenti sparsi"
    buffer2 = BufferTemporale()
    for i in range(3):
        buffer2.aggiungi(t0 + timedelta(minutes=i), frame, _R(0.9, (400, 200, 470, 300)), 0.3)
    assert filtro.valuta(buffer2).confermato, "nessuna allerta su una zona persistente"


def _scena_con_due_rilevamenti(minuti, disturbo, fumo, zone=None):
    from datetime import datetime, timedelta
    from vesta.temporale import PipelineTemporale, ZoneEscluse

    def rilevamento(c, b):
        return type("D", (), {"confidenza": c, "bbox": b, "classe": "smoke"})()

    pipeline = PipelineTemporale(soglia_rilevamento=0.3, modo_verifica="disattivata",
                                 zone_escluse=ZoneEscluse(zone))
    frame = np.full((540, 960, 3), 120, np.uint8)
    esiti = []
    for i in range(minuti):
        risultato = type("R", (), {"confidenza": 0.9, "rilevamenti": [
            rilevamento(0.9, disturbo(i)), rilevamento(0.5, fumo(i))]})()
        esiti.append(pipeline.elabora(datetime(2026, 1, 1, 12, i), frame, risultato))
    return esiti


def _fumo_che_cresce(i):
    return (600, 200 - 8 * i, 650 + 8 * i, 260)


@prova("rilevamenti multipli: un oggetto fermo più sicuro non nasconde il fumo altrove")
def _oggetto_fermo_non_nasconde():
    esiti = _scena_con_due_rilevamenti(5, lambda i: (40, 400, 70, 420), _fumo_che_cresce)
    allerte = [e for e in esiti if e["allerta"]]
    assert allerte, f"nessuna allerta: {[e['stato'] for e in esiti]}"
    assert allerte[0]["bbox"][0] >= 590, f"allerta sull'oggetto fermo: {allerte[0]['bbox']}"
    assert allerte[0]["confidenza_rilevatore"] == 0.5, allerte[0]["confidenza_rilevatore"]


@prova("rilevamenti multipli: un falso positivo in zona esclusa non nasconde il fumo fuori")
def _zona_esclusa_non_nasconde():
    zona = [[(0.0, 0.6), (0.2, 0.6), (0.2, 1.0), (0.0, 1.0)]]
    esiti = _scena_con_due_rilevamenti(5, lambda i: (40, 400, 70 + 4 * i, 430), _fumo_che_cresce, zona)
    allerte = [e for e in esiti if e["allerta"]]
    assert allerte, f"nessuna allerta: {[e['stato'] for e in esiti]}"
    assert allerte[0]["bbox"][0] >= 590, f"allerta nella zona esclusa: {allerte[0]['bbox']}"


@prova("rilevamenti multipli: il fumo accanto a un oggetto fermo genera l'allerta")
def _fumo_accanto_a_oggetto_fermo():
    esiti = _scena_con_due_rilevamenti(5, lambda i: (590, 240, 615, 262),
                                       lambda i: (620, 200 - 8 * i, 660 + 8 * i, 260))
    assert any(e["allerta"] for e in esiti), f"nessuna allerta: {[e['stato'] for e in esiti]}"


@prova("rilevamenti multipli: due riquadri nello stesso fotogramma contano uno")
def _due_riquadri_contano_uno():
    esiti = _scena_con_due_rilevamenti(2, _fumo_che_cresce, lambda i: (660, 200, 700, 240))
    assert not any(e["allerta"] for e in esiti), "allerta con due soli fotogrammi positivi"
    assert esiti[-1]["conteggio"] == 2, esiti[-1]["conteggio"]


@prova("bbox: esce nelle coordinate del fotogramma, non del buffer di analisi")
def _bbox_coordinate():
    from datetime import datetime
    from vesta.motore import _disegna_riquadro
    from vesta.temporale import PipelineTemporale

    class _R:
        def __init__(s, c, b):
            s.confidenza = c
            s.rilevamenti = [type("D", (), {"confidenza": c, "bbox": b, "classe": "smoke"})()]

    LATO = 960
    frame = np.zeros((1536, 2048, 3), np.uint8)
    atteso = (1400, 300, 1700, 700)

    pipeline = PipelineTemporale(larghezza_analisi=LATO, soglia_rilevamento=0.3)
    esito = pipeline.elabora(datetime(2026, 1, 1, 12, 0), frame, _R(0.9, atteso))

    ottenuta = esito["bbox"]
    assert ottenuta is not None, "la pipeline non ha restituito nessuna bbox"
    scarto = max(abs(a - b) for a, b in zip(ottenuta, atteso))
    assert scarto <= 3, (
        f"bbox nello spazio sbagliato: {ottenuta} invece di ~{atteso} "
        f"(scarto {scarto} px; col difetto usciva "
        f"{tuple(round(v * LATO / 2048) for v in atteso)})")

    assert tuple(esito["forma"]) == frame.shape[:2], (
        f"'forma' non descrive il fotogramma restituito: {esito['forma']}")

    disegnato = _disegna_riquadro(frame, esito)
    x1, y1, x2, y2 = atteso
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    assert disegnato[y1, cx].any(), "il lato superiore non è dove doveva essere"
    assert disegnato[cy, x2].any(), "il lato destro non è dove doveva essere"
    assert not disegnato[cy // 4, cx // 4].any(),         "c'è del disegno in alto a sinistra: il riquadro è rimasto rimpicciolito"


@prova("catena completa: acquisizione -> allerta -> pausa -> storico")
def _catena():
    import time
    import vesta.motore as motoremod
    from vesta.config import Config, Telecamera
    from vesta.motore import MotoreTelecamera
    from vesta.rilevatori import costruisci_rilevatore
    c = Config(telecamere=[Telecamera(sorgente="sintetica")],
               soglia_rilevamento=0.30, analisi_a_tasselli=False,
               soglia_verifica=0.45, persistenza_k=3, persistenza_n=10)
    m = MotoreTelecamera(c)
    originale = motoremod.costruisci_rilevatore
    motoremod.costruisci_rilevatore = lambda cfg, pesi, forza_simulato=False:         originale(cfg, pesi, forza_simulato=True)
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
    assert "in_pausa" in stati, "la pausa dopo l'allerta non ha soppresso le allerte ripetute"
    assert m.storico.riepilogo()["totale_storico"] >= 16, "lo storico non ha registrato tutto"
    assert m.ultimo_jpeg, "nessuna anteprima prodotta"


def _pesi_origine() -> str:
    from vesta.config import PESI_DISPONIBILI, PESI_PREDEFINITI
    percorso = DATI_ORIGINE / "pesi" / PESI_PREDEFINITI / PESI_DISPONIBILI[PESI_PREDEFINITI]["onnx"]
    return str(percorso) if percorso.exists() else ""


def _finestra_figlib():
    from strumenti.collauda import ignizione_dal_nome
    radice = DATI_ORIGINE / "figlib"
    if not radice.is_dir():
        return None
    for c in sorted(radice.glob("*")):
        if c.is_dir() and len(list(c.glob("*.jpg"))) > 20:
            ign = ignizione_dal_nome(c)
            if ign is not None:
                return c, ign
    return None


_NOME_ESTESA = "catena su un incendio reale: motore -> allerta -> messaggio -> storico"
if not ESTESE:
    salta(_NOME_ESTESA, "prova estesa, richiede 'vesta.py prove --estese'")
elif _finestra_figlib() is None:
    salta(_NOME_ESTESA, "nessun incendio FIgLib scaricato ('vesta.py scarica --figlib')")
elif not _pesi_origine():
    salta(_NOME_ESTESA, "pesi non scaricati ('vesta.py scarica --pesi')")
else:
    @prova(_NOME_ESTESA)
    def _catena_incendio_reale():
        import shutil
        import time
        from vesta.config import Config, Telecamera
        from vesta.motore import MotoreTelecamera

        cartella, ignizione = _finestra_figlib()
        immagini = sorted(cartella.glob("*.jpg"))
        finestra = immagini[ignizione:ignizione + 16]
        assert len(finestra) >= 8, "sequenza troppo corta dopo l'ignizione"

        temporanea = Path(os.environ["VESTA_DATI"]) / "incendio-reale"
        shutil.rmtree(temporanea, ignore_errors=True)
        temporanea.mkdir(parents=True)
        for i, f in enumerate(finestra):
            shutil.copy2(f, temporanea / f"{i:03d}.jpg")

        c = Config(telecamere=[Telecamera(sorgente=str(temporanea))],
                   invio_attivo=False, persistenza_k=3, persistenza_n=10,
                   pesi_personalizzati=_pesi_origine())
        m = MotoreTelecamera(c)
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
            f"nessuna allerta su un incendio reale in {m.cicli} fotogrammi "
            f"({cartella.name}): {sorted(set(stati))}")
        assert m.storico.riepilogo()["totale_storico"] >= m.cicli,             "lo storico non ha registrato tutti i cicli"
        allerta = next(e for e in m.eventi_recenti if e["stato"] == "allerta")
        assert allerta.get("azimut") is not None, "allerta senza direzione"
        assert "dettaglio" in allerta, "l'esito della notifica non è finito nell'evento"


@prova("configurazione: si salva, si rilegge, i segreti non escono")
def _config():
    from vesta.config import Config
    percorso = Path(os.environ["VESTA_DATI"]) / "prova-config.json"
    c = Config(postazione="Prova", telegram_token="segretissimo", persistenza_k=4)
    c.salva(percorso)
    riletta = Config.carica(percorso)
    assert riletta.postazione == "Prova" and riletta.persistenza_k == 4
    assert riletta.telegram_token == "segretissimo", "il token non è stato salvato"
    assert c.dati_mascherati()["telegram_token"] == "***", "il token compare nei dati mascherati"


@prova("configurazione: una richiesta impossibile viene rifiutata in blocco")
def _config_valida():
    from vesta.config import Config
    c = Config(persistenza_k=3, persistenza_n=10, intervallo_secondi=60)

    for impossibile in ({"persistenza_k": 1},
                        {"soglia_rilevamento": 5.0},
                        {"intervallo_secondi": 0}):
        try:
            c.aggiorna(impossibile)
        except ValueError:
            pass
        else:
            raise AssertionError(f"accettato {impossibile}, non doveva")

    assert c.persistenza_k == 3 and c.soglia_rilevamento == Config().soglia_rilevamento, \
        "un valore rifiutato ha comunque toccato la configurazione"

    try:
        c.aggiorna({"intervallo_secondi": 600})
    except ValueError as exc:
        assert "nessuna allerta" in str(exc), f"messaggio poco chiaro: {exc}"
    else:
        raise AssertionError("accettata una cadenza che rende l'allerta impossibile")

    cambiati = c.aggiorna({"persistenza_k": 4, "persistenza_n": 20})
    assert cambiati == ["persistenza_k", "persistenza_n"], cambiati


@prova("configurazione: i valori fuori scala di un file modificato manualmente vengono corretti")
def _config_corregge_fuori_scala():
    from vesta.config import Config
    percorso = Path(os.environ["VESTA_DATI"]) / "config-fuori-scala.json"
    percorso.write_text(
        '{"persistenza_k": 1, "soglia_rilevamento": 5.0}',
        encoding="utf-8")
    c = Config.carica(percorso)
    assert c.persistenza_k >= 2, "K=1 è passato: il filtro temporale era spento"
    assert 0.0 < c.soglia_rilevamento <= 0.99, c.soglia_rilevamento
    assert not c.errori(), c.errori()


@prova("configurazione: le avvertenze segnalano quando le allerte non possono essere inviate")
def _config_avvertenze():
    from vesta.config import Config
    testo = " ".join(Config(invio_attivo=True, telegram_token="", telegram_chat_id="").avvertenze())
    assert "token" in testo, testo


@prova("storico: l'immagine si trova per id anche oltre i mille eventi")
def _storico_per_id():
    from datetime import datetime
    from vesta.motore import Storico
    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-per-id.db")
    primo = st.registra({"istante": datetime.now(), "stato": "allerta",
                         "allerta": True, "immagine": "foto-della-prima-allerta.jpg"})
    with st._connetti() as c:
        c.executemany(
            "INSERT INTO eventi (istante, stato, allerta) VALUES (?, 'in_osservazione', 0)",
            [(datetime.now().isoformat(),) for _ in range(1100)])

    assert not [e for e in st.ultimi(1000) if e["id"] == primo], \
        "la prova non prova niente: il primo evento è ancora dentro ultimi(1000)"
    trovato = st.per_id(primo)
    assert trovato and trovato["immagine"] == "foto-della-prima-allerta.jpg", trovato
    assert st.per_id(999999) is None


@prova("archivio: la pulizia elimina la diagnostica scaduta e conserva le allerte")
def _storico_pulizia():
    from datetime import datetime, timedelta
    from vesta.config import CARTELLA_IMMAGINI
    from vesta.motore import Storico

    CARTELLA_IMMAGINI.mkdir(parents=True, exist_ok=True)
    vecchio = datetime.now() - timedelta(days=100)
    antico = (datetime.now() - timedelta(days=100)).timestamp()

    def foto(nome, invecchiata):
        f = CARTELLA_IMMAGINI / nome
        f.write_bytes(b"jpeg")
        if invecchiata:
            os.utime(f, (antico, antico))
        return f

    allerta_vecchia = foto("pulizia-allerta.jpg", True)
    diagnostica_vecchia = foto("pulizia-diagnostica.jpg", True)
    diagnostica_nuova = foto("pulizia-recente.jpg", False)
    orfana_vecchia = foto("pulizia-orfana.jpg", True)
    orfana_nuova = foto("pulizia-orfana-nuova.jpg", False)

    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-pulizia.db")
    id_allerta = st.registra({"istante": vecchio, "stato": "allerta", "allerta": True,
                              "immagine": str(allerta_vecchia)})
    id_vecchia = st.registra({"istante": vecchio, "stato": "in_osservazione",
                              "immagine": str(diagnostica_vecchia)})
    id_nuova = st.registra({"istante": datetime.now(), "stato": "in_osservazione",
                            "immagine": str(diagnostica_nuova)})

    eliminati = st.elimina_scaduti(60)

    assert st.per_id(id_allerta), "ELIMINATA UN'ALLERTA: la registrazione è persa"
    assert allerta_vecchia.exists(), "eliminata l'immagine di un'allerta"
    assert st.per_id(id_vecchia) is None, "la diagnostica scaduta è rimasta"
    assert not diagnostica_vecchia.exists(), "l'immagine della diagnostica scaduta è rimasta"
    assert st.per_id(id_nuova) and diagnostica_nuova.exists(), "eliminato un evento entro il periodo di conservazione"
    assert not orfana_vecchia.exists(),         "immagine orfana mai eliminata: se il processo termina fra il salvataggio e la riga resta per sempre"
    assert orfana_nuova.exists(),         "eliminata un'immagine appena salvata: la riga poteva essere ancora in scrittura"

    assert eliminati["righe"] == 1 and eliminati["file"] == 2, eliminati
    assert eliminati["byte"] > 0, eliminati
    assert st.elimina_scaduti(60)["righe"] == 0, "la seconda pulizia ha eliminato altro"


@prova("storico: la cache del riepilogo non nasconde un'allerta appena entrata")
def _storico_cache():
    from datetime import datetime
    from vesta.motore import Storico
    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-cache.db")
    prima = st.riepilogo(7)
    assert st.riepilogo(7) is prima, "la cache non è entrata in funzione"
    st.registra({"istante": datetime.now(), "stato": "allerta", "allerta": True})
    dopo = st.riepilogo(7)
    assert dopo["allerte"] == prima["allerte"] + 1, (prima, dopo)


@prova("sorgenti: costruisci_sorgente riconosce ogni tipo di sorgente")
def _sorgenti():
    from vesta.sorgenti import (SorgenteSintetica, SorgenteTelecamera,
                                costruisci_sorgente)
    assert isinstance(costruisci_sorgente("sintetica"), SorgenteSintetica)
    assert isinstance(costruisci_sorgente("rtsp://x/y"), SorgenteTelecamera)
    assert isinstance(costruisci_sorgente("0"), SorgenteTelecamera)
    assert isinstance(costruisci_sorgente("remota"), SorgenteSintetica), \
        "una sorgente 'remota' obsoleta non deve bloccare l'avvio"


@prova("benchmark: la riproduzione usa tutti i parametri che dichiara di usare")
def _riproduzione_usa_i_parametri():
    import inspect
    from strumenti import collauda
    from strumenti.benchmark import parametri
    from vesta.config import Config

    sorgente = inspect.getsource(collauda.riproduci)
    for chiave in parametri(Config()):
        if chiave in ("pesi", "pesi_personalizzati", "intervallo_secondi",
                      "risoluzione_inferenza", "soglia_inferenza", "soglia_iou",
                      "analisi_a_tasselli", "lato_tassello", "larghezza_analisi"):
            continue  # riguardano il rilevatore, costruito fuori da riproduci()
        # le opzioni della telecamera stanno in config.telecamere[0], non in config
        assert f"config.{chiave}" in sorgente or f"config.telecamere[0].{chiave}" in sorgente, (
            f"'{chiave}' finisce nel file dei parametri accanto al CSV ma "
            f"riproduci() non lo applica: la misura dichiara qualcosa che non ha fatto")


@prova("FireWeb: un preset diventa una sorgente, un URL resta una telecamera")
def _fireweb_instradamento():
    from vesta.sorgenti import (SorgenteFireWeb, SorgenteSconosciuta,
                                SorgenteTelecamera, costruisci_sorgente)

    sorgente = costruisci_sorgente("fireweb://29@-109.6")
    assert isinstance(sorgente, SorgenteFireWeb), type(sorgente).__name__
    assert sorgente.identificativo == "29" and sorgente.preset_gradi == -109.6

    # il ramo http/https viene dopo: se l'ordine si inverte, il preset finisce
    # su SorgenteTelecamera e VESTA riprende un panorama diverso a ogni ciclo
    assert isinstance(costruisci_sorgente("https://esempio/x.jpg"), SorgenteTelecamera)

    for cattiva in ("fireweb://29", "fireweb://abc@10", "fireweb://29@nord",
                    "fireweb://29@"):
        try:
            costruisci_sorgente(cattiva)
        except SorgenteSconosciuta:
            continue
        raise AssertionError(f"'{cattiva}' accettata: la telecamera partirebbe sul preset sbagliato")


@prova("FireWeb: il ritaglio toglie le sovrimpressioni e il preset a 180° non sbaglia giro")
def _fireweb_ritaglio_e_angoli():
    import numpy as np
    from vesta.sorgenti import SorgenteFireWeb

    sorgente = SorgenteFireWeb("29", -170.8)
    frame = np.zeros((1080, 1920, 3), np.uint8)
    # il logo CSN finisce alla riga 135, misurata sui fotogrammi veri
    frame[:136] = 255
    ritagliato = sorgente.ritaglia(frame)
    assert ritagliato.shape[0] == 940, ritagliato.shape
    assert int(ritagliato.max()) == 0, (
        "la banda con pan, tilt e orologio è rimasta: cambia a ogni fotogramma "
        "e la verifica temporale la conta come variazione")

    # -170,8 e +189,2 sono lo stesso angolo: senza il giro corretto il preset
    # più a ovest non verrebbe mai riconosciuto
    assert sorgente._differenza_angolare(179.0, -179.0) == 2.0
    assert sorgente._differenza_angolare(-170.75, -170.8) < 0.1


@prova("FireWeb: la lettura aspetta il ritorno del preset invece di interrogare di continuo")
def _fireweb_previsione_giro():
    import cv2
    import numpy as np
    from vesta.sorgenti import FrameNonDisponibile, SorgenteFireWeb

    jpeg = cv2.imencode(".jpg", np.zeros((1080, 1920, 3), np.uint8))[1].tobytes()

    class Orologio:
        t = 0.0
        spostata_dopo = None
        parcheggiata = False

        def __call__(self):
            return self.t

        def dormi(self, secondi):
            self.t += max(0.0, secondi)

        def get(self, url, **k):
            # giro di 105 s, il preset pubblicato 15 s a partire da 15 s; dopo
            # spostata_dopo un operatore sposta la telecamera e il giro slitta
            fase = 15.0 + (40.0 if self.spostata_dopo and self.t > self.spostata_dopo else 0.0)
            visibile = self.parcheggiata or (self.t - fase) % 105.0 < 15.0
            giro = int(self.t // 15.0) if self.parcheggiata else int((self.t - fase) // 105.0)

            class Risposta:
                def raise_for_status(self):
                    pass
            r = Risposta()
            if "GetCamPan" in url:
                r.text = "-109.6\n" if visibile else "-50.8\n"
            else:
                r.content, r.headers = jpeg, {"Last-Modified": f"{giro}-{visibile}"}
            return r

    def cicli(n, spostata_dopo=None, parcheggiata=False, intervallo=120.0):
        o = Orologio()
        o.spostata_dopo, o.parcheggiata = spostata_dopo, parcheggiata
        s = SorgenteFireWeb("29", -109.6)
        s._sessione, s._orologio, s._attendi = (lambda: o), o, o.dormi
        letti = mancati = 0
        attesa = eta_anteprima = ultimo = 0.0
        for _ in range(n):
            inizio = o.t
            try:
                s.leggi()
                letti += 1
                eta_anteprima, ultimo = max(eta_anteprima, o.t - ultimo), o.t
            except FrameNonDisponibile:
                mancati += 1
            attesa = max(attesa, o.t - inizio)
            o.t = max(o.t + 3.0, inizio + intervallo)
        cicli.eta_anteprima = eta_anteprima
        return letti, mancati, s.interrogazioni / n, attesa

    # senza previsione erano 11 interrogazioni per fotogramma in media e 20 al
    # massimo, su un sito che non è nostro
    letti, mancati, media, _ = cicli(100)
    assert (letti, mancati) == (100, 0), f"fotogrammi persi: {mancati} su 100"
    assert media <= 7, f"{media:.1f} interrogazioni del pan per fotogramma: la previsione non lavora"

    # il 22/09 la telecamera era parcheggiata sul preset: la previsione del giro
    # non deve farla aspettare, altrimenti a 60 s si legge un fotogramma ogni 105
    letti, mancati, media, attesa = cicli(100, parcheggiata=True, intervallo=60.0)
    assert (letti, mancati) == (100, 0), f"telecamera ferma: persi {mancati} fotogrammi"
    assert attesa == 0.0, f"telecamera ferma sul preset e la lettura aspetta {attesa:.0f} s"
    assert media <= 2, f"telecamera ferma: {media:.1f} interrogazioni per fotogramma"

    # a 60 s con il giro regolare l'anteprima invecchia al massimo di un giro e
    # poco più: l'attesa di 210 s vale solo quando il giro slitta, non per ogni
    # lettura. Se l'attesa del preset crescesse oltre 3 x intervallo + 60, la
    # barra mostrerebbe GUASTO su una telecamera che funziona
    cicli(100, intervallo=60.0)
    assert cicli.eta_anteprima < 3 * 60 + 60, (
        f"a 60 s l'anteprima invecchia fino a {cicli.eta_anteprima:.0f} s: la barra "
        f"mostrerebbe GUASTO su una telecamera che funziona")

    # un operatore che sposta la telecamera costa un fotogramma, non la sorgente
    letti, mancati, _, _ = cicli(100, spostata_dopo=1800)
    assert mancati <= 1 and letti >= 99, (
        f"dopo uno spostamento del giro persi {mancati} fotogrammi: la previsione "
        f"sbagliata non viene buttata")


@prova("FireWeb: un'immagine scaricata a metà non arriva alla pipeline")
def _fireweb_immagine_troncata():
    import cv2
    import numpy as np
    from vesta.sorgenti import SorgenteFireWeb

    caso = np.random.default_rng(3)
    scena = caso.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    completa = cv2.imencode(".jpg", scena)[1].tobytes()
    # come il 26/09: la lunghezza è giusta, ma l'ultimo terzo è ancora da scrivere
    # e manca il marcatore di fine. Un file solo accorciato non basterebbe:
    # imdecode restituirebbe None, mentre così restituisce un'immagine
    parte = len(completa) * 2 // 3
    troncata = completa[:parte] + bytes(caso.integers(0, 254, len(completa) - parte, dtype=np.uint8))
    risposte = [troncata, completa]
    assert cv2.imdecode(np.frombuffer(risposte[0], np.uint8), cv2.IMREAD_COLOR) is not None

    class Sito:
        immagini = 0

        def get(self, url, **k):
            class Risposta:
                def raise_for_status(self):
                    pass
            r = Risposta()
            if "GetCamPan" in url:
                r.text = "-153.21\n"
            else:
                r.content = risposte[min(Sito.immagini, 1)]
                r.headers = {"Last-Modified": f"scatto {Sito.immagini}"}
                Sito.immagini += 1
            return r

    sorgente = SorgenteFireWeb("29", -153.21)
    sorgente._sessione, sorgente._attendi = (lambda: Sito()), (lambda secondi: None)
    frame = sorgente.leggi()
    attesa = sorgente.ritaglia(cv2.imdecode(np.frombuffer(completa, np.uint8), cv2.IMREAD_COLOR))
    assert np.array_equal(frame, attesa), "la pipeline ha ricevuto l'immagine troncata"
    assert Sito.immagini == 2, "l'immagine troncata non è stata scartata e riscaricata"


@prova("FireWeb: uno scaricamento interrotto si riprova, un sito irraggiungibile resta un errore")
def _fireweb_scaricamento_interrotto():
    import cv2
    import numpy as np
    from requests.exceptions import ChunkedEncodingError
    from vesta.sorgenti import FIREWEB_TENTATIVI_SCARICAMENTO, FrameNonDisponibile, SorgenteFireWeb

    jpeg = cv2.imencode(".jpg", np.full((1080, 1920, 3), 90, np.uint8))[1].tobytes()

    def sito(interrotti):
        class Sito:
            immagini = 0

            def get(self, url, **k):
                class Risposta:
                    def raise_for_status(self):
                        pass
                r = Risposta()
                if "GetCamPan" in url:
                    r.text = "147.07\n"
                    return r
                Sito.immagini += 1
                if Sito.immagini <= interrotti:
                    # il messaggio vero del 27/09
                    raise ChunkedEncodingError("Connection broken: IncompleteRead"
                                               "(307360 bytes read, 793 more expected)")
                r.content, r.headers = jpeg, {"Last-Modified": f"scatto {Sito.immagini}"}
                return r
        return Sito

    Sito = sito(interrotti=1)
    sorgente = SorgenteFireWeb("29", 147.07)
    sorgente._sessione, sorgente._attendi = (lambda: Sito()), (lambda secondi: None)
    sorgente.leggi()
    assert Sito.immagini == 2, "uno scaricamento interrotto ha fatto perdere il minuto"

    Sito = sito(interrotti=1000)
    sorgente = SorgenteFireWeb("29", 147.07)
    sorgente._sessione, sorgente._attendi = (lambda: Sito()), (lambda secondi: None)
    try:
        sorgente.leggi()
    except FrameNonDisponibile as exc:
        assert "IncompleteRead" in str(exc), f"l'errore non dice perché: {exc}"
    else:
        raise AssertionError("un sito che interrompe ogni scaricamento consegna un fotogramma")
    assert Sito.immagini == FIREWEB_TENTATIVI_SCARICAMENTO, (
        f"{Sito.immagini} tentativi: con il sito irraggiungibile la lettura deve "
        f"arrendersi presto, o la barra resta su NORMALE per minuti")


@prova("FireWeb: un errore di rete non stampa la password della telecamera")
def _fireweb_errore_mascherato():
    from vesta.sorgenti import FrameNonDisponibile, SorgenteFireWeb

    class _RichiesteRotte:
        @staticmethod
        def get(*a, **k):
            raise OSError("connessione rifiutata da rtsp://vab:CorriereDelFuoco9@10.0.0.9/main")
        head = get

    sorgente = SorgenteFireWeb("29", -109.6)
    sorgente._sessione = lambda: _RichiesteRotte
    try:
        sorgente.leggi()
    except FrameNonDisponibile as exc:
        messaggio = str(exc)
    else:
        raise AssertionError("un errore di rete deve diventare FrameNonDisponibile")
    assert "CorriereDelFuoco9" not in messaggio, f"password in chiaro: {messaggio}"
    assert "CorriereDelFuoco9" not in (sorgente.ultimo_errore or ""), sorgente.ultimo_errore
    assert sorgente.catture_fallite == 1


@prova("interfaccia: i limiti dei campi vengono dalla configurazione, non dalla pagina")
def _limiti_una_tabella_sola():
    import re
    from vesta.config import LIMITI, Config

    sorgente = (RADICE / "vesta" / "nativa" / "pagine" / "impostazioni.py"
                ).read_text(encoding="utf-8")

    for riga_n, riga in enumerate(sorgente.splitlines(), 1):
        if "setRange(" in riga:
            assert re.search(r"setRange\(0(\.0)?, 999999(\.0)?\)", riga), (
                f"impostazioni.py:{riga_n}: intervallo definito nella pagina ({riga.strip()}). "
                f"I limiti torneranno a divergere: li applica _applica_limiti() da "
                f"Config.dati_mascherati()['limiti'].")

    corpo = sorgente[sorgente.index("def _applica_limiti"):]
    corpo = corpo[:corpo.index(chr(10) + "    def ", 1)]
    fuori = (sorgente.count("setMinimum(") + sorgente.count("setMaximum(")
             - corpo.count("setMinimum(") - corpo.count("setMaximum("))
    assert fuori == 0, (
        f"{fuori} chiamate a setMinimum/setMaximum fuori da _applica_limiti: "
        f"è la seconda tabella che non deve esistere.")

    numerici = set(re.findall(r"self\._(?:intero|decimale)\(\s*[\"']([a-z_]+)[\"']",
                              sorgente))
    scoperti = sorted(numerici - set(LIMITI))
    assert not scoperti, (
        f"campi numerici senza limite in config.LIMITI: {scoperti}. "
        f"Restano sul segnaposto 0-999999 e accettano qualunque valore.")

    assert "limiti" in Config().dati_mascherati(), (
        "Config.dati_mascherati() non espone più i limiti: _applica_limiti riceve {}")


@prova("notifiche: il messaggio contiene azimut, persistenza e confidenze")
def _notifiche():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram
    n = NotificatoreTelegram(postazione="sez. C.M.")
    testo = n.componi_messaggio({"istante": datetime(2026, 8, 30, 3, 14), "azimut": 212.4,
                       "conteggio": 4, "minuti_persistenza": 6.0,
                       "confidenza_rilevatore": 0.68, "punteggio_verifica": 0.81})
    for atteso in ("sez. C.M.", "212", "SSO", "4 rilevamenti", "0.68", "0.81"):
        assert atteso in testo, f"manca '{atteso}' nel messaggio"


@prova("configurazione: un file danneggiato non fa perdere la calibrazione")
def _config_atomica():
    from vesta.config import Config, Telecamera
    base = Path(os.environ["VESTA_DATI"]) / "prova-atomica"
    base.mkdir(exist_ok=True)
    f = base / "config.json"

    c = Config(postazione="sez. C.M.", telegram_token="segreto",
               telecamere=[Telecamera(azimut_centro=212.0)])
    c.salva(f)
    assert not f.with_name(f.name + ".tmp").exists(), "il file temporaneo è rimasto lì"
    c.postazione = "sez. C.M. 2"
    c.salva(f)
    riserva = f.with_name(f.name + ".bak")
    assert riserva.exists(), "nessuna copia di riserva dopo il secondo salvataggio"

    f.write_text('{"postazione": "Come', encoding="utf-8")
    riletta = Config.carica(f)
    assert riletta.telegram_token == "segreto", "token perso"
    assert riletta.telecamere[0].azimut_centro == 212.0, "azimut di calibrazione perso"
    assert Config._da_file(f).telecamere[0].azimut_centro == 212.0, \
        "il file non è stato ripristinato"


@prova("archivio: le immagini degli scarti vengono campionate, quelle delle allerte no")
def _foto_scarti_campionate():
    import threading
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import MotoreTelecamera, INTERVALLO_FOTO_SCARTI_MINUTI

    m = MotoreTelecamera.__new__(MotoreTelecamera)
    m.config = Config()
    m._ultima_foto_scarto = None
    m._lock = threading.Lock()

    inizio = datetime(2026, 9, 1, 12, 0)
    tenute = sum(1 for i in range(60)
                 if m._salva_foto_scarto_se_dovuta({"stato": "scartato_verifica"},
                                     inizio + timedelta(minutes=i)))
    attese = 60 // INTERVALLO_FOTO_SCARTI_MINUTI
    assert tenute == attese, f"su un'ora di scarti ne ha tenute {tenute}, attese {attese}"

    assert m._salva_foto_scarto_se_dovuta({"stato": "allerta"}, inizio) is False, \
        "l'allerta non deve essere gestita qui (si salva sempre, a monte)"


@prova("notifiche: ogni tipo di messaggio ha un'intestazione diversa")
def _intestazioni_distinte():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram
    n = NotificatoreTelegram(postazione="sez. C.M.")
    base = {"istante": datetime(2026, 8, 30, 3, 14), "confidenza_rilevatore": 0.6,
            "punteggio_verifica": 0.7, "conteggio": 3, "minuti_persistenza": 4.0}
    prime = {
        "allerta": n.componi_messaggio({**base, "azimut": 10.0}).splitlines()[0],
        "tecnico": n.componi_messaggio({**base, "avviso_tecnico": "telecamera non raggiungibile"}).splitlines()[0],
        "prova": n.componi_messaggio({**base, "prova": True}).splitlines()[0],
        "rapporto": n.componi_messaggio({**base, "rapporto_giornaliero": "tutto regolare"}).splitlines()[0],
        "rapporto_con_anomalie": n.componi_messaggio({**base, "rapporto_giornaliero": "anomalie",
                                            "rapporto_regolare": False}).splitlines()[0],
        "ripartenza": n.componi_messaggio({**base, "ripartenza": "Windows riavviato"}).splitlines()[0],
    }
    assert len(set(prime.values())) == len(prime), f"intestazioni ripetute: {prime}"
    assert "ALLERTA FUMO" in prime["allerta"]
    assert "ALLERTA" not in prime["tecnico"] and "ALLERTA" not in prime["rapporto"], prime
    assert "ALLERTA" not in prime["ripartenza"], prime


@prova("notifiche: l'invio non blocca il motore e l'esito torna all'evento")
def _coda_invio():
    import time
    from vesta.notifiche import CodaInvio, EsitoInvio, NotificatoreTelegram

    class Lento(NotificatoreTelegram):
        def invia(self, evento, immagine=None):
            time.sleep(0.4)
            return EsitoInvio(True, "consegnato")

    coda = CodaInvio(Lento(token="x", chat_id="y", invio_attivo=True))
    conclusi = []
    coda.al_termine_consegna = lambda ev, es: conclusi.append((ev, es))
    coda.avvia()
    try:
        evento = {"id": 7, "dettaglio": "in consegna"}
        t0 = time.monotonic()
        assert coda.accoda(evento), "l'evento non è stato accodato"
        durata = time.monotonic() - t0
        assert durata < 0.05, f"il motore è rimasto bloccato {durata:.3f} s"

        scadenza = time.monotonic() + 5
        while not conclusi and time.monotonic() < scadenza:
            time.sleep(0.05)
        assert conclusi, "la consegna non si è mai conclusa"
        assert conclusi[0][1].consegnato
        assert conclusi[0][0] is evento, "l'esito è tornato su un altro evento"
    finally:
        coda.ferma()


def _supervisore_con_rete(nome_db: str):
    import threading
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore
    from vesta.notifiche import CodaInvio, EsitoInvio, NotificatoreTelegram

    class Rete(NotificatoreTelegram):
        attiva = False
        bloccata = None

        def invia(self, evento, immagine=None):
            if self.bloccata is not None:
                self.bloccata.wait(5)
            if not self.invio_attivo:
                return EsitoInvio(False, "invio disattivato (simulazione)", simulato=True)
            self.testi.append(self.componi_messaggio(evento))
            if self.attiva:
                return EsitoInvio(True, "consegnato")
            return EsitoInvio(False, "ConnectionError: rete assente")

    sup = Supervisore.__new__(Supervisore)
    sup._config = Config(invio_attivo=True, telegram_token="1:a", telegram_chat_id="2",
                         rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
    f = Path(os.environ["VESTA_DATI"]) / nome_db
    if f.exists():
        f.unlink()
    sup.storico = Storico(f)
    sup.notificatore = Rete(token="1:a", chat_id="2", invio_attivo=True, postazione="Sede")
    sup.notificatore.testi = []
    sup.coda = CodaInvio(sup.notificatore)
    sup.coda.al_termine_consegna = sup._consegna_conclusa
    sup.motori = {}
    sup._ultimo_reinvio = None
    sup.memoria_mb = 0.0
    sup._memoria_riferimento = 0.0
    sup.esito_copia = None
    sup.stato_accesso_automatico = lambda: None
    sup.leggi_modifiche = lambda dal=None, al=None: []
    return sup, threading


def _attendi_coda(coda, identificativi, secondi=10.0):
    import time
    scadenza = time.monotonic() + secondi
    while any(coda.in_coda(i) for i in identificativi) and time.monotonic() < scadenza:
        time.sleep(0.02)
    assert not any(coda.in_coda(i) for i in identificativi), "la coda non si è svuotata"


@prova("reinvio: l'allerta non consegnata riparte con la rete e dopo un riavvio, con il ritardo scritto")
def _reinvio_allerte():
    from datetime import datetime, timedelta
    from vesta.notifiche import EsitoInvio

    sup, _ = _supervisore_con_rete("prova-reinvio.db")
    st = sup.storico
    adesso = datetime.now()
    prima = adesso - timedelta(minutes=30)
    # un'allerta rimasta in coda quando VESTA si è chiusa
    allerta = {"istante": prima, "stato": "allerta", "allerta": True, "telecamera": "Nord",
               "azimut": 101.0, "azimut_min": 95.0, "azimut_max": 108.0,
               "posizione": (43.8, 10.9), "conteggio": 3, "minuti_persistenza": 6.0,
               "confidenza_rilevatore": 0.31, "soglia_rilevamento": 0.2,
               "punteggio_verifica": 0.55, "soglia_verifica": 0.4,
               "verifica_concorde": False, "allerta_ripetuta": True,
               "dettaglio": "in consegna", "creato_il": prima}
    originale = sup.notificatore.componi_messaggio(dict(allerta))
    id_allerta = st.registra(allerta, allerta)
    id_simulata = st.registra({**allerta, "creato_il": prima})
    st.aggiorna_consegna(id_simulata, None, "invio disattivato (simulazione)")
    vecchia = {**allerta, "istante": adesso - timedelta(days=2),
               "creato_il": adesso - timedelta(days=2)}
    id_vecchia = st.registra(vecchia, dict(vecchia))
    st.registra({**allerta, "stato": "notifica_sospesa"})
    try:
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, [id_allerta, id_simulata, id_vecchia])
        testi = sup.notificatore.testi
        assert len(testi) == 1, (
            f"rete assente: {len(testi)} tentativi invece di uno. Un reinvio deve fare "
            f"un tentativo solo, o tiene ferma la coda per 15 minuti")
        assert st.per_id(id_allerta)["consegnato"] == 0, "un tentativo fallito l'ha tolta dai reinvii"
        assert testi[0] == originale, (
            f"il messaggio ricomposto dallo storico è diverso:\n{testi[0]}\n---\n{originale}")
        assert "in ritardo di 30 min" in testi[0], f"il ritardo non è scritto:\n{testi[0]}"

        sup._reinvio_se_dovuto(adesso, False)
        assert sup.coda.in_attesa == 0 and len(testi) == 1, "reinvio ripetuto prima dell'intervallo"

        sup.notificatore.attiva = True
        sup._ultimo_reinvio = None
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, [id_allerta])
        assert len(testi) == 2, f"tornata la rete, messaggi inviati: {len(testi) - 1}"
        assert st.per_id(id_allerta)["consegnato"] == 1, "consegnata ma ancora da reinviare"
        assert st.per_id(id_simulata)["consegnato"] is None, (
            "un'allerta registrata con l'invio spento parte quando lo si accende")
        assert st.per_id(id_vecchia)["consegnato"] == 0, "la riga oltre il giorno è cambiata"

        sup._ultimo_reinvio = None
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, [id_allerta])
        assert len(testi) == 2, "un'allerta consegnata è partita una seconda volta"

    finally:
        sup.coda.ferma()


@prova("reinvio: niente doppioni dalla coda, e il rapporto conta le allerte non consegnate")
def _reinvio_senza_doppioni():
    from datetime import datetime, timedelta

    sup, threading = _supervisore_con_rete("prova-reinvio-doppioni.db")
    st = sup.storico
    adesso = datetime.now()
    sup.notificatore.bloccata = threading.Event()
    # i 15 minuti di tentativi dell'allerta nuova, scaduti subito
    sup.coda.minuti_massimi_tentativi = 0.0
    try:
        allerta = {"istante": adesso, "stato": "allerta", "allerta": True,
                   "telecamera": "Nord", "azimut": 90.0, "dettaglio": "in consegna"}
        with sup.coda.prenotazione:
            allerta["id"] = st.registra(allerta, allerta)
            sup.coda.accoda(allerta)
        sup._reinvio_se_dovuto(adesso, False)
        sup.notificatore.bloccata.set()
        _attendi_coda(sup.coda, [allerta["id"]], secondi=20)
        assert len(sup.notificatore.testi) == 1, (
            f"messaggi partiti: {len(sup.notificatore.testi)}. Il reinvio ha accodato "
            f"un'allerta ancora in consegna")
        sup.notificatore.bloccata = None

        assert st.non_consegnate(adesso - timedelta(hours=24)) == 1
        sup._rapporto_giornaliero_se_dovuto(adesso.replace(hour=max(8, adesso.hour)), False)
        rapporto = st.ultimi(1)[0]
        _attendi_coda(sup.coda, [rapporto["id"]])
        testo = sup.notificatore.testi[-1]
        assert "ancora da consegnare: 1" in testo, f"il rapporto non le conta:\n{testo}"
        assert "CON ANOMALIE" in testo, "un'allerta non consegnata non è un giorno regolare"
        rapporto = st.per_id(rapporto["id"])
        assert rapporto["consegnato"] == 0 and "Telecamere attive" in rapporto["dettaglio"], (
            f"il rapporto non consegnato ha perso il testo o lo stato: {rapporto}")

        sup.notificatore.attiva = True
        sup._ultimo_reinvio = None
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, [rapporto["id"], allerta["id"]])
        rapporto = st.per_id(rapporto["id"])
        assert rapporto["consegnato"] == 1, "il rapporto non è stato reinviato"
        assert "Telecamere attive" in rapporto["dettaglio"], (
            f"la consegna ha sostituito il testo del rapporto: {rapporto['dettaglio']}")
    finally:
        sup.coda.ferma()


@prova("reinvio: salvare le impostazioni durante un invio non ferma la coda dei messaggi")
def _coda_dopo_riavvio():
    import threading
    from vesta.notifiche import CodaInvio, EsitoInvio

    partiti = []
    in_corso, libera = threading.Event(), threading.Event()

    class Lento:
        def invia(self, evento, immagine=None):
            in_corso.set()
            libera.wait(5)
            partiti.append(evento["id"])
            return EsitoInvio(True, "consegnato")

    coda = CodaInvio(Lento())
    try:
        coda.accoda({"id": 1})
        coda.accoda({"id": 2})
        assert in_corso.wait(5), "l'invio non è partito"
        # Supervisore.riavvia() con un tentativo più lungo dell'attesa di ferma()
        coda.ferma(attesa=0.05)
        coda.avvia()
        libera.set()
        _attendi_coda(coda, [1, 2])
        # dopo il segnale di arresto rimasto in coda
        coda.accoda({"id": 3})
        _attendi_coda(coda, [3])
        assert partiti == [1, 2, 3], f"messaggi partiti: {partiti}"
    finally:
        libera.set()
        coda.ferma()
    assert not coda._thread.is_alive(), "ferma() non arresta più l'invio"


def _motore_per_allerte(sup, simulato=False):
    import threading
    from vesta.config import Telecamera
    from vesta.motore import MotoreTelecamera

    m = MotoreTelecamera.__new__(MotoreTelecamera)
    m.telecamera = Telecamera(nome="Nord")
    m.storico, m.coda, m.notificatore = sup.storico, sup.coda, sup.notificatore
    m.sorgente = type("Sorgente", (), {"tempo_simulato": simulato})()
    m._lock = threading.Lock()
    m.eventi_recenti = []
    return m


def _allerta_di_prova(istante):
    return {"istante": istante, "stato": "allerta", "allerta": True, "telecamera": "Nord",
            "azimut": 90.0, "dettaglio": "in consegna"}


@prova("reinvio: le allerte di una dimostrazione o nate con l'invio spento non ripartono, quelle dovute sì")
def _reinvio_solo_dovute():
    from datetime import datetime

    sup, _ = _supervisore_con_rete("prova-reinvio-dovute.db")
    st, adesso = sup.storico, datetime.now()
    sup.coda.minuti_massimi_tentativi = 0.0

    def nasce(simulato):
        ev = _allerta_di_prova(adesso)
        _motore_per_allerte(sup, simulato)._registra_e_accoda(ev, None)
        _attendi_coda(sup.coda, [ev["id"]])
        return ev["id"]

    def reinvia():
        prima = len(sup.notificatore.testi)
        sup._ultimo_reinvio = None
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, range(1, 10))
        return len(sup.notificatore.testi) - prima

    try:
        nasce(simulato=True)
        assert len(sup.notificatore.testi) == 1, "il primo invio della dimostrazione è cambiato"
        assert reinvia() == 0, "chiusa la dimostrazione, la sua allerta parte come vera"
        assert st.non_consegnate(adesso) == 0, "il rapporto conta l'allerta della dimostrazione"

        sup.notificatore.invio_attivo = False
        nasce(simulato=False)
        sup.notificatore.invio_attivo = True
        assert reinvia() == 0, "un'allerta nata con l'invio spento parte quando lo si accende"

        # dovuta, ma elaborata dalla coda mentre l'invio era spento
        ev = _allerta_di_prova(adesso)
        ev["id"] = st.registra(ev, ev)
        sup.notificatore.invio_attivo = False
        sup.coda.accoda(ev)
        _attendi_coda(sup.coda, [ev["id"]])
        sup.notificatore.invio_attivo = True
        assert reinvia() == 1, "spegnere e riaccendere l'invio ha perso un'allerta dovuta"
    finally:
        sup.coda.ferma()


@prova("reinvio: un'allerta consegnata non riparte se lo storico non si può scrivere")
def _reinvio_storico_bloccato():
    import sqlite3
    from datetime import datetime

    sup, _ = _supervisore_con_rete("prova-reinvio-bloccato.db")
    st, adesso = sup.storico, datetime.now()
    sup.notificatore.attiva = True
    ev = _allerta_di_prova(adesso)
    ev["id"] = st.registra(ev, ev)
    vera = st._connetti

    def sola_lettura():
        c = vera()
        c.execute("PRAGMA query_only = ON")
        return c

    def giro():
        sup._ultimo_reinvio = None
        sup._reinvio_se_dovuto(adesso, False)
        _attendi_coda(sup.coda, [ev["id"]])

    try:
        st._connetti = sola_lettura
        for _ in range(3):
            giro()
        assert len(sup.notificatore.testi) == 1, (
            f"stessa allerta inviata {len(sup.notificatore.testi)} volte")
        st._connetti = vera
        giro()
        assert len(sup.notificatore.testi) == 1, "sbloccato lo storico, l'allerta è ripartita"
        assert st.per_id(ev["id"])["consegnato"] == 1, "l'esito non è stato scritto dopo lo sblocco"
    finally:
        st._connetti = vera
        sup.coda.ferma()


@prova("rapporto: un'allerta mai consegnata resta nel rapporto finché uno non arriva")
def _rapporto_allerte_scadute():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import etichetta_evento

    sup, _ = _supervisore_con_rete("prova-rapporto-scadute.db")
    st = sup.storico
    sup.coda.minuti_massimi_tentativi = 0.0
    otto = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)

    def rapporto(giorno):
        sup._rapporto_giornaliero_se_dovuto(giorno, False)
        riga = st.ultimi(1)[0]
        assert riga["stato"] == "rapporto_giornaliero", riga
        _attendi_coda(sup.coda, [riga["id"]])
        return sup.notificatore.testi[-1]

    try:
        ev = _allerta_di_prova(otto - timedelta(days=2, hours=1))
        ev["id"] = st.registra(ev, ev)
        assert "ancora da consegnare: 1" in rapporto(otto - timedelta(days=2))
        assert "mai consegnate: 1" in rapporto(otto - timedelta(days=1))
        sup.notificatore.attiva = True
        testo = rapporto(otto)
        assert "mai consegnate: 1" in testo and "CON ANOMALIE" in testo, (
            f"l'allerta persa sparisce dal primo rapporto che arriva:\n{testo}")
        assert "mai consegnate" not in rapporto(otto + timedelta(days=1)), (
            "già comunicata, ma il rapporto la ripete")
        assert "(non consegnata)" in etichetta_evento(st.per_id(ev["id"]))[0], (
            "oltre le 24 ore lo Storico dice ancora che è da consegnare")
        # consegnato un rapporto che la dava in attesa, e poi scaduta
        ev = _allerta_di_prova(otto + timedelta(days=1, hours=23))
        ev["id"] = st.registra(ev, ev)
        assert "ancora da consegnare: 1" in rapporto(otto + timedelta(days=2))
        assert "mai consegnate: 1" in rapporto(otto + timedelta(days=3)), (
            "scaduta dopo un rapporto che prometteva il reinvio, e nessuno lo dice")
    finally:
        sup.coda.ferma()


@prova("reinvio: un'allerta nuova passa davanti, una che fallisce non ferma le altre, sospesi non partono")
def _reinvio_precedenza():
    import threading
    from vesta.notifiche import CodaInvio, EsitoInvio

    partiti, in_corso, libera = [], threading.Event(), threading.Event()
    esiti = {}

    class Lento:
        def invia(self, evento, immagine=None):
            partiti.append(evento["id"])
            in_corso.set()
            libera.wait(5)
            return esiti.get(evento["id"], EsitoInvio(True, "consegnato"))

    def prova_giro(nuovo=None, ammesso=lambda: True):
        partiti.clear(), in_corso.clear(), libera.clear()
        coda = CodaInvio(Lento())
        coda.reinvio_ammesso = ammesso
        try:
            for i in (1, 2, 3):
                coda.accoda({"id": i, "reinvio": True})
            if ammesso():
                assert in_corso.wait(5)
            if nuovo:
                coda.accoda({"id": nuovo})
            libera.set()
            _attendi_coda(coda, [1, 2, 3, nuovo])
            return list(partiti)
        finally:
            libera.set()
            coda.ferma()

    assert prova_giro(nuovo=9) == [1, 9, 2, 3], f"ordine di partenza: {partiti}"
    esiti[1] = EsitoInvio(False, "ConnectionError: rete assente")
    assert prova_giro() == [1, 2, 3], f"un messaggio che fallisce ferma gli altri: {partiti}"
    assert prova_giro(ammesso=lambda: False) == [], "notifiche sospese, ma i reinvii partono"


def _coda_finta(metodi):
    import threading
    return type("Coda", (), {"prenotazione": threading.Lock(),
                             "in_coda": lambda self, identificativo: False, **metodi})()


def _motore_simulato(errori: int = 0, ultimo=None, nome: str = "Telecamera 1"):
    return type("MotoreSimulato", (), {
        "errori_consecutivi": errori, "ultimo_errore": ultimo, "cicli": 0,
        "telecamera": type("TelecameraSimulata", (), {"nome": nome})(),
    })()


@prova("rapporto giornaliero: un messaggio al giorno all'ora impostata, mai due")
def _rapporto_giornaliero():
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore
    from vesta.notifiche import CodaInvio, NotificatoreTelegram

    c = Config(rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
    m = Supervisore.__new__(Supervisore)
    m._config = c
    m.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-rapporto.db")
    m.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    m.coda = CodaInvio(m.notificatore)
    m.motori = {"Telecamera 1": _motore_simulato()}
    m.memoria_mb = 0.0
    m._memoria_riferimento = 0.0
    m.stato_accesso_automatico = lambda: None
    partiti = []
    m.coda.accoda = lambda ev, immagine=None: partiti.append(ev) or True

    giorno = datetime(2026, 9, 1)
    def inviati_alle(quando, simulato=False):
        prima = len(partiti)
        m._rapporto_giornaliero_se_dovuto(quando, simulato)
        return len(partiti) - prima

    assert inviati_alle(giorno.replace(hour=7, minute=59)) == 0, "inviato prima dell'ora"
    assert inviati_alle(giorno.replace(hour=8)) == 1, "il rapporto non è stato inviato"
    assert inviati_alle(giorno.replace(hour=8, minute=1)) == 0, "rapporto ripetuto"
    assert inviati_alle(giorno.replace(hour=23, minute=59)) == 0, "rapporto ripetuto"
    assert inviati_alle((giorno + timedelta(days=1)).replace(hour=8)) == 1, "non inviato il giorno successivo"
    assert inviati_alle((giorno + timedelta(days=2)).replace(hour=8), simulato=True) == 0

    m.motori = {"Telecamera 1": _motore_simulato(47, "timeout RTSP")}
    inviati_alle((giorno + timedelta(days=2)).replace(hour=9))
    assert partiti[-1]["rapporto_regolare"] is False, "rapporto 'tutto regolare' con la telecamera non raggiungibile"
    assert "47" in partiti[-1]["rapporto_giornaliero"], partiti[-1]["rapporto_giornaliero"]


@prova("dipendenze: il lock con gli hash rispetta gli intervalli dei requisiti")
def _lock_dipendenze():
    import re
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    radice = Path(__file__).resolve().parent.parent
    testo = (radice / "requisiti-windows.lock.txt").read_text(encoding="utf-8")
    bloccate = {}
    for blocco in re.split(r"\n(?=\S)", testo):
        m = re.match(r"([A-Za-z0-9_.-]+)==(\S+)", blocco)
        if m:
            assert "--hash=sha256:" in blocco, f"{m.group(1)} nel lock senza hash"
            bloccate[canonicalize_name(m.group(1))] = m.group(2)
    # Dependabot aggiorna gli intervalli e non il lock: un lock rimasto indietro
    # installerebbe in CI versioni che requisiti.txt non ammette piu'
    for nome in ("requisiti.txt", "requisiti-compilazione.txt"):
        for riga in (radice / nome).read_text(encoding="utf-8").splitlines():
            riga = riga.split("#", 1)[0].strip()
            if not riga or riga.startswith("-r"):
                continue
            requisito = Requirement(riga)
            versione = bloccate.get(canonicalize_name(requisito.name))
            assert versione, f"{requisito.name} di {nome} manca nel lock: va rigenerato"
            assert requisito.specifier.contains(versione, prereleases=True), (
                f"il lock installa {requisito.name} {versione}, che {nome} non ammette "
                f"({requisito.specifier}): va rigenerato")


@prova("pesi: lo scaricamento è fissato alla revisione misurata e ne controlla lo sha256")
def _pesi_revisione_fissata():
    import hashlib
    from strumenti.scarica import verifica_sha256
    from vesta.config import PESI_DISPONIBILI, PESI_PREDEFINITI

    voce = PESI_DISPONIBILI[PESI_PREDEFINITI]
    assert len(voce.get("revisione") or "") == 40 and len(voce.get("sha256") or "") == 64, (
        "i pesi predefiniti non hanno revisione e sha256: un aggiornamento del repository "
        "cambierebbe il modello senza che le misure lo sappiano")
    file = Path(tempfile.mkdtemp(dir=os.environ["VESTA_DATI"])) / "pesi.tar.gz"
    file.write_bytes(b"contenuto di prova")
    giusto = hashlib.sha256(b"contenuto di prova").hexdigest()
    assert verifica_sha256(file, giusto) is None
    assert verifica_sha256(file, "0" * 64), "un file diverso da quello atteso è stato accettato"


@prova("accesso automatico: lo stato di Windows si legge senza ambiguità")
def _accesso_automatico_valutazione():
    from vesta.accesso_automatico import valuta

    utente = "SEDE\\postazione"
    assert not valuta({}, utente).funziona, "senza valori l'accesso automatico risulta attivo"
    pronto = valuta({"AutoAdminLogon": "1", "DefaultUserName": "postazione",
                     "DefaultDomainName": "SEDE"}, utente)
    assert pronto.funziona and not pronto.problemi, pronto
    # account locale: Windows a volte non scrive il dominio
    assert valuta({"AutoAdminLogon": "1", "DefaultUserName": "Postazione"}, utente).funziona

    altro = valuta({"AutoAdminLogon": "1", "DefaultUserName": "mario"}, utente)
    assert not altro.funziona and "mario" in altro.descrizione(), (
        "attivo per un altro utente: VESTA, che parte all'accesso di 'postazione', non ripartirebbe")
    limitato = valuta({"AutoAdminLogon": "1", "DefaultUserName": "postazione",
                       "AutoLogonCount": 1}, utente)
    assert not limitato.funziona, "un accesso automatico che si spegne da solo non è pronto"
    hello = valuta({"AutoAdminLogon": "1", "DefaultUserName": "postazione",
                    "DevicePasswordLessBuildVersion": 2}, utente)
    assert not hello.funziona, "con 'solo Windows Hello' l'accesso automatico non funziona"
    in_chiaro = valuta({"AutoAdminLogon": "1", "DefaultUserName": "postazione",
                        "password_in_chiaro": True}, utente)
    assert in_chiaro.funziona and any("chiaro" in p for p in in_chiaro.problemi), (
        "una password in chiaro nel registro funziona, ma va segnalata")


@prova("accesso automatico: la password si verifica prima di salvarla e non finisce mai nei testi")
def _accesso_automatico_configurazione():
    import logging
    from vesta.accesso_automatico import (SENZA_PASSWORD, WINLOGON, ErroreAccesso,
                                          configura)

    segreta = "Cavallo-Batteria-77"

    class Registro:
        def __init__(self):
            self.valori = {(WINLOGON, "DefaultPassword"): "vecchia in chiaro",
                           (WINLOGON, "AutoLogonCount"): 2,
                           (SENZA_PASSWORD, "DevicePasswordLessBuildVersion"): 2}

        def leggi_valori(self):
            v = {nome: valore for (_, nome), valore in self.valori.items()}
            v["password_in_chiaro"] = (WINLOGON, "DefaultPassword") in self.valori
            v.pop("DefaultPassword", None)
            return v

        def scrivi(self, percorso, nome, valore):
            self.valori[(percorso, nome)] = valore

        def elimina(self, percorso, nome):
            self.valori.pop((percorso, nome), None)

    segreti = []
    righe_log = []

    class Raccogli(logging.Handler):
        def emit(self, record):
            righe_log.append(record.getMessage())
    raccoglitore = Raccogli()
    logging.getLogger().addHandler(raccoglitore)
    try:
        def password_sbagliata(nome, dominio, password):
            raise ErroreAccesso(f"la password non è corretta per {dominio}\\{nome}")
        registro = Registro()
        try:
            configura("SEDE\\postazione", segreta, registro=registro,
                      segreto=segreti.append, verifica=password_sbagliata)
        except ErroreAccesso as errore:
            assert segreta not in str(errore)
        else:
            raise AssertionError("una password sbagliata è stata accettata")
        assert not segreti and (WINLOGON, "AutoAdminLogon") not in registro.valori, (
            "con la password sbagliata qualcosa è stato scritto: dopo un riavvio Windows "
            "si fermerebbe alla schermata di accesso")

        stato, avvisi = configura("SEDE\\postazione", segreta, registro=registro,
                                  segreto=segreti.append, verifica=lambda *a: None)
    finally:
        logging.getLogger().removeHandler(raccoglitore)

    assert segreti == [segreta], "la password non è finita nel segreto cifrato"
    assert stato.funziona, stato
    assert (WINLOGON, "DefaultPassword") not in registro.valori, (
        "la vecchia password in chiaro è rimasta nel registro")
    assert (WINLOGON, "AutoLogonCount") not in registro.valori
    assert registro.valori[(SENZA_PASSWORD, "DevicePasswordLessBuildVersion")] == 0 and avvisi
    testi = [stato.descrizione(), *stato.problemi, *avvisi, *righe_log]
    assert not any(segreta in t for t in testi), "la password compare in un testo o nel registro"


@prova("più telecamere: verifica temporale e intervallo si scelgono per telecamera")
def _parametri_per_telecamera():
    from vesta.config import Config, Telecamera
    from vesta.motore import MotoreTelecamera

    sede = Telecamera(nome="Sede", sorgente="sintetica")
    montalbano = Telecamera(nome="Montalbano", sorgente="sintetica",
                            modo_verifica="disattivata", intervallo_secondi=120)
    c = Config(telecamere=[sede, montalbano], modo_verifica="richiesta", persistenza_k=3,
               persistenza_n=14)
    assert c.modo_verifica_di(sede) == "richiesta" and c.intervallo_di(sede) == 60
    assert c.modo_verifica_di(montalbano) == "disattivata" and c.intervallo_di(montalbano) == 120
    assert not c.errori(), c.errori()

    rilevatore = type("R", (), {"nome": "finto", "simulato": True,
                                "analizza": lambda self, frame: None})()
    pipeline = {}
    for t in (sede, montalbano):
        m = MotoreTelecamera(c, t, rilevatore=rilevatore)
        m.prepara()
        pipeline[t.nome] = (m.pipeline.modo_verifica, m.istantanea()["intervallo_secondi"])
    assert pipeline == {"Sede": ("richiesta", 60), "Montalbano": ("disattivata", 120)}, (
        f"{pipeline}: spegnere la verifica su Montalbano l'ha cambiata anche sulla sede")

    # un config.json scritto prima resta identico: nessun valore proprio
    vecchia = Telecamera.da_dizionario({"nome": "x", "sorgente": "0"})
    assert vecchia.modo_verifica is None and vecchia.intervallo_secondi is None
    # il vincolo K>=3 vale anche quando la verifica è spenta su una sola telecamera
    fragile = Config(telecamere=[sede, montalbano], persistenza_k=2)
    assert any("Montalbano" in e and "3 rilevamenti" in e for e in fragile.errori()), (
        fragile.errori())
    sbagliata = Config(telecamere=[Telecamera(nome="y", modo_verifica="spenta")])
    assert any("non è un valore valido" in e for e in sbagliata.errori()), sbagliata.errori()
    avvisi = " ".join(c.avvertenze())
    assert "Montalbano" in avvisi and "Sede" not in avvisi, avvisi


@prova("benchmark: il riepilogo dice quanto sono incerti i numeri")
def _statistica_benchmark():
    from strumenti.benchmark import riassumi
    from strumenti.statistica import (intervallo_wilson, limite_superiore_poisson,
                                      mcnemar_esatto)

    # i valori della baseline: 19 incendi su 30 e zero falsi in 19,7 ore
    basso, alto = intervallo_wilson(19, 30)
    assert round(basso, 3) == 0.455 and round(alto, 3) == 0.781, (basso, alto)
    assert round(limite_superiore_poisson(0, 19.67 / 24), 2) == 3.66, (
        "zero falsi in 19,7 ore sono compatibili con fino a 3,66 falsi al giorno")
    assert mcnemar_esatto(0, 5) > 0.05 > mcnemar_esatto(0, 6), (
        "servono almeno sei sequenze discordanti tutte nello stesso verso per p<0,05")
    assert mcnemar_esatto(2, 2) == 1.0

    righe = [{"sequenza": f"s{i}", "ignizione": "40", "ritardo_minuti": "10",
              "minuti_negativi": "40", "allerte_premature": "0", "secondi_calcolo": "1"}
             for i in range(3)]
    righe.append({"sequenza": "mancata", "ignizione": "40", "ritardo_minuti": "",
                  "minuti_negativi": "40", "allerte_premature": "0", "secondi_calcolo": "1"})
    s = riassumi(righe)
    assert s["ritardo_medio"] == 10 and s["ritardo_censurato_medio"] == 17.5, (
        f"{s}: la media dei soli rilevati nasconde l'incendio perso")
    assert s["rilevati_ic95"][1] < 100 and s["falsi_al_giorno_massimo_95"] > 0


@prova("controllo esterno: un segnale ogni 5 minuti, /fail se la sorveglianza è degradata")
def _controllo_esterno():
    import logging
    import sys as _sys
    from vesta.config import Config
    from vesta.motore import CONTROLLO_ESTERNO_SECONDI, Supervisore

    url = "https://hc-ping.com/1f2e3d4c-chiave-segreta"
    chiamate = []

    class Requests:
        rotto = False

        @staticmethod
        def post(destinazione, data=b"", timeout=None):
            if Requests.rotto:
                raise OSError(f"connessione rifiutata da {destinazione}")
            chiamate.append((destinazione, data.decode("utf-8")))
            return type("R", (), {"raise_for_status": lambda self: None})()

    m = Supervisore.__new__(Supervisore)
    m._config = Config(url_controllo_esterno=url, invio_attivo=True)
    m._ultimo_controllo_esterno = None
    m.istantanea = lambda: {"attivo": True, "intervallo_secondi": 60,
                            "secondi_senza_ciclo": 5, "soglie": {}}
    originale = _sys.modules.get("requests")
    _sys.modules["requests"] = Requests
    righe_log = []

    class Raccogli(logging.Handler):
        def emit(self, record):
            righe_log.append(record.getMessage())
    raccoglitore = Raccogli()
    logging.getLogger().addHandler(raccoglitore)
    try:
        m._controllo_esterno_se_dovuto()
        m._controllo_esterno_se_dovuto()
        assert [c[0] for c in chiamate] == [url], (
            f"segnali inviati: {chiamate}. Uno solo atteso entro {CONTROLLO_ESTERNO_SECONDI} s")

        m._ultimo_controllo_esterno -= CONTROLLO_ESTERNO_SECONDI
        m._config.invio_attivo = False
        m._controllo_esterno_se_dovuto()
        assert chiamate[-1][0] == url + "/fail", (
            "con l'invio delle allerte spento il servizio esterno non lo sa: chi "
            "guarda da fuori crede che la postazione avvisi")

        m._ultimo_controllo_esterno -= CONTROLLO_ESTERNO_SECONDI
        Requests.rotto = True
        m._controllo_esterno_se_dovuto()
    finally:
        logging.getLogger().removeHandler(raccoglitore)
        if originale is not None:
            _sys.modules["requests"] = originale
        else:
            _sys.modules.pop("requests", None)
    assert righe_log and not any("chiave-segreta" in r for r in righe_log), (
        f"l'indirizzo del controllo esterno è finito nel registro: {righe_log}")
    assert Config(url_controllo_esterno=url).dati_mascherati()["url_controllo_esterno"] == "***"


@prova("riavvio: alla ripartenza dopo un riavvio di Windows parte un solo messaggio")
def _ripartenza_dopo_riavvio():
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore

    def supervisore(nome_db):
        m = Supervisore.__new__(Supervisore)
        m._config = Config()
        m.storico = Storico(Path(os.environ["VESTA_DATI"]) / nome_db)
        m.motori = {}
        m.partiti = []
        m.coda = _coda_finta({"accoda": lambda self, ev, immagine=None: m.partiti.append(ev)})
        return m

    adesso = datetime(2026, 11, 2, 3, 12)
    m = supervisore("prova-ripartenza.db")
    m.storico.registra({"istante": datetime(2026, 11, 2, 2, 41), "stato": "in_osservazione"})
    m.avvio_sistema = lambda: datetime(2026, 11, 2, 3, 10)
    m._segnala_ripartenza_se_dovuta(adesso)
    assert len(m.partiti) == 1, "dopo un riavvio di Windows nessun messaggio"
    testo = m.partiti[0]["ripartenza"]
    assert "03:10" in testo and "02:41" in testo and "31 minuti" in testo, testo
    assert m.storico.ultimo_istante("ripartenza_dopo_riavvio") == adesso

    # VESTA riaperta a mano poco dopo: la stessa interruzione non si segnala due volte
    m._segnala_ripartenza_se_dovuta(adesso + timedelta(minutes=4))
    assert len(m.partiti) == 1, "la stessa interruzione segnalata due volte"

    lontano = supervisore("prova-ripartenza-lontana.db")
    lontano.avvio_sistema = lambda: adesso - timedelta(hours=2)
    lontano._segnala_ripartenza_se_dovuta(adesso)
    assert not lontano.partiti, "un avvio manuale ore dopo il riavvio non è una ripartenza"


@prova("riavvio: il rapporto giornaliero segnala l'accesso automatico non pronto")
def _rapporto_accesso_automatico():
    from datetime import datetime
    from vesta.accesso_automatico import valuta
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore

    m = Supervisore.__new__(Supervisore)
    m._config = Config(rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
    m.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-rapporto-accesso.db")
    m.motori = {"Telecamera 1": _motore_simulato()}
    m.memoria_mb = m._memoria_riferimento = 0.0
    partiti = []
    m.coda = _coda_finta({"accoda": lambda self, ev, immagine=None: partiti.append(ev)})
    m.stato_accesso_automatico = lambda: valuta({}, "SEDE\\postazione")
    m._rapporto_giornaliero_se_dovuto(datetime(2026, 11, 2, 9, 0), False)
    assert partiti and partiti[-1]["rapporto_regolare"] is False, (
        "rapporto 'tutto regolare' con un PC che dopo un blackout non riparte")
    assert "Accesso automatico" in partiti[-1]["rapporto_giornaliero"], partiti[-1]


@prova("copia di sicurezza: storico e config.json una volta al giorno, ultime copie conservate")
def _copia_di_sicurezza():
    import sqlite3
    from datetime import datetime, timedelta
    from vesta import config as cfgmod
    from vesta.config import Config
    from vesta.motore import COPIE_CONSERVATE, Storico, Supervisore

    base = Path(tempfile.mkdtemp(prefix="copie-", dir=os.environ["VESTA_DATI"]))
    copie = base / "copie"
    m = Supervisore.__new__(Supervisore)
    m._config = Config(rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
    m.storico = Storico(base / "vesta.db")
    m.storico.registra({"istante": datetime(2026, 11, 1, 2, 41), "stato": "allerta",
                        "allerta": True})
    estranea = copie / "da-non-toccare"
    estranea.mkdir(parents=True)
    (copie / "2026-10-01.parziale").mkdir()

    originale = cfgmod.FILE_CONFIG
    cfgmod.FILE_CONFIG = base / "config.json"
    try:
        Config(postazione="Sede").salva(cfgmod.FILE_CONFIG)
        giorno = datetime(2026, 11, 1, 0, 1)
        for i in range(COPIE_CONSERVATE + 3):
            m._copia_se_dovuta(giorno + timedelta(days=i), copie)
            m._copia_se_dovuta(giorno + timedelta(days=i, hours=5), copie)
    finally:
        cfgmod.FILE_CONFIG = originale

    datate = sorted(c.name for c in copie.iterdir() if c != estranea)
    assert len(datate) == COPIE_CONSERVATE, f"copie conservate: {datate}"
    assert datate[-1] == (giorno + timedelta(days=COPIE_CONSERVATE + 2)).strftime("%Y-%m-%d"), datate
    assert estranea.exists(), "la rotazione ha eliminato una cartella che non è una copia"
    ultima = copie / datate[-1]
    with sqlite3.connect(str(ultima / "vesta.db")) as c:
        allerte = c.execute("SELECT COUNT(*) FROM eventi WHERE stato = 'allerta'").fetchone()[0]
    assert allerte == 1, "la copia dello storico non contiene l'allerta"
    assert "Sede" in (ultima / "config.json").read_text(encoding="utf-8"), "config.json non copiato"

    def guasta(destinazione):
        raise OSError("disco pieno")
    m.storico.copia_coerente = guasta
    m._copia_se_dovuta(datetime(2026, 12, 1, 0, 1), copie)
    assert not (copie / "2026-12-01").exists(), "una copia fallita ha lasciato una cartella datata"
    m.motori = {"Telecamera 1": _motore_simulato()}
    m.memoria_mb = m._memoria_riferimento = 0.0
    partiti = []
    m.coda = _coda_finta({"accoda": lambda self, ev, immagine=None: partiti.append(ev)})
    m.stato_accesso_automatico = lambda: None
    m._rapporto_giornaliero_se_dovuto(datetime(2026, 12, 1, 9, 0), False)
    assert partiti and partiti[-1]["rapporto_regolare"] is False, (
        "rapporto 'tutto regolare' con la copia di sicurezza fallita")
    assert "disco pieno" in partiti[-1]["rapporto_giornaliero"], partiti[-1]


@prova("watchdog: l'avviso sulla telecamera non raggiungibile si ripete, non viene inviato una volta sola")
def _watchdog_ripete():
    from vesta.motore import WATCHDOG_CICLI_PROMEMORIA, WATCHDOG_CICLI_AVVISO
    avvisi = [n for n in range(1, 1441)
              if (n - WATCHDOG_CICLI_AVVISO) >= 0 and (n - WATCHDOG_CICLI_AVVISO) % WATCHDOG_CICLI_PROMEMORIA == 0]
    assert avvisi[0] == WATCHDOG_CICLI_AVVISO, f"il primo avviso non è alla soglia: {avvisi[:3]}"
    assert len(avvisi) >= 3, f"in un giorno di telecamera non raggiungibile avvisa {len(avvisi)} volte"
    assert len(avvisi) <= 8, f"{len(avvisi)} avvisi al giorno sono rumore, non allarme"


@prova("registro: la password della telecamera non compare mai in una riga di log")
def _registro_maschera_credenziali():
    from vesta.config import maschera_credenziali_nel_testo

    riga = "INFO sorgente=telecamera rtsp://mario:segretissima@10.0.0.5:554/s1"
    mascherata = maschera_credenziali_nel_testo(riga)
    assert "segretissima" not in mascherata, "la password della telecamera esce dal registro!"
    assert "mario:***@" in mascherata, "l'URL non è stato mascherato, è stato tolto"


@solo_windows("avvio automatico: l'attivita' pianificata è valida e riavvia VESTA se si chiude")
def _avvio_automatico():
    import xml.etree.ElementTree as ET
    from strumenti import avvio_automatico as aa

    NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    radice = ET.fromstring(aa.xml_attivita())

    esegui = radice.find(".//t:Exec", NS)
    comando = Path(esegui.find("t:Command", NS).text)
    assert comando.exists(), f"l'attivita' punta a un eseguibile inesistente: {comando}"
    assert comando.name.lower() in ("pythonw.exe", "python.exe", "vesta.exe"), comando.name

    argomenti = esegui.find("t:Arguments", NS).text
    assert argomenti.endswith("avvia"), argomenti
    if argomenti.strip() != "avvia":
        assert Path(argomenti.rsplit(" avvia", 1)[0].strip('"')).exists(), argomenti
    assert Path(esegui.find("t:WorkingDirectory", NS).text).exists()

    # compilata, l'eseguibile è VESTA.exe e vesta.py non esiste
    import vesta.percorsi as perc
    vero = perc.compilato
    perc.compilato = lambda: True
    try:
        eseguibile, argomenti, cartella = aa.comando_attivita()
        assert argomenti == "avvia", (
            f"compilata, l'attivita' passa {argomenti!r}: sono gli argomenti di "
            f"un interprete, e VESTA.exe non li riconosce")
        assert eseguibile == Path(sys.executable).resolve()
        assert cartella == eseguibile.parent
    finally:
        perc.compilato = vero

    assert radice.find(".//t:RestartOnFailure/t:Interval", NS) is not None,         "senza RestartOnFailure l'attivita' non riavvia VESTA"
    assert radice.find(".//t:ExecutionTimeLimit", NS).text == "PT0S",         "con un limite di durata Windows chiude VESTA dopo tre giorni"
    assert radice.find(".//t:LogonTrigger", NS) is not None, "nessun trigger all'accesso: VESTA non parte mai"

    vera, aa.RADICE = aa.RADICE, Path("C:/Progetti & Prove/VESTA")
    try:
        ET.fromstring(aa.xml_attivita())
    finally:
        aa.RADICE = vera


@prova("vesta.py: l'instradatore non importa le dipendenze pesanti")
def _instradatore_leggero():
    sorgente = (Path(__file__).resolve().parent.parent / "vesta.py").read_text(encoding="utf-8")
    intestazione = sorgente.split("\ndef _avvia", 1)[0]
    for pesante in ("import cv2", "import numpy", "import onnxruntime",
                    "import PySide6", "from vesta", "from PySide6"):
        assert pesante not in intestazione, (
            f"vesta.py importa '{pesante}' in cima: l'installatore non partirà "
            f"su una macchina senza dipendenze")


@prova("analisi a tasselli: il tempo mostrato è quello del fotogramma intero, non di un tassello")
def _tempo_tutti_i_tasselli():
    import numpy as np
    from vesta.temporale import RilevatoreATasselli

    class EsitoTassello:
        def __init__(self):
            self.confidenza = 0.0
            self.millisecondi = 40.0
            self.rilevamenti = []

    class RilevatoreDiProva:
        nome = "prova"
        def analizza(self, ritaglio):
            return EsitoTassello()

    analisi = RilevatoreATasselli(RilevatoreDiProva())
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    quanti = len(analisi.tasselli(frame.shape))
    assert quanti > 1, "con un solo tassello la prova non verifica niente"

    esito = analisi.analizza(frame)
    atteso = 40.0 * quanti
    assert abs(esito.millisecondi - atteso) < 0.01, (
        f"su {quanti} tasselli riporta {esito.millisecondi:.0f} ms invece di {atteso:.0f}: "
        f"l'interfaccia mostra un {quanti}esimo del costo vero")


@prova("memoria: la misura funziona e la crescita compare nel rapporto giornaliero")
def _memoria_processo():
    from vesta.config import Config, memoria_processo_mb
    from vesta.motore import Supervisore

    mb = memoria_processo_mb()
    assert mb > 5.0, (
        f"la memoria del processo risulta {mb} MB: la misura non funziona su "
        f"questa macchina, e una perdita non si vedrebbe mai")

    def rapporto(adesso_mb, avvio_mb):
        m = Supervisore.__new__(Supervisore)
        m._config = Config()
        m.motori = {"Telecamera 1": _motore_simulato()}
        m.memoria_mb = adesso_mb
        m._memoria_riferimento = avvio_mb
        m.stato_accesso_automatico = lambda: None
        registrati = []
        m.storico = type("S", (), {
            "ultimo_istante": lambda self, stato, consegnato=False: None,
            "registra": lambda self, evento, messaggio=None: registrati.append(evento),
            "riepilogo": lambda self, giorni=7: {"cicli": 1440, "allerte": 0},
            "non_consegnate": lambda self, dal, al=None: 0,
        })()
        inviati = []
        m.coda = _coda_finta({"accoda": lambda self, ev, img=None: inviati.append(ev)})
        from datetime import datetime
        m._rapporto_giornaliero_se_dovuto(datetime(2026, 9, 1, 9, 0), False)
        assert inviati, "il rapporto non è stato inviato"
        return inviati[0]["rapporto_giornaliero"], inviati[0]["rapporto_regolare"]

    testo, sano = rapporto(520.0, 480.0)
    assert "520 MB" in testo, f"la memoria non compare nel rapporto: {testo!r}"
    assert sano is True, "40 MB di assestamento non sono una perdita"

    testo, sano = rapporto(1400.0, 480.0)
    assert sano is False, "memoria triplicata e +900 MB: il rapporto deve segnalarlo"

    testo, sano = rapporto(90.0, 40.0)
    assert sano is True, "un raddoppio da 40 a 90 MB non è una perdita"


@prova("dimostrazione: la sorgente resta in memoria, non nella configurazione")
def _dimostrazione():
    from vesta.config import Telecamera
    from vesta.motore import MotoreTelecamera

    m = MotoreTelecamera.__new__(MotoreTelecamera)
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
            "l'output è tornato a essere bufferizzato")
    finally:
        proc.kill()
        proc.wait(timeout=5)


@prova("zone escluse: un poligono non valido viene rifiutato")
def _zone_valide():
    from vesta.config import Config, Telecamera

    buona = [[[0.1, 0.1], [0.4, 0.1], [0.4, 0.3], [0.1, 0.3]]]
    assert not Config(telecamere=[Telecamera(zone_escluse=buona)]).errori(), \
        "un rettangolo normale rifiutato"

    storte = {
        "due soli punti":      [[[0.1, 0.1], [0.4, 0.1]]],
        "fuori inquadratura":  [[[0.1, 0.1], [0.4, 0.1], [2.0, 0.3]]],
        "punto a una sola coordinata": [[[0.1], [0.4, 0.1], [0.4, 0.3]]],
        "non è nemmeno una lista": "una stringa",
    }
    for che, zone in storte.items():
        assert Config(telecamere=[Telecamera(zone_escluse=zone)]).errori(), \
            f"accettata una zona {che}"

    from vesta.temporale import ZoneEscluse
    m = ZoneEscluse(buona)
    assert m.contiene((100, 100, 140, 140), (1000, 1000)) is True, "la zona esclusa non contiene il riquadro"
    assert m.contiene((900, 900, 940, 940), (1000, 1000)) is False, "la zona esclusa contiene un riquadro esterno"


@prova("barra di stato: un motore bloccato non può mostrare NORMALE")
def _bloccato_non_e_normale():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import stato_operativo

    base = {"attivo": True, "intervallo_secondi": 60,
            "ultimo_evento": {"stato": "in_osservazione"}, "soglie": {}}

    assert stato_operativo({**base, "secondi_senza_ciclo": 5}).classe == "normale", (
        "un ciclo appena concluso deve restare NORMALE")
    assert stato_operativo({**base, "secondi_senza_ciclo": 120}).classe == "normale", (
        "due cicli di ritardo sono un ciclo lento, non un guasto")

    bloccato = stato_operativo({**base, "secondi_senza_ciclo": 3600})
    assert bloccato.classe == "guasto", (
        f"un'ora senza un fotogramma analizzato e la barra di stato mostra "
        f"{bloccato.titolo}")
    assert "60" in bloccato.descrizione, (
        "la descrizione deve dire da quanto tempo, non solo che c'è un problema")

    fra_un_ora = (datetime.now() + timedelta(hours=1)).isoformat()
    coperto = stato_operativo({**base, "secondi_senza_ciclo": 3600,
                               "pausa_allerte_fino": fra_un_ora,
                               "ultimo_evento": {"stato": "allerta"}})
    assert coperto.classe == "guasto", (
        f"la pausa dopo l'allerta di un motore bloccato non scade mai: la barra "
        f"di stato resta su {coperto.titolo} mentre nessuno sorveglia")


@prova("installazione: scarica.py non può chiedere un modulo che la diagnostica non restituisce")
def _scarica_e_diagnostica_coerenti():
    import re
    from vesta.config import diagnostica

    sorgente = (RADICE / "strumenti" / "scarica.py").read_text(encoding="utf-8")
    chiavi = set(re.findall(r"""d\["moduli"\]\["([^"]+)"\]""", sorgente))
    assert chiavi, "nessuna chiave letta da scarica.py: la regex non trova più niente"

    pubblicate = set(diagnostica()["moduli"])
    orfane = chiavi - pubblicate
    assert not orfane, (
        f"scarica.py chiede {sorted(orfane)} a diagnostica(), che restituisce "
        f"{sorted(pubblicate)}: verifica() muore con KeyError e l'installazione "
        f"si ferma prima di scaricare qualsiasi cosa")


@prova("ultimo errore: il motivo del guasto non porta fuori la password")
def _ultimo_errore_mascherato():
    import threading
    from datetime import datetime
    from vesta.config import Config
    from vesta.motore import MotoreTelecamera, Storico, Supervisore
    from vesta.notifiche import CodaInvio, NotificatoreTelegram
    from vesta.sorgenti import SorgenteTelecamera

    url = "rtsp://vigile:Segret0Vero@192.168.1.64:554/Streaming/Channels/101"

    m = MotoreTelecamera.__new__(MotoreTelecamera)
    m.ultimo_errore = f"cv2.error: OpenCV(4.9.0) non riesce ad aprire {url}"
    assert "Segret0Vero" not in (m.ultimo_errore or ""), (
        f"la password esce dal motore: {m.ultimo_errore}")
    assert "192.168.1.64" in m.ultimo_errore, (
        "mascherato troppo: senza l'indirizzo il messaggio non indica quale "
        "telecamera non è raggiungibile")

    s = SorgenteTelecamera.__new__(SorgenteTelecamera)
    s.nome = "telecamera"
    s.catture_fallite = 3
    s.ultimo_errore = f"OSError: timeout su {url}"
    assert "Segret0Vero" not in s.stato()["ultimo_errore"], s.stato()

    sup = Supervisore.__new__(Supervisore)
    sup._config = Config(rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
    sup.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-segreto.db")
    sup.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    sup.coda = CodaInvio(sup.notificatore)
    sup.motori = {"Telecamera 1": _motore_simulato(5, m.ultimo_errore)}
    sup.memoria_mb = 0.0
    sup._memoria_riferimento = 0.0
    partiti = []
    sup.coda.accoda = lambda ev, immagine=None: partiti.append(ev) or True
    sup._rapporto_giornaliero_se_dovuto(datetime(2026, 9, 1, 8), False)
    assert partiti, "il rapporto non è stato inviato: la prova non verifica niente"
    assert "Segret0Vero" not in partiti[-1]["rapporto_giornaliero"], partiti[-1]["rapporto_giornaliero"]


@prova("barra di stato: prima del primo fotogramma non può mostrare NORMALE")
def _stato_prima_del_primo_fotogramma():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import stato_operativo

    ora = datetime.now()
    base = {"attivo": True, "intervallo_secondi": 120, "soglie": {},
            "anteprima_ora": None, "secondi_senza_ciclo": None}

    appena = stato_operativo({**base, "avviato_il": (ora - timedelta(seconds=30)).isoformat()})
    assert appena.classe != "normale", (
        f"senza nessun fotogramma analizzato la barra mostra {appena.titolo}: "
        f"dice 'nessun fumo' su un settore che nessuno ha ancora guardato")

    # una lettura FireWeb dura fino a 210 s: tre letture fallite erano dieci
    # minuti di NORMALE, e un motore bloccato nel primo ciclo lo era per sempre
    fermo = stato_operativo({**base, "avviato_il": (ora - timedelta(minutes=10)).isoformat(),
                             "ultimo_errore": "il preset -109.6° non è tornato"})
    assert fermo.classe == "guasto", f"dieci minuti senza fotogrammi e la barra mostra {fermo.titolo}"
    assert "non è tornato" in fermo.descrizione, (
        f"il guasto non dice perché: {fermo.descrizione}")

    arrivato = stato_operativo({**base, "avviato_il": (ora - timedelta(minutes=10)).isoformat(),
                                "anteprima_ora": (ora - timedelta(seconds=20)).isoformat(),
                                "secondi_senza_ciclo": 20})
    assert arrivato.classe == "normale", (
        f"con un fotogramma analizzato la regola dell'avvio non deve più valere: {arrivato.titolo}")


@prova("barra di stato: un'anteprima non aggiornata non può sembrare attuale")
def _anteprima_ferma_e_un_guasto():
    from datetime import datetime, timedelta
    from vesta.nativa.stato import stato_operativo

    ora = datetime(2026, 9, 1, 8, 0, 0)
    base = {"attivo": True, "intervallo_secondi": 60, "adesso": ora.isoformat(),
            "secondi_senza_ciclo": 5, "ultimo_evento": {"stato": "in_osservazione"}, "soglie": {}}

    recente = stato_operativo({**base, "anteprima_ora": (ora - timedelta(seconds=30)).isoformat()})
    assert recente.classe == "normale", (
        f"un'anteprima di trenta secondi fa è normale, non {recente.titolo}")

    vecchia = stato_operativo({**base, "anteprima_ora": (ora - timedelta(minutes=30)).isoformat()})
    assert vecchia.classe == "guasto", (
        f"il ciclo prosegue ma l'immagine è di mezz'ora fa e la barra di stato mostra {vecchia.titolo}")
    assert "30" in vecchia.descrizione, (
        "la descrizione deve dire da quanto l'immagine non si aggiorna")

    assert stato_operativo(base).classe == "normale", (
        "prima della prima anteprima non si può segnalare un guasto")


@prova("anteprima: se la codifica fallisce l'ora non avanza")
def _anteprima_fallita_non_muove_l_ora():
    from datetime import datetime
    from vesta.motore import MotoreTelecamera

    m = MotoreTelecamera.__new__(MotoreTelecamera)
    m.ultimo_jpeg = b"vecchio"
    m.ultimo_jpeg_ora = datetime(2026, 9, 1, 8, 0, 0)
    m.anteprime_fallite = 0

    # frame senza .shape: imencode non ci arriva nemmeno
    m._aggiorna_anteprima(object(), None, datetime(2026, 9, 1, 9, 0, 0))

    assert m.ultimo_jpeg_ora == datetime(2026, 9, 1, 8, 0, 0), (
        "l'ora è avanzata su un'anteprima mai aggiornata: l'interfaccia mostrerebbe "
        "l'immagine come attuale")
    assert m.ultimo_jpeg == b"vecchio", "l'immagine precedente va conservata con la sua ora"
    assert m.anteprime_fallite == 1, "il fallimento deve restare contato"

    # l'ora si scrive in UN posto solo: un chiamante che la aggiorna per conto suo reintroduce il difetto
    righe = (RADICE / "vesta" / "motore.py").read_text(encoding="utf-8").splitlines()
    scritture = [i for i, r in enumerate(righe)
                 if r.strip().startswith("self.ultimo_jpeg_ora =")]
    assert len(scritture) == 1, (
        f"ultimo_jpeg_ora è assegnata in {len(scritture)} punti: deve restare uno solo, "
        f"dentro _aggiorna_anteprima (righe {[i + 1 for i in scritture]})")
    apre = max(i for i, r in enumerate(righe) if r.startswith("    def ") and i < scritture[0])
    assert "_aggiorna_anteprima" in righe[apre], (
        f"ultimo_jpeg_ora viene scritta dentro {righe[apre].strip()}: "
        f"così l'ora avanza anche quando l'anteprima non si aggiorna")


@prova("segnalazione manuale: il rettangolo si traccia anche da tastiera")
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
    from vesta.nativa.widget.vista_fotogramma import VistaFotogramma

    vista = VistaFotogramma(palette_preferita())
    vista.resize(640, 400)
    vista.show()
    app.processEvents()
    ok, buffer = cv2.imencode(".jpg", np.zeros((360, 640, 3), np.uint8))
    assert ok
    vista.imposta_jpeg(buffer.tobytes(), "")
    app.processEvents()

    def freccia(tasto, modificatori=Qt.NoModifier):
        vista.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, tasto, modificatori))

    vista.inizia_marcatura()
    assert vista.rettangolo_normalizzato() is None, (
        "il rettangolo compare da solo: Invia si abiliterebbe senza che nessuno lo abbia tracciato")

    freccia(Qt.Key_Right)
    primo = vista.rettangolo_normalizzato()
    assert primo is not None, "da tastiera il rettangolo non compare"

    for _ in range(200):
        freccia(Qt.Key_Right)
    x1, y1, x2, y2 = vista.rettangolo_normalizzato()
    assert x2 <= 1.0 and x1 >= 0.0, f"il rettangolo esce dall'immagine: {(x1, y1, x2, y2)}"
    assert round(x2 - x1, 4) == round(primo[2] - primo[0], 4), (
        "spostandolo contro il bordo il rettangolo si è deformato")

    largo_prima = vista.rettangolo_normalizzato()[2] - vista.rettangolo_normalizzato()[0]
    freccia(Qt.Key_Left)
    freccia(Qt.Key_Right, Qt.ShiftModifier)
    r = vista.rettangolo_normalizzato()
    assert r[2] - r[0] > largo_prima, "Maiusc+freccia non allarga il rettangolo"
    assert r[2] <= 1.0, f"allargandolo il rettangolo esce dall'immagine: {r}"

    vista.ferma_marcatura()
    assert vista.rettangolo_normalizzato() is None
    vista.close()


@prova("riavvio: CHIAVI_RIAVVIO contiene solo campi esistenti")
def _chiavi_pesanti_vive():
    from vesta.config import Config
    from vesta.motore import CHIAVI_RIAVVIO

    campi = set(Config.__dataclass_fields__)
    inesistenti = sorted(CHIAVI_RIAVVIO - campi)
    assert not inesistenti, (
        f"CHIAVI_RIAVVIO contiene campi che Config non ha più: {inesistenti}. "
        f"Sembrano imporre un riavvio del motore e non ne causano nessuno")


@prova("barra di stato: l'altezza non cambia con la lunghezza della descrizione")
def _barra_stato_altezza_costante():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.nativa.stato import StatoOperativo
    from vesta.nativa.stile import palette_preferita
    from vesta.nativa.widget.barra_stato import BarraStato

    barra = BarraStato(palette_preferita())
    barra.resize(900, 0)
    barra.show()
    app.processEvents()

    casi = [
        StatoOperativo("normale", "NORMALE", "nessun fumo persistente nel settore sorvegliato"),
        StatoOperativo("fermo", "FERMO", "sorveglianza non attiva: premere Avvia sorveglianza"),
        StatoOperativo("guasto", "GUASTO",
                       "sorveglianza bloccata: nessun fotogramma analizzato da 60 minuti. "
                       "L'immagine qui sotto risale ad allora."),
        StatoOperativo("guasto", "GUASTO", "la telecamera non risponde: " + "errore lunghissimo " * 40),
    ]
    altezze = []
    for op in casi:
        barra.aggiorna(op, "12:00")
        app.processEvents()
        altezze.append(barra.sizeHint().height())

    assert len(set(altezze)) == 1, (
        f"la barra di stato cambia altezza fra uno stato e l'altro ({altezze}): "
        f"l'immagine sotto si sposta mentre l'utente legge la descrizione")

    barra.aggiorna(casi[-1], "12:00")
    app.processEvents()
    assert barra._descrizione.text().endswith("…"), (
        "un errore molto lungo non viene troncato: supera lo spazio della barra")
    assert barra._descrizione.toolTip() == casi[-1].descrizione, (
        "il testo troncato deve restare leggibile per intero nel tooltip")
    barra.close()


@prova("comandi: il segnale dell'esecutore arriva anche senza riferimenti al runnable")
def _esecutore_mantenuto():
    import gc
    from PySide6.QtCore import QCoreApplication, QThreadPool, QTimer

    app = QCoreApplication.instance() or QCoreApplication([])
    from vesta.nativa.esecutore import EsecutoreComando

    arrivati = []
    esecutore = EsecutoreComando(lambda: "fatto")
    esecutore.segnali.finito.connect(arrivati.append)
    QThreadPool.globalInstance().start(esecutore)
    # QThreadPool distrugge il QRunnable a fine run(): se nessuno lo tiene, il
    # segnale in coda viene distrutto con lui e il pulsante resta disabilitato
    del esecutore
    gc.collect()

    QThreadPool.globalInstance().waitForDone(5000)
    QTimer.singleShot(300, app.quit)
    app.exec()

    assert arrivati == ["fatto"], (
        "il segnale finito non è arrivato: i pulsanti dell'interfaccia restano "
        "disabilitati fino al riavvio del programma")


@prova("segnalazione manuale: viene inviata anche con le notifiche sospese")
def _segnalazione_manuale():
    import cv2
    import numpy as np
    from vesta.config import Config
    from vesta.motore import MotoreTelecamera

    scena = np.full((360, 640, 3), 90, np.uint8)
    ok, buf = cv2.imencode(".jpg", scena)
    assert ok

    config = Config()
    config.notifiche_sospese = True
    config.telecamere[0].campo_visivo_gradi = 90.0
    config.telecamere[0].azimut_centro = 180.0
    motore = MotoreTelecamera(config)

    accodati = []
    motore.coda.accoda = lambda evento, immagine=None: accodati.append((evento, immagine))
    registrati = []
    motore._registra = lambda evento, da_consegnare=False: registrati.append(evento)
    motore._salva_immagine = lambda frame, esito, adesso: None

    esito = motore.segnalazione_manuale((0.25, 0.30, 0.45, 0.70), buf.tobytes())

    assert accodati, ("le notifiche sospese hanno bloccato una segnalazione manuale: "
                      "la sospensione vale solo per i rilevamenti automatici")
    evento = accodati[0][0]
    assert evento["manuale"] is True and evento["allerta"] is True
    assert evento["stato"] == "allerta_manuale", evento["stato"]
    assert evento["bbox"] == (160, 108, 288, 252), evento["bbox"]
    # centro in x a 224/640 = 0.35, cioè 0.15 a sinistra del centro: 180 - 13.5
    assert abs(evento["azimut"] - 166.5) < 0.1, evento["azimut"]
    assert registrati, "una segnalazione manuale deve restare nello storico"
    assert motore.pausa_allerte_fino is not None, (
        "dopo un'allerta manuale deve iniziare la pausa, o il rilevatore la ripete subito")

    for storto in ((0.5, 0.5, 0.5, 0.5), (0.2, 0.2, 0.2001, 0.9)):
        try:
            motore.segnalazione_manuale(storto, buf.tobytes())
        except RuntimeError:
            pass
        else:
            raise AssertionError(f"rettangolo {storto} accettato: è troppo piccolo")


@prova("segnalazione manuale: non si confonde con un rilevamento automatico")
def _segnalazione_manuale_si_dichiara():
    import cv2
    import numpy as np
    from datetime import datetime
    from vesta.motore import _disegna_riquadro
    from vesta.notifiche import NotificatoreTelegram

    testo = NotificatoreTelegram(postazione="VAB sez. C.M.").componi_messaggio({
        "istante": datetime(2026, 9, 4, 14, 0), "manuale": True, "azimut": 212.4,
        "confidenza_rilevatore": 0.0, "punteggio_verifica": 0.0, "conteggio": 0})
    assert "MANUALE" in testo.upper(), testo
    assert "operatore" in testo, testo
    assert "Confidenza" not in testo, (
        "una segnalazione manuale non ha punteggi del rilevatore: mostrarli la "
        "farebbe sembrare un rilevamento automatico")

    scena = np.full((200, 400, 3), 0, np.uint8)
    manuale = _disegna_riquadro(scena, {"bbox": (50, 50, 150, 150), "manuale": True})
    automatico = _disegna_riquadro(scena, {"bbox": (50, 50, 150, 150)})
    assert tuple(int(v) for v in manuale[50, 100]) == (40, 210, 250), (
        f"il riquadro tracciato dall'operatore deve essere giallo, non {manuale[50, 100]}")
    assert not np.array_equal(manuale[50, 100], automatico[50, 100]), (
        "riquadro manuale e automatico hanno lo stesso colore: nell'immagine non "
        "si distingue chi ha segnalato la zona")


@prova("eseguibile: percorsi, revisione scritta dalla build e pesi inclusi")
def _percorsi_compilato():
    import sys
    from pathlib import Path
    from vesta import percorsi

    assert not percorsi.compilato(), "da sorgente VESTA risulta compilata"
    assert percorsi.risorsa("vesta/nativa/risorse").is_dir(), (
        "risorsa() non trova le risorse dell'interfaccia da sorgente: "
        "compilata, l'interfaccia partirebbe senza icona né frecce")
    assert percorsi.pesi_inclusi() is None, "da sorgente non ci sono pesi nel pacchetto"

    # _MEIPASS è l'unica cosa che PyInstaller garantisce: se risorsa() non lo
    # legge, nel pacchetto ogni percorso punta all'albero di sviluppo che non c'è
    meipass = Path(os.environ["VESTA_DATI"]) / "meipass-di-prova"
    (meipass / percorsi.CARTELLA_PESI_INCLUSI).mkdir(parents=True, exist_ok=True)
    (meipass / percorsi.CARTELLA_PESI_INCLUSI / "best.onnx").write_bytes(b"x")
    sys._MEIPASS = str(meipass)
    sys.frozen = True
    try:
        assert percorsi.compilato()
        assert percorsi.risorsa("qualunque") == meipass / "qualunque", percorsi.risorsa("qualunque")
        trovati = percorsi.pesi_inclusi()
        assert trovati == meipass / percorsi.CARTELLA_PESI_INCLUSI / "best.onnx", trovati
    finally:
        del sys._MEIPASS
        del sys.frozen

    # la revisione dice quale VESTA ha prodotto un evento: nel pacchetto non c'è
    # la .git, e la revisione la scrive la build
    import vesta.config as cfgmod
    modulo = type(sys)("vesta._revisione_build")
    modulo.REVISIONE = "abc1234"
    sys.modules["vesta._revisione_build"] = modulo
    try:
        assert cfgmod.revisione() == "abc1234", (
            f"revisione() ignora il file scritto dalla build e risponde "
            f"{cfgmod.revisione()!r}: nel pacchetto sarebbe None")
    finally:
        del sys.modules["vesta._revisione_build"]


@prova("eseguibile: da sorgente la revisione è quella della .git, non di una build precedente")
def _revisione_non_stantia():
    import subprocess
    import vesta.config as cfgmod

    radice = Path(cfgmod.__file__).resolve().parent.parent
    # il confronto coi valori non basta: un file scritto da una build pulita
    # all'HEAD di oggi direbbe la cosa giusta, e comincerebbe a mentire al
    # commit dopo. Da sorgente quel file non deve proprio esserci
    file_revisione = radice / "vesta" / "_revisione_build.py"
    assert not file_revisione.exists(), (
        f"{file_revisione} è rimasto da una compilazione, e revisione() lo preferisce "
        "alla .git: da adesso ogni evento di questo albero viene attribuito alla "
        "revisione di quella build. Siccome il file è in .gitignore non lo vede "
        "nemmeno git status. Cancellalo.")

    # .exists() e non .is_dir(): dentro un git worktree .git è un file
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


@prova("eseguibile: in un git worktree la revisione segue gitdir e commondir")
def _revisione_worktree():
    from vesta.config import revisione_da_git

    base = Path(tempfile.mkdtemp(prefix="worktree-", dir=os.environ["VESTA_DATI"]))
    comune = base / "repository" / ".git"
    privata = comune / "worktrees" / "ramo"
    privata.mkdir(parents=True)
    (privata / "HEAD").write_text("ref: refs/heads/claude/ramo\n", encoding="utf-8")
    (privata / "commondir").write_text("../..\n", encoding="utf-8")
    (comune / "HEAD").write_text("ref: refs/heads/master\n", encoding="utf-8")
    (comune / "packed-refs").write_text(
        "# pack-refs with: peeled fully-peeled sorted\n"
        "1111111aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa refs/heads/master\n"
        "2222222bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb refs/heads/claude/ramo\n",
        encoding="utf-8")
    albero = base / "albero"
    albero.mkdir()

    # git scrive il percorso assoluto, ma un worktree spostato o creato a mano
    # può averlo relativo alla radice
    for gitdir in (str(privata).replace("\\", "/"), "../repository/.git/worktrees/ramo"):
        (albero / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        detto = revisione_da_git(albero)
        assert detto == "2222222", (
            f"con gitdir {gitdir!r} revisione_da_git() dice {detto!r}: "
            "deve leggere HEAD nel worktree e il ramo nella cartella comune")

    # un ramo sciolto nella cartella comune vale più di packed-refs
    sciolto = comune / "refs" / "heads" / "claude" / "ramo"
    sciolto.parent.mkdir(parents=True)
    sciolto.write_text("3333333ccccccccccccccccccccccccccccccccc\n", encoding="utf-8")
    assert revisione_da_git(albero) == "3333333", revisione_da_git(albero)
    assert revisione_da_git(base / "repository") == "1111111", revisione_da_git(base / "repository")


@prova("eseguibile: il controllo del pacchetto rileva i problemi")
def _controllo_pacchetto():
    from strumenti.compila import _ultime_righe, problemi_del_pacchetto

    # quando il pacchetto termina con un errore, la causa è nell'ULTIMA riga stampata
    assert _ultime_righe("prima\nin mezzo\nultima", righe=2) == "in mezzo / ultima", \
        _ultime_righe("prima\nin mezzo\nultima", righe=2)
    assert "nessun output" in _ultime_righe(""), _ultime_righe("")
    con_password = _ultime_righe("rtsp://tizio:parolasegreta@10.0.0.5/s non raggiungibile")
    assert "parolasegreta" not in con_password, (
        f"le ultime righe dell'errore non vengono mascherate: {con_password}")

    uscita = Path(os.environ["VESTA_DATI"]) / "dist-di-prova"
    dentro = uscita / "_internal" / "pesi" / "best.onnx"
    dentro.parent.mkdir(parents=True, exist_ok=True)
    dentro.write_bytes(b"x")
    corretto = {"vesta": "9.9.9-alpha", "revisione": "abc1234", "pesi": str(dentro),
                "moduli": {"opencv": "5.0.0", "requests": "2.34.2"}}

    def _problemi(**cambia):
        return problemi_del_pacchetto({**corretto, **cambia}, "abc1234", "9.9.9-alpha", uscita)

    assert _problemi() == [], f"un pacchetto corretto viene rifiutato: {_problemi()}"
    assert _problemi(revisione="ffffff0"), (
        "una revisione diversa da quella scritta dalla build passa il controllo: il "
        "pacchetto distribuito dichiarerebbe un commit che non è il suo")
    assert _problemi(vesta="1.0.0"), "una versione sbagliata passa il controllo"
    assert _problemi(pesi=""), (
        "un pacchetto senza pesi passa il controllo: il rilevatore sarebbe simulato "
        "e l'interfaccia sembrerebbe sorvegliare")
    assert _problemi(pesi=str(uscita.parent / "altrove" / "best.onnx")), (
        "pesi fuori dal pacchetto passano il controllo: sul computer di chi lo "
        "riceve quel percorso non esiste")
    assert _problemi(moduli={"opencv": "5.0.0", "requests": None}), (
        "un modulo mancante passa il controllo")


@prova("eseguibile: i pesi inclusi nel pacchetto si usano solo in mancanza di altri")
def _pesi_pacchetto_per_ultimi():
    from pathlib import Path
    import vesta.config as cfgmod
    from vesta import percorsi
    from vesta.config import Config
    from vesta.config import percorso_pesi_configurati

    base = Path(os.environ["VESTA_DATI"]) / "ordine-pesi"
    inclusi = base / "pacchetto" / "best.onnx"
    scaricati = base / "scaricati" / "rapid-raccoon" / "onnx_cpu.tar.gz"
    personalizzati = base / "personalizzati" / "riaddestrato.onnx"
    for f in (inclusi, scaricati, personalizzati):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")

    vera_cartella, vera_funzione = cfgmod.CARTELLA_PESI, percorsi.pesi_inclusi
    cfgmod.CARTELLA_PESI = base / "vuota"
    percorsi.pesi_inclusi = lambda: inclusi
    try:
        config = Config(pesi="rapid-raccoon", pesi_personalizzati="")
        assert percorso_pesi_configurati(config) == inclusi, (
            "senza altri pesi l'eseguibile non usa quelli del pacchetto: il "
            "rilevatore diventa simulato e l'interfaccia sembra sorvegliare")

        # chi riaddestra il modello non deve ricompilare: i pesi del pacchetto
        # sono l'ultima alternativa, non la prima
        cfgmod.CARTELLA_PESI = scaricati.parent.parent
        assert percorso_pesi_configurati(config) == scaricati, (
            "i pesi del pacchetto scavalcano quelli scaricati in VESTA-dati: "
            "aggiornare il modello non avrebbe effetto fino alla ricompilazione")

        config.pesi_personalizzati = str(personalizzati)
        assert percorso_pesi_configurati(config) == personalizzati, (
            "i pesi personalizzati non hanno più la precedenza")
    finally:
        cfgmod.CARTELLA_PESI = vera_cartella
        percorsi.pesi_inclusi = vera_funzione


@prova("eseguibile: senza i pesi la barra di stato non può mostrare NORMALE")
def _simulato_non_e_normale():
    from vesta.nativa.stato import stato_operativo

    base = {"attivo": True, "intervallo_secondi": 60, "ultimo_evento": {},
            "adesso": "2026-09-12T12:00:00"}
    regolare = stato_operativo(dict(base))
    assert regolare.titolo == "NORMALE", f"la prova parte da uno stato sbagliato: {regolare.titolo}"

    simulato = stato_operativo(dict(base, simulato=True))
    assert simulato.titolo != "NORMALE", (
        "con il rilevatore simulato la barra di stato mostra ancora NORMALE: "
        "nell'eseguibile nessuna console mostra l'avviso, e l'operatore crede "
        "che VESTA stia sorvegliando")
    assert simulato.classe == "guasto", simulato.classe
    assert "non sta sorvegliando" in simulato.descrizione.lower(), simulato.descrizione


@prova("benchmark: registra cosa ha fermato l'allerta e scrive il CSV riga per riga")
def _benchmark_incrementale():
    import csv, os
    from pathlib import Path
    from strumenti.benchmark import COLONNE, ScrittoreCsvIncrementale, percorso_parametri
    from strumenti.collauda import misura

    esiti = [
        {"minuto": 0, "allerta": False, "stato": "in_osservazione", "conteggio": 0},
        {"minuto": 1, "allerta": False, "stato": "oggetto_fermo", "conteggio": 6},
        {"minuto": 2, "allerta": False, "stato": "scartato_verifica", "conteggio": 6},
        {"minuto": 3, "allerta": False, "stato": "oggetto_fermo", "conteggio": 6},
        {"minuto": 4, "allerta": True, "stato": "allerta", "conteggio": 6},
    ]
    m = misura(esiti, ignizione=2)
    assert (m["scartati_fermo"], m["scartati_verifica"]) == (2, 1), (
        f"gli scarti non sono contati: {m['scartati_fermo']}, {m['scartati_verifica']}; "
        f"senza questi, un peggioramento si vede ma non se ne conosce la causa")
    assert m["ritardo_minuti"] == 2 and m["rilevato"]

    # un'esecuzione dura ore: se il CSV si scrive solo alla fine, un crash le fa perdere
    percorso = Path(os.environ["VESTA_DATI"]) / "benchmark-incrementale.csv"
    scrittore = ScrittoreCsvIncrementale(percorso, {"persistenza_k": 6})
    try:
        scrittore({"sequenza": "prima", "ritardo_minuti": 3, "scartati_fermo": 2})
        righe = list(csv.DictReader(open(percorso, newline="", encoding="utf-8")))
        assert [r["sequenza"] for r in righe] == ["prima"], (
            "la riga non è ancora su disco durante l'esecuzione: il CSV si scrive "
            "solo alla fine e un crash fa perdere tutto il calcolo")
        assert righe[0]["scartati_fermo"] == "2"
    finally:
        scrittore.chiudi()
    assert percorso_parametri(percorso).exists(), "i parametri non sono stati salvati"
    for colonna in ("scartati_fermo", "scartati_verifica", "confermati"):
        assert colonna in COLONNE, f"{colonna} non è fra le colonne del benchmark"


@prova("benchmark: un parametro nato dopo la baseline non la fa risultare diversa")
def _parametri_aggiunti():
    import contextlib
    import io
    import json
    from strumenti.benchmark import (PARAMETRI_AGGIUNTI, avvisa_parametri_diversi,
                                     costruisci_config, parametri, percorso_parametri)

    attuali = parametri(costruisci_config(True, ()))
    for chiave, valore in PARAMETRI_AGGIUNTI.items():
        assert attuali.get(chiave) == valore, (
            f"{chiave}: il valore predefinito {attuali.get(chiave)!r} non è il "
            f"comportamento di prima {valore!r}, quindi le misure vecchie non sono "
            f"confrontabili e l'avviso è vero")
    csv_ = Path(os.environ["VESTA_DATI"]) / "baseline-vecchia.csv"
    percorso_parametri(csv_).write_text(json.dumps(
        {k: v for k, v in attuali.items() if k not in PARAMETRI_AGGIUNTI}), encoding="utf-8")
    uscita = io.StringIO()
    with contextlib.redirect_stdout(uscita):
        avvisa_parametri_diversi(csv_, attuali)
    assert "ATTENZIONE" not in uscita.getvalue(), uscita.getvalue()


@prova("impostazioni: i valori predefiniti si ripristinano con un pulsante")
def _ripristino_valori_predefiniti():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.nativa.finestra import FinestraPrincipale
    from vesta.nativa.pagine.impostazioni import VALORI_PREDEFINITI
    from vesta.nativa.stile import carica_tipografia

    # una config.json già scritta non riceve mai un valore predefinito nuovo
    predefinita = Config()
    modificata = Config(telecamere=[Telecamera(nome="Nord", sorgente="sintetica")],
                      soglia_rilevamento=0.05, persistenza_k=3)
    finestra = FinestraPrincipale(Supervisore(modificata), carica_tipografia())
    app.processEvents()
    imp = finestra._pagina_impostazioni
    assert imp._campi["soglia_rilevamento"].value() == 0.05, "la pagina non mostra il valore configurato"

    imp._ripristina_valori_predefiniti()
    for nome in VALORI_PREDEFINITI:
        assert imp._valore_campo(nome) == getattr(predefinita, nome), (
            f"{nome} è rimasto a {imp._valore_campo(nome)} invece di "
            f"{getattr(predefinita, nome)}: il pulsante non ha effetto")
    assert "0.05" in imp._esito.text() or "0,05" in imp._esito.text(), (
        f"il pulsante non indica cosa ha cambiato: {imp._esito.text()!r}")

    finestra.close()


@prova("guida: la numerazione dei capitoli è continua")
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
        f"salto e pensa che manchi una sezione")


@prova("licenza: la Guida mostra licenza, termini aggiuntivi e attribuzione")
def _guida_avvisi_legali():
    from vesta.nativa.guida_contenuto import sezioni_html
    from vesta.nativa.stile import palette_preferita

    # sono gli Appropriate Legal Notices della AGPL: il termine 7(b) obbliga chi
    # distribuisce una versione modificata a conservarli, e vale solo se ci sono
    html = {a: h for a, _e, h in sezioni_html(palette_preferita())}["g12"]
    for testo in ("Tommaso Pieri", "AGPL-3.0-only", "senza alcuna garanzia",
                  "ECCEZIONE_AGPL.md", "Basato su VESTA di Tommaso Pieri",
                  "https://github.com/Eyx077/VESTA", "TRADEMARKS.md"):
        assert testo in html, f"la Guida non mostra più {testo!r} in Fonti e licenze"


@prova("licenza: il programma compilato porta licenza, termini, avvisi e marchio")
def _pacchetto_file_licenza():
    from pathlib import Path
    from strumenti.compila import FILE_LICENZA

    radice = Path(__file__).resolve().parent.parent
    attesi = ("LICENSE", "ECCEZIONE_AGPL.md", "THIRD_PARTY_NOTICES.md", "TRADEMARKS.md")
    for nome in attesi:
        assert (radice / nome).is_file(), f"manca {nome} nel repository"
        assert nome in FILE_LICENZA, f"compila non verifica che {nome} sia nel pacchetto"
        for spec in ("VESTA.spec", "Installatore.spec"):
            assert f'"{nome}"' in (radice / spec).read_text(encoding="utf-8"), (
                f"{spec} non include {nome}: chi riceve il programma non lo riceve")


@prova("licenza: ogni sorgente rimanda ai termini aggiuntivi")
def _intestazioni_termini_aggiuntivi():
    from pathlib import Path

    # la sezione 7 della AGPL chiede di indicare nei file sorgente dove sono i
    # termini aggiuntivi: un file senza il rimando ne indebolisce l'efficacia
    radice = Path(__file__).resolve().parent.parent
    file = [*radice.glob("*.py"), *radice.glob("*.spec")]
    for cartella in ("vesta", "strumenti", "prove", ".claude/hooks", ".claude/skills"):
        file += (radice / cartella).rglob("*.py")
    righe = ("SPDX-License-Identifier: AGPL-3.0-only",
             "Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md")
    senza = []
    for f in file:
        if f.name == "_revisione_build.py":
            continue
        intestazione = "\n".join(f.read_text(encoding="utf-8").splitlines()[:5])
        if not all(r in intestazione for r in righe):
            senza.append(str(f.relative_to(radice)))
    assert not senza, f"intestazione senza licenza o rimando ai termini: {senza}"


@prova("licenza: CITATION.cff riporta autore, licenza e versione attuale")
def _citazione():
    from pathlib import Path
    import vesta

    testo = (Path(__file__).resolve().parent.parent / "CITATION.cff").read_text(encoding="utf-8")
    assert f"version: {vesta.__version__}\n" in testo, (
        f"CITATION.cff non riporta la versione {vesta.__version__}: va aggiornato al rilascio")
    for riga in ("cff-version: 1.2.0", "license: AGPL-3.0-only", "family-names: Pieri",
                 "given-names: Tommaso", 'repository-code: "https://github.com/Eyx077/VESTA"'):
        assert riga in testo, f"CITATION.cff non contiene {riga!r}"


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

    # "fermo" non finisce nello storico: è lo stato del motore in istantanea(),
    # e lo rende stato_operativo() dal campo attivo, non etichetta_evento()
    senza = sorted(stati - set(ETICHETTE_EVENTO) - {"fermo"})
    assert not senza, (
        f"questi stati compaiono nella tabella dello storico senza etichetta, "
        f"come identificatori interni: {senza}")

    testo, classe = etichetta_evento({"stato": "allerta_manuale"})
    assert classe == "allerta", (
        f"una segnalazione manuale ha la classe '{classe}': nello storico la "
        f"segnalazione di un volontario non può sembrare una semplice osservazione")
    assert "MANUALE" in testo.upper(), testo


def _pipeline_con_verifica_negativa(scadenza, n=10, fermo=False, statico=False,
                                    modo="richiesta", k=2):
    import numpy as np
    from vesta.temporale import PipelineTemporale, EsitoVerifica
    pipe = PipelineTemporale(larghezza_analisi=480, soglia_rilevamento=0.3,
                             k=k, n=n, scadenza_verifica=scadenza,
                             modo_verifica=modo)
    pipe.verificatore.verifica = lambda *a, **k: EsitoVerifica(
        0.0, {}, "esito negativo di prova", statico=statico)
    frame = np.zeros((480, 854, 3), np.uint8)

    class _R:
        # il pennacchio CRESCE, come il fumo reale: un riquadro sempre identico
        # è un oggetto fermo, e la pipeline lo scarta prima della verifica temporale
        indice = 0

        def __init__(self, visto):
            su = 0 if fermo else _R.indice * 8
            _R.indice += 1
            self.confidenza = 0.9 if visto else 0.0
            bbox = (300 - su // 4, 150 - su, 420 + su // 4, 260)
            self.rilevamenti = ([type("D", (), {"confidenza": 0.9, "bbox": bbox,
                                                "classe": "smoke"})()] if visto else [])
    return pipe, frame, _R


@prova("verifica temporale: alla scadenza il fumo persistente genera l'allerta")
def _veto_scade():
    from datetime import datetime, timedelta
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=3)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(6)]
    assert "allerta_per_scadenza" in stati, (
        f"la verifica temporale blocca l'allerta nonostante la persistenza: {stati}")
    primo = stati.index("allerta_per_scadenza")
    assert stati[:primo].count("scartato_verifica") == 2, (
        f"la scadenza non ha atteso 3 cicli confermati: {stati}")


@prova("verifica temporale: con scadenza zero il veto non scade mai")
def _veto_assoluto():
    from datetime import datetime, timedelta
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=0)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(8)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"con scadenza_verifica=0 il veto non doveva scadere: {set(stati)}")


@prova("verifica temporale: il contatore si azzera se la persistenza viene meno")
def _contatore_riparte():
    from datetime import datetime, timedelta
    # finestra corta: due minuti senza rilevamenti e la persistenza viene meno
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=3, n=2)
    t0 = datetime(2026, 1, 1, 12, 0)
    sequenza = [True, True, False, False, True, True]
    esiti = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(v))
             for i, v in enumerate(sequenza)]
    stati = [e["stato"] for e in esiti]
    assert stati[3] == "in_osservazione", (
        f"con la finestra corta la persistenza non è venuta meno: {stati}")
    assert esiti[3]["conferme_consecutive"] == 0, "il contatore non si è azzerato"
    assert not any(s.startswith("allerta") for s in stati), (
        f"il contatore ha continuato a contare durante l'interruzione: {stati}")


@prova("verifica temporale: un'allerta non confermata lo dichiara nel messaggio")
def _allerta_dichiarata():
    from datetime import datetime, timedelta
    from vesta.notifiche import NotificatoreTelegram
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=2)
    t0 = datetime(2026, 1, 1, 12, 0)
    esito = None
    for i in range(5):
        e = pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))
        if e["stato"] == "allerta_per_scadenza":
            esito = e
            break
    assert esito is not None, "nessuna allerta per scadenza da esaminare"
    assert esito["verifica_concorde"] is False, "l'allerta risulta confermata dalla verifica temporale"

    testo = NotificatoreTelegram(postazione="prova").componi_messaggio(esito)
    assert "verifica temporale non ha confermato" in testo, (
        f"il messaggio non distingue i due tipi di allerta: {testo}")


@prova("più telecamere: un config.json di prima non perde la telecamera")
def _migrazione_telecamera_unica():
    import json
    from vesta.config import Config

    f = Path(os.environ["VESTA_DATI"]) / "prova-migrazione.json"
    f.write_text(json.dumps({
        "postazione": "sez. C.M. - sede",
        "sorgente": "rtsp://vigile:Segret0@10.0.0.7:554/s1",
        "campo_visivo_gradi": 90.0, "azimut_centro": 212.0,
        "zone_escluse": [[[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]],
    }), encoding="utf-8")

    c = Config.carica(f)
    assert len(c.telecamere) == 1, f"telecamere dopo la migrazione: {c.telecamere}"
    t = c.telecamere[0]
    assert t.sorgente == "rtsp://vigile:Segret0@10.0.0.7:554/s1", "sorgente persa"
    assert (t.campo_visivo_gradi, t.azimut_centro) == (90.0, 212.0), "calibrazione persa"
    assert len(t.zone_escluse) == 1, "zone escluse perse"
    assert "Segret0" not in json.dumps(c.dati_mascherati()), (
        f"la password RTSP esce dalla configurazione pubblica: {c.dati_mascherati()}")


@prova("più telecamere: due nomi uguali, o nessuna accesa, non passano")
def _telecamere_sbagliate():
    from vesta.config import MAX_TELECAMERE, Config, Telecamera

    doppie = Config(telecamere=[Telecamera(nome="Nord", sorgente="0"),
                                Telecamera(nome="Nord", sorgente="1")])
    assert doppie.errori(), (
        "due telecamere con lo stesso nome: lo storico e le notifiche non "
        "saprebbero più di chi parlano")

    spente = Config(telecamere=[Telecamera(nome="Nord", attiva=False)])
    assert spente.errori(), "nessuna telecamera accesa e VESTA parte lo stesso"

    troppe = Config(telecamere=[Telecamera(nome=f"T{i}") for i in range(MAX_TELECAMERE + 1)])
    assert troppe.errori(), f"accettate più di {MAX_TELECAMERE} telecamere"

    assert not Config(telecamere=[Telecamera(nome="Nord", sorgente="0"),
                                  Telecamera(nome="Sud", sorgente="1")]).errori(), \
        "due telecamere buone rifiutate"


@prova("più telecamere: un solo rilevatore, usato da una telecamera alla volta")
def _rilevatore_condiviso():
    import threading
    from vesta.config import Config, Telecamera
    from vesta.motore import MotoreTelecamera

    c = Config(telecamere=[Telecamera(nome="Nord", sorgente="sintetica"),
                           Telecamera(nome="Sud", sorgente="sintetica")])
    modello = object()
    lock = threading.Lock()
    motori = [MotoreTelecamera(c, t, rilevatore=modello, lock_rilevatore=lock)
              for t in c.telecamere]
    assert motori[0].rilevatore is motori[1].rilevatore is modello, (
        "ogni telecamera ha caricato il proprio modello: la RAM cresce con il "
        "numero di telecamere e su un computer da 8 GB non basta")
    assert motori[0]._lock_rilevatore is lock is motori[1]._lock_rilevatore

    # la sessione ONNX non è rientrante: analizza() va chiamata sotto il lock
    righe = (RADICE / "vesta" / "motore.py").read_text(encoding="utf-8").splitlines()
    chiamate = [i for i, r in enumerate(righe) if "self.rilevatore.analizza(" in r]
    assert chiamate, "nessuna chiamata al rilevatore: la prova non verifica niente"
    for i in chiamate:
        prima = [r.strip() for r in righe[max(0, i - 4):i]]
        assert any(r.startswith("with self._lock_rilevatore") for r in prima), (
            f"riga {i + 1}: analizza() chiamata fuori dal lock, due "
            f"telecamere possono entrare insieme nella stessa sessione ONNX")


@prova("più telecamere: una sorgente non valida non blocca le altre")
def _sorgente_rotta_non_ferma_le_altre():
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.sorgenti import SorgenteSconosciuta, costruisci_sorgente

    # SystemExit è una BaseException: sfuggiva all'except Exception del
    # supervisore, e una cartella rinominata fermava tutta la postazione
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
        raise AssertionError("una sorgente inesistente non ha sollevato eccezioni")

    config = Config(telecamere=[Telecamera(nome="Rotta", sorgente="Z:/non/esiste"),
                                Telecamera(nome="Buona", sorgente="sintetica")])
    supervisore = Supervisore(config)
    try:
        supervisore.avvia()
        assert supervisore.motori["Buona"].istantanea().get("attivo"), (
            "la telecamera valida non è partita: quella non valida ha bloccato "
            "tutta la postazione")
        assert not supervisore.motori["Rotta"].istantanea().get("attivo")
        assert supervisore._thread_manutenzione is not None and supervisore._thread_manutenzione.is_alive(), (
            "il thread di manutenzione non è partito: niente rapporto giornaliero, "
            "pulizia e controllo della memoria")
    finally:
        # attesa lunga: la telecamera buona usa i pesi veri, e su un computer
        # carico un'inferenza ancora in corso all'uscita dell'interprete fa
        # terminare onnxruntime con un abort (codice 134) dopo prove tutte superate
        supervisore.ferma(attesa=60.0)


@prova("più telecamere: la barra di stato mostra la telecamera peggiore, non la selezionata")
def _barra_stato_peggiore():
    from datetime import datetime
    from vesta.nativa.stato import stato_postazione

    ora = datetime(2026, 9, 1, 8, 0, 0)
    def voce(nome, **extra):
        base = {"nome": nome, "attivo": True, "intervallo_secondi": 60,
                "adesso": ora.isoformat(), "secondi_senza_ciclo": 5,
                "anteprima_ora": ora.isoformat(),
                "ultimo_evento": {"stato": "in_osservazione"}, "soglie": {}}
        base.update(extra)
        return base

    regolare = voce("Nord")
    bloccata = voce("Sud", secondi_senza_ciclo=3600)
    s = {**regolare, "telecamera_selezionata": "Nord", "telecamere": [regolare, bloccata]}
    op = stato_postazione(s)
    assert op.classe != "normale", (
        "una telecamera bloccata e la barra di stato mostra ancora NORMALE perché "
        "quella selezionata funziona")
    assert "Sud" in op.descrizione, f"la barra di stato non indica la telecamera: {op.descrizione}"

    tutte_regolari = {**regolare, "telecamera_selezionata": "Nord",
                      "telecamere": [regolare, voce("Sud")]}
    assert stato_postazione(tutte_regolari).classe == "normale", (
        f"due telecamere regolari e la barra di stato segnala un problema: "
        f"{stato_postazione(tutte_regolari).descrizione}")


@prova("più telecamere: la colonna nuova si aggiunge, lo storico non si butta")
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
        c.execute("INSERT INTO eventi (istante, stato, allerta, confidenza_a, evidenza) "
                  "VALUES ('2026-01-01T10:00:00', 'in_cooldown', 1, 0.7, 'vecchia.jpg')")

    storico = Storico(f)
    eventi = storico.ultimi(10)
    assert len(eventi) == 1, (
        f"lo storico precedente al supporto di più telecamere è andato perso: {eventi}")
    assert eventi[0]["telecamera"] is None, (
        "una riga precedente non può indicare una telecamera che non conosceva")
    assert storico.telecamere_registrate() == [], "una riga senza telecamera conta come telecamera"
    assert eventi[0]["immagine"] == "vecchia.jpg" and eventi[0]["confidenza_rilevatore"] == 0.7, (
        f"le colonne rinominate hanno perso i valori: {eventi[0]}")
    assert eventi[0]["stato"] == "in_pausa", (
        f"lo stato con il nome precedente non è stato convertito: {eventi[0]['stato']}")


@prova("più telecamere: il nome inserito dall'utente non impedisce il salvataggio")
def _nome_file_valido():
    from vesta.motore import _nome_file_sicuro

    assert _nome_file_sicuro("Nord/Est: crinale") == "Nord-Est-crinale", (
        f"due punti e barre nel nome del file: su Windows il salvataggio "
        f"dell'immagine fallisce ({_nome_file_sicuro('Nord/Est: crinale')})")
    assert _nome_file_sicuro("   ") == "telecamera", "un nome di soli spazi lascia il file senza nome"
    assert len(_nome_file_sicuro("x" * 200)) <= 40, "nome di file senza limite di lunghezza: MAX_PATH"


@prova("posizione: l'allerta indica una direzione, mai una distanza stimata")
def _messaggio_con_posizione():
    from datetime import datetime
    from vesta.notifiche import NotificatoreTelegram

    n = NotificatoreTelegram(postazione="sez. C.M.")
    evento = {"istante": datetime(2026, 9, 5, 14, 30), "allerta": True,
              "telecamera": "Nord", "azimut": 212.4,
              "azimut_min": 208.1, "azimut_max": 216.9,
              "posizione": (43.812345, 11.012345),
              "conteggio": 6, "minuti_persistenza": 7.0}
    testo = n.componi_messaggio(evento)
    assert "settore 208°-217°" in testo, f"il settore non compare: {testo}"
    assert "maps?q=43.812345,11.012345" in testo, f"manca il punto di vista: {testo}"
    # la mappa indica la posizione della telecamera: un punto lungo la direzione
    # implicherebbe una distanza stimata, e chi lo apre lo scambierebbe per l'incendio
    assert " km]" not in testo and " km)" not in testo, (
        f"il messaggio riporta distanze che VESTA non conosce: {testo}")

    senza = n.componi_messaggio({k: v for k, v in evento.items() if k != "posizione"})
    assert "maps?q=" not in senza, (
        f"telecamera senza coordinate e il messaggio contiene comunque una mappa: {senza}")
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


@prova("posizione: coordinate incomplete o non valide vengono rifiutate")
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
        "una telecamera senza coordinate risulta a (0, 0), nell'oceano")

    assert _leggi_coordinate("43.812345, 11.012345")[:2] == (43.812345, 11.012345)
    assert _leggi_coordinate("43,812345 11,012345")[:2] == (43.812345, 11.012345), \
        "la virgola decimale italiana non viene letta"
    assert _leggi_coordinate("")[:2] == (None, None), "vuoto deve voler dire 'nessuna'"
    assert _leggi_coordinate("da qualche parte")[2], "un testo qualsiasi viene accettato come coordinate"


@prova("impostazioni: il riavvio viene richiesto solo quando necessario")
def _riavvio_solo_se_serve():
    from dataclasses import replace
    from vesta.config import Config, Telecamera
    from vesta.motore import Supervisore

    def supervisore(config):
        s = Supervisore.__new__(Supervisore)
        s._config = config
        s.motori = {}
        s.notificatore = type("N", (), {"token": "", "chat_id": "",
                                        "invio_attivo": False, "postazione": ""})()
        return s

    base = Config(telecamere=[Telecamera(nome="Nord", sorgente="rtsp://a/1"),
                              Telecamera(nome="Sud", sorgente="rtsp://a/2")])

    def cambiando(**campi):
        nuova = replace(base, telecamere=[replace(base.telecamere[0], **campi),
                                          base.telecamere[1]])
        return supervisore(base).applica_config(nuova)

    assert "telecamere" not in cambiando(azimut_centro=212.0), (
        "cambiare l'azimut richiede di riavviare la sorveglianza: si applica subito, "
        "e un avviso che compare sempre smette di essere letto")
    assert "telecamere" not in cambiando(zone_escluse=[[[0.1, 0.1], [0.2, 0.1], [0.2, 0.2]]])
    assert "telecamere" not in cambiando(latitudine=43.8, longitudine=11.0)

    assert "telecamere" in cambiando(sorgente="rtsp://b/9"), (
        "sorgente cambiata senza richiesta di riavvio: il motore continua "
        "a usare la sorgente precedente fino al riavvio")
    assert "telecamere" in cambiando(attiva=False), "una telecamera disattivata senza riavvio"
    assert "telecamere" in cambiando(nome="Nord-Est"), "una telecamera rinominata senza riavvio"
    assert supervisore(base).applica_config(base) == [], "nessuna modifica, riavvio richiesto"


@prova("falsi allarmi: un riquadro che non si muove non è fumo")
def _oggetto_fermo_non_allerta():
    from datetime import datetime, timedelta
    # il caso reale: il rilevatore segnala un cespuglio, sempre nello stesso punto.
    # La persistenza da sola lo CONFERMA, perché cade sempre nella stessa cella
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=3, fermo=True)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(12)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"allerta su un oggetto immobile: è il falso allarme sul cespuglio, "
        f"e dodici minuti di persistenza non lo rendono fumo. {stati}")
    assert "oggetto_fermo" in stati, f"scartato senza indicarne il motivo: {set(stati)}"


@prova("falsi allarmi: se nella zona non cambia niente, la scadenza non supera la verifica temporale")
def _statico_niente_scadenza():
    from datetime import datetime, timedelta
    # un punteggio nullo per 'variazione troppo piccola' è un esito negativo, non un'incertezza
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=2, statico=True)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(10)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"la scadenza ha superato un esito negativo della verifica temporale, "
        f"che non rileva variazioni nella zona. {stati}")


@prova("verifica disattivata: l'allerta parte sulla sola persistenza")
def _verifica_disattivata_allerta():
    from datetime import datetime, timedelta
    # la verifica risponde 'statico', che nel modo predefinito è un veto definitivo
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=0, statico=True,
                                                      modo="disattivata")
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(6)]
    assert "allerta_senza_verifica" in stati, (
        f"con la verifica disattivata l'allerta deve partire dalla persistenza: {stati}")


@prova("verifica disattivata: un oggetto fermo resta scartato")
def _verifica_disattivata_oggetto_fermo():
    from datetime import datetime, timedelta
    # senza verifica temporale lo scarto dell'oggetto fermo è l'ultima difesa
    # contro il cespuglio: se cade anche questa, restano solo falsi allarmi
    # K=3 è il minimo che Config permette senza verifica temporale, perché
    # _immobile valuta da tre riquadri in su
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=0, fermo=True,
                                                      modo="disattivata", k=3)
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(12)]
    assert not any(s.startswith("allerta") for s in stati), (
        f"allerta su un oggetto immobile con la verifica disattivata: {stati}")
    assert "oggetto_fermo" in stati, f"scartato senza indicarne il motivo: {set(stati)}"


@prova("verifica temporale: il modo esteso fa scadere anche il veto statico")
def _scadenza_anche_statico():
    from datetime import datetime, timedelta
    pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=2, statico=True,
                                                      modo="scadenza_anche_statico")
    t0 = datetime(2026, 1, 1, 12, 0)
    stati = [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True))["stato"]
             for i in range(8)]
    assert "allerta_per_scadenza" in stati, (
        f"nel modo esteso la scadenza deve superare il veto statico: {stati}")


def _esiti_criterio_luminosita(colore=(150, 140, 120), schiarimento=3):
    import numpy as np
    from datetime import datetime, timedelta
    pipe, _nero, _R = _pipeline_con_verifica_negativa(scadenza=3, statico=True)
    base = np.zeros((480, 854, 3), np.uint8)
    base[:] = colore
    t0 = datetime(2026, 1, 1, 12, 0)
    esiti = []
    for i in range(12):
        frame = base.copy()
        zona = frame[110:260, 280:440].astype(np.int16) + schiarimento * i
        frame[110:260, 280:440] = np.clip(zona, 0, 255).astype(np.uint8)
        esiti.append(pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True)))
    return esiti


@prova("criterio della luminosità: registra l'allerta senza cambiare l'esito")
def _criterio_luminosita_in_prova():
    esiti = _esiti_criterio_luminosita()
    stati = [e["stato"] for e in esiti]
    assert not any(s.startswith("allerta") for s in stati), (
        f"il criterio è in prova: non deve generare allerte vere. {stati}")
    in_prova = [e["metriche_verifica"].get("allerta_criterio_luminosita") for e in esiti]
    assert any(in_prova), (
        f"la zona si schiarisce rispetto ai dintorni e la verifica dice 'statico': "
        f"il criterio doveva registrare un'allerta. Variazioni: "
        f"{[e['metriche_verifica'].get('variazione_luminosita') for e in esiti]}")
    inizi = [e for e in esiti if e["metriche_verifica"].get("inizio_allerta_criterio_luminosita")]
    assert len(inizi) == 1, (
        f"un episodio va contato una volta, non a ogni minuto: {len(inizi)} inizi")

    for nome, esiti in (
            ("senza schiarimento", _esiti_criterio_luminosita(schiarimento=0)),
            # in bianco e nero o al buio la differenza di luminosità è un lampione
            # o un faro: è lì che le prove su FIgLib hanno dato falsi recuperi
            ("in bianco e nero", _esiti_criterio_luminosita(colore=(130, 130, 130))),
            ("al buio", _esiti_criterio_luminosita(colore=(30, 26, 20)))):
        assert not any(e["metriche_verifica"].get("allerta_criterio_luminosita")
                       for e in esiti), f"allerta del criterio {nome}"


@prova("criterio della luminosità: immagine sempre salvata e conteggio nello storico")
def _criterio_luminosita_storico():
    import threading
    from datetime import datetime
    from vesta.config import Config
    from vesta.motore import MotoreTelecamera, Storico
    from vesta.nativa.stato import etichetta_evento

    m = MotoreTelecamera.__new__(MotoreTelecamera)
    m.config = Config()
    m._lock = threading.Lock()
    adesso = datetime(2026, 9, 1, 12, 0)
    m._ultima_foto_scarto = adesso
    inizio = {"stato": "scartato_verifica",
              "metriche_verifica": {"allerta_criterio_luminosita": True,
                                    "inizio_allerta_criterio_luminosita": True}}
    assert m._immagine_dovuta(inizio, adesso), (
        "senza l'immagine l'allerta del criterio non si può giudicare")
    assert "criterio" in inizio["dettaglio"], inizio.get("dettaglio")
    seguito = {"stato": "scartato_verifica",
               "metriche_verifica": {"allerta_criterio_luminosita": True,
                                     "inizio_allerta_criterio_luminosita": False}}
    assert not m._immagine_dovuta(seguito, adesso), (
        "solo il primo minuto dell'episodio scavalca il limite delle foto degli scarti")

    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-criterio.db")
    for evento in (inizio, seguito, {"stato": "scartato_verifica",
                                     "metriche_verifica": {"variazione_luminosita": 1.2}}):
        st.registra({"istante": datetime.now(), "allerta": False, **evento})
    assert st.riepilogo(7)["allerte_criterio_luminosita"] == 1, st.riepilogo(7)
    righe = st.ultimi(10)
    testi = [etichetta_evento(r)[0] for r in righe]
    assert sum("criterio in prova" in t for t in testi) == 1, testi


@prova("benchmark: misura cosa avrebbe dato il criterio della luminosità")
def _criterio_luminosita_misura():
    from strumenti.collauda import misura

    def esito(minuto, allerta=False, criterio=False, inizio=False):
        return {"minuto": minuto, "allerta": allerta, "stato": "scartato_verifica",
                "conteggio": 1,
                "metriche_verifica": {"allerta_criterio_luminosita": criterio,
                                      "inizio_allerta_criterio_luminosita": inizio}}
    esiti = ([esito(0), esito(1, criterio=True, inizio=True), esito(2, criterio=True)]
             + [esito(i) for i in range(3, 10)]
             + [esito(10, criterio=True, inizio=True), esito(11), esito(12, allerta=True)])
    m = misura(esiti, ignizione=5)
    assert m["ritardo_minuti"] == 7, m
    assert m["ritardo_criterio_luminosita"] == 5, m
    assert m["premature_criterio_luminosita"] == 1, (
        f"un episodio di due minuti prima dell'ignizione è una sola allerta: {m}")
    assert m["allerte_premature"] == 0, m


@prova("analisi a tasselli: spenta per impostazione predefinita, e segnalata se attiva")
def _tasselli_spenti():
    from vesta.config import Config

    assert Config().analisi_a_tasselli is False, (
        "alla soglia predefinita i tasselli rilevano 19 incendi su 30 invece di 22")
    assert not [a for a in Config().avvertenze() if "tasselli" in a]
    assert [a for a in Config(analisi_a_tasselli=True).avvertenze() if "tasselli" in a], (
        "un config.json precedente ha i tasselli scritti attivi: chi lo usa deve saperlo")


def _bash_degli_hook():
    import shutil
    # su Windows Claude Code esegue gli hook con Git Bash: la bash di System32 è
    # quella di WSL, che senza una distribuzione installata non parte
    if os.name == "nt":
        git_bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
        return str(git_bash) if git_bash.exists() else None
    return shutil.which("bash")


def con_bash(nome):
    if _bash_degli_hook():
        return prova(nome)

    def decoratore(funzione):
        salta(nome, "richiede bash (su Windows Git Bash)")
        return funzione
    return decoratore


@con_bash("hook dei commit: blocca un token anche dove python3 non esiste")
def _hook_commit_portabile():
    import json
    import subprocess
    bash = _bash_degli_hook()
    lanciatore = str(RADICE / ".claude" / "hooks" / "controlla_commit.sh")
    cartella = Path(tempfile.mkdtemp(prefix="vesta-hook-"))

    def git(*argomenti):
        subprocess.run(["git", "-c", "user.name=prova", "-c", "user.email=prova@prova",
                        *argomenti], cwd=cartella, check=True, capture_output=True)

    def hook(comando, ambiente=None):
        r = subprocess.run([bash, lanciatore], cwd=cartella, capture_output=True,
                           input=json.dumps({"tool_input": {"command": comando}}),
                           text=True, encoding="utf-8", errors="replace", env=ambiente)
        return r.returncode, r.stderr

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "inizio")
    (cartella / "impostazioni.txt").write_text("token " + "123456789:" + "A" * 35 + "\n")
    codice, errore = hook("git add -A && git commit -m prova")
    assert codice == 2 and "token Telegram" in errore, (
        f"il commit di un token passa: uscita {codice}, {errore!r}. Su Windows "
        f"l'hook non parte se il lanciatore non trova un interprete funzionante")
    assert hook("git status")[0] == 0, "l'hook blocca un comando che non è un commit"
    (cartella / "impostazioni.txt").unlink()
    assert hook("git commit -m prova")[0] == 0, "l'hook blocca un commit pulito"

    # senza nessun Python il controllo non si può fare: il commit si ferma, il
    # resto passa
    senza_python = {**os.environ, "PATH": tempfile.mkdtemp(prefix="vesta-path-vuoto-")}
    for comando in ("git -C . commit -m prova", "git -c user.name=a commit -m prova",
                    "& 'C:\\Program Files\\Git\\cmd\\git.exe' commit -m prova"):
        codice, errore = hook(comando, senza_python)
        assert codice == 2 and "nessun interprete" in errore, (comando, codice, errore)
    assert hook("ls -la", senza_python)[0] == 0


_HOOK_E_REPOSITORY = []


def _hook_e_repository():
    import importlib.util
    import subprocess
    if not _HOOK_E_REPOSITORY:
        spec = importlib.util.spec_from_file_location(
            "controlla_commit", RADICE / ".claude" / "hooks" / "controlla_commit.py")
        hook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hook)
        repository = Path(tempfile.mkdtemp(prefix="vesta-hook-forme-")) / "repository"
        repository.mkdir()
        for argomenti in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "inizio"]):
            subprocess.run(["git", "-c", "user.name=prova", "-c", "user.email=prova@prova",
                            *argomenti], cwd=repository, check=True, capture_output=True)
        (repository / "impostazioni.txt").write_text("token " + "123456789:" + "A" * 35 + "\n")
        _HOOK_E_REPOSITORY.extend((hook, repository))
    return _HOOK_E_REPOSITORY


# (comando, bloccato, lanciato da fuori del repository); {repo} è il repository
# con un token non ancora aggiunto
FORME_DEL_COMMIT = (
    ("git commit -m x", True, False),
    ("git add f && git commit -m x", True, False),
    ("git -C . commit -m x", True, False),
    ("git -c user.name=a commit", True, False),
    ("GIT_AUTHOR_NAME=a git commit", True, False),
    ("git --no-pager commit", True, False),
    ("git.exe commit", True, False),
    ("& 'C:\\Program Files\\Git\\cmd\\git.exe' commit", True, False),
    ("git commit-tree", True, False),
    ("git --git-dir=.git --work-tree . commit -m x", True, False),
    ("git -c alias.ci=commit ci -m x", True, False),
    ('bash -c "git status && git commit -m x"', True, False),
    ('echo "$(git commit -m x)"', True, False),
    ("git `\n  -c user.name=a `\n  commit -m x", True, False),
    ('cd "{repo}" && git commit -m x', True, True),
    ('git -C "{repo}" commit -m x', True, True),
    ("git log --grep commit", False, False),
    ('echo "git commit"', False, False),
    ("git commit-graph write", False, False),
    ("git commit -m x", False, True),
)

for _comando, _bloccato, _da_fuori in FORME_DEL_COMMIT:
    @prova(f"hook dei commit: {'blocca' if _bloccato else 'lascia passare'} "
           f"{_comando.replace(chr(10), ' ')!r}"
           + (" lanciato da fuori del repository" if _da_fuori else ""))
    def _forma_del_commit(comando=_comando, bloccato=_bloccato, da_fuori=_da_fuori):
        hook, repository = _hook_e_repository()
        trovati = hook.controlla({
            "tool_input": {"command": comando.replace("{repo}", str(repository))},
            "cwd": str(repository.parent if da_fuori else repository)})
        if bloccato:
            assert any("token Telegram" in t for t in trovati), (
                f"il commit di un token passa senza controllo: {trovati}")
        else:
            assert not trovati, f"bloccato un comando che non fa commit: {trovati}"


@prova("hook dei commit: un errore nel riconoscimento controlla comunque la cartella")
def _hook_commit_errore_interno():
    hook, repository = _hook_e_repository()
    originale = hook.cartelle_dei_commit

    def guasto(*_):
        raise RecursionError("prova")
    hook.cartelle_dei_commit = guasto
    try:
        trovati = hook.controlla({"tool_input": {"command": "git commit -m x"},
                                  "cwd": str(repository)})
    finally:
        hook.cartelle_dei_commit = originale
    assert any("token Telegram" in t for t in trovati), trovati


@prova("impostazioni: un modo di verifica sconosciuto viene rifiutato")
def _modo_verifica_valido():
    from vesta.config import Config, MODI_VERIFICA

    errori = " ".join(Config(modo_verifica="boh").errori())
    assert "Verifica temporale" in errori, (
        f"un modo inesistente ferma la pipeline all'avvio, non al salvataggio: {errori}")
    for modo in MODI_VERIFICA:
        assert not [e for e in Config(modo_verifica=modo).errori()
                    if "Verifica temporale" in e], modo
    avvisi = " ".join(Config(modo_verifica="disattivata").avvertenze())
    assert "Verifica temporale disattivata" in avvisi, (
        f"chi disattiva la verifica deve leggerlo nelle impostazioni: {avvisi}")

    # senza verifica resta solo lo scarto dell'oggetto fermo, che a K=2 non fa
    # in tempo: la configurazione va rifiutata, non soltanto segnalata
    fragile = " ".join(Config(modo_verifica="disattivata", persistenza_k=2).errori())
    assert "3 rilevamenti" in fragile, (
        f"K=2 senza verifica temporale lascia passare un'allerta sul cespuglio: {fragile}")
    assert not Config(modo_verifica="richiesta", persistenza_k=2).errori(), (
        "il vincolo su K si applica solo ai modi senza verifica")


@prova("impostazioni: una soglia di rilevamento troppo bassa genera un avviso")
def _soglia_bassa_avvisata():
    from vesta.config import Config

    testo = " ".join(Config(soglia_rilevamento=0.05).avvertenze())
    assert "Soglia di rilevamento" in testo, (
        "soglia a 0,05 senza avviso: a quel livello quasi ogni sasso diventa "
        "un rilevamento e la persistenza non lo scarta")
    assert "Soglia di rilevamento" not in " ".join(Config().avvertenze()), \
        "avviso anche con la soglia predefinita"


@prova("barra di stato: su un'immagine in bianco e nero non può mostrare NORMALE")
def _bianco_e_nero_non_e_normale():
    import cv2
    from datetime import datetime
    from vesta.nativa.stato import stato_operativo
    from vesta.temporale import PipelineTemporale, VerificatoreTemporale

    colori = np.zeros((540, 960, 3), np.uint8)
    colori[:270] = (200, 150, 90)
    colori[270:] = (40, 95, 35)
    grigio = cv2.cvtColor(cv2.cvtColor(colori, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)

    # il motivo dell'avviso: se la verifica temporale riuscirà a rilevare il fumo
    # senza colore, questa riga fallisce e l'avviso nella barra di stato va rimosso
    fumo = grigio.copy()
    cv2.rectangle(fumo, (400, 150), (560, 300), (215, 215, 215), -1)
    vuota = cv2.countNonZero(VerificatoreTemporale._maschera_variazione(fumo, grigio)) == 0
    assert vuota, "la verifica temporale rileva una variazione su un'immagine senza colore: l'avviso non serve più"

    t0 = datetime(2026, 1, 1, 12, 0)
    assert PipelineTemporale().elabora(t0, grigio)["monocromatica"] is True, (
        "immagine in bianco e nero non riconosciuta")
    assert PipelineTemporale().elabora(t0, colori)["monocromatica"] is False, (
        "un paesaggio a colori scambiato per bianco e nero: la barra di stato segnalerebbe sempre un guasto")

    base = {"attivo": True, "intervallo_secondi": 60, "secondi_senza_ciclo": 5, "soglie": {}}
    a_colori = stato_operativo({**base, "ultimo_evento": {"stato": "in_osservazione"}})
    assert a_colori.classe == "normale", f"a colori e senza fumo deve mostrare NORMALE, non {a_colori.titolo}"
    monocromatica = stato_operativo({**base, "ultimo_evento": {"stato": "in_osservazione",
                                                               "monocromatica": True}})
    assert monocromatica.classe == "guasto", (
        f"in bianco e nero nessuna allerta automatica può partire e la barra di stato mostra "
        f"{monocromatica.titolo}")
    allerta = stato_operativo({**base, "ultimo_evento": {"stato": "allerta_manuale",
                                                          "allerta": True,
                                                          "monocromatica": True}})
    assert allerta.classe == "allerta", "una segnalazione manuale non può essere nascosta dall'avviso"

    # senza il veto della verifica l'allerta parte anche in bianco e nero: la
    # barra non può dire il contrario di quello che fa il motore
    for modo in ("disattivata", "scadenza_anche_statico"):
        senza_veto = stato_operativo({**base, "soglie": {"modo_verifica": modo},
                                      "ultimo_evento": {"stato": "in_osservazione",
                                                        "monocromatica": True}})
        assert senza_veto.classe == "osservazione", (modo, senza_veto.classe)
        assert "nessuna allerta" not in senza_veto.descrizione, (
            f"con modo_verifica={modo} la barra dice che nessuna allerta può partire, "
            f"ma il motore la invia: {senza_veto.descrizione}")


@prova("verifica disattivata: con il buio le allerte si sospendono solo dove l'opzione è attiva")
def _allerte_sospese_al_buio():
    from datetime import datetime, timedelta
    from vesta.config import Telecamera
    from vesta.nativa.stato import stato_operativo
    from vesta.temporale import LUMINOSITA_BUIO

    def stati(luminosita, sospendi):
        pipe, frame, _R = _pipeline_con_verifica_negativa(scadenza=0, statico=True,
                                                          modo="disattivata", k=3)
        pipe.sospendi_al_buio = sospendi
        frame[:] = luminosita
        t0 = datetime(2026, 9, 27, 20, 30)
        return [pipe.elabora(t0 + timedelta(minutes=i), frame, _R(True)) for i in range(6)]

    notte, giorno = int(LUMINOSITA_BUIO) - 20, int(LUMINOSITA_BUIO) + 30
    sospese = stati(notte, True)
    assert not any(e["allerta"] for e in sospese), (
        f"di notte con l'opzione attiva è partita un'allerta: {[e['stato'] for e in sospese]}")
    assert "allerta_sospesa_buio" in [e["stato"] for e in sospese], (
        "l'allerta sospesa non compare nello storico: una luce che la conferma ogni notte "
        "diventerebbe invisibile")
    assert any(e["allerta"] for e in stati(giorno, True)), (
        "di giorno l'opzione ha sospeso un'allerta: deve valere solo con il buio")
    assert any(e["allerta"] for e in stati(notte, False)), (
        "senza l'opzione la notte sospende le allerte: le altre telecamere perderebbero "
        "la sorveglianza notturna")

    assert Telecamera().allerte_sospese_al_buio is False, "l'opzione deve essere spenta per chi non la sceglie"
    assert Telecamera.da_dizionario({"nome": "x"}).allerte_sospese_al_buio is False, (
        "un config.json scritto prima di questa opzione deve caricarla spenta")

    base = {"attivo": True, "intervallo_secondi": 60, "secondi_senza_ciclo": 5, "soglie": {}}
    barra = stato_operativo({**base, "ultimo_evento": sospese[-1]})
    assert barra.titolo == "BUIO" and "sospes" in barra.descrizione, (
        f"la barra mostra {barra.titolo}: chi guarda deve sapere che di notte nessuna "
        f"allerta parte")


@prova("pesi personalizzati: un archivio con percorsi esterni non scrive fuori dalla cartella")
def _pesi_archivio_malevolo():
    import io
    import tarfile
    from vesta.rilevatori import estrai_onnx

    base = Path(tempfile.mkdtemp(prefix="pesi-", dir=os.environ["VESTA_DATI"]))
    archivio = base / "pesi" / "malevolo.tar.gz"
    archivio.parent.mkdir()
    fuori = base / "fuori.onnx"
    with tarfile.open(archivio, "w:gz") as t:
        for nome in ("../../fuori.onnx", "modello.onnx"):
            dati = b"non un modello"
            voce = tarfile.TarInfo(nome)
            voce.size = len(dati)
            t.addfile(voce, io.BytesIO(dati))
    try:
        estrai_onnx(archivio)
    except Exception:
        pass  # rifiutare l'archivio va bene: conta solo che non scriva fuori
    assert not fuori.exists(), (
        "l'estrazione dei pesi ha scritto fuori dalla sua cartella: un archivio "
        "preparato apposta potrebbe sovrascrivere qualsiasi file dell'utente")


@prova("memoria: il riferimento si misura a buffer pieni, non all'avvio")
def _memoria_a_buffer_pieni():
    from datetime import datetime, timedelta
    from vesta.motore import Supervisore
    from vesta.temporale import FINESTRA_MINUTI

    def riferimento(cicli, accesa_da_minuti):
        s = Supervisore.__new__(Supervisore)
        s.memoria_mb = 900.0
        s._memoria_riferimento = 0.0
        s._giorno_memoria = None
        s.avviato_il = datetime.now() - timedelta(minutes=accesa_da_minuti)
        simulato = _motore_simulato()
        simulato.cicli = cicli
        s.motori = {"Telecamera 1": simulato}
        s._controllo_memoria_se_dovuto()
        return s._memoria_riferimento

    assert riferimento(0, 1) == 0.0, (
        "riferimento preso a buffer vuoti: dodici fotogrammi a 2048 px per "
        "telecamera diventano 'uso di memoria in crescita' nel rapporto giornaliero")
    assert riferimento(FINESTRA_MINUTI, 13) == 900.0, "buffer pieni e nessun riferimento misurato"
    assert riferimento(0, 45) == 900.0, (
        "una telecamera bloccata impedisce per sempre la misura della memoria")


@prova("benchmark: i parametri registrano la larghezza di analisi effettiva")
def _parametri_con_lato():
    from strumenti.benchmark import parametri
    from vesta.config import Config

    p = parametri(Config())
    assert p.get("larghezza_analisi") == Config().larghezza_analisi_effettiva() and p["larghezza_analisi"], (
        f"larghezza_analisi registrata come {p.get('larghezza_analisi')!r}: a 0 la sceglie la "
        f"RAM, e due baseline di computer diversi sembrerebbero confrontabili")


def _sequenza_di_prova(dove: Path, fotogrammi: int = 5) -> Path:
    import cv2
    from vesta.temporale import _scena_sintetica

    dove.mkdir(parents=True, exist_ok=True)
    for i in range(fotogrammi):
        scena = _scena_sintetica(seme=7 + i)
        cv2.imwrite(str(dove / f"prova_{i - 2:+d}.jpg"), scena)
    return dove


class _RilevatoreFinto:
    nome = "finto"
    pronto = True

    def __init__(self):
        self.chiamate = 0

    def analizza(self, frame):
        from vesta.rilevatori import Rilevamento, RisultatoInferenza
        self.chiamate += 1
        x = 100 + self.chiamate * 5
        return RisultatoInferenza(
            modello="finto", confidenza=0.6,
            rilevamenti=[Rilevamento("smoke", 0.6, (x, 120, x + 60, 190))],
            millisecondi=1.0)


@prova("cache del rilevatore: riprodurre dalla registrazione dà gli stessi esiti")
def _cache_esiti_identici():
    from strumenti.cache_rilevatore import CacheRilevatore
    from strumenti.collauda import riproduci
    from vesta.config import Config

    base = Path(tempfile.mkdtemp(prefix="cache-", dir=os.environ["VESTA_DATI"]))
    sequenza = _sequenza_di_prova(base / "20260101_FIRE_prova")
    config, impronta = Config(), {"prova": 1}

    rilevatore = _RilevatoreFinto()
    scrittura = CacheRilevatore(base / "cache", sequenza.name, impronta, scrittura=True)
    attesi = riproduci(sequenza, rilevatore, config, cache=scrittura)
    scrittura.chiudi()
    assert rilevatore.chiamate == len(attesi), "il rilevatore non è stato chiamato a ogni fotogramma"

    # il rilevatore qui è quello vero della riproduzione: se la cache non venisse
    # usata, chiamate risalirebbe e gli esiti cambierebbero
    muto = _RilevatoreFinto()
    lettura = CacheRilevatore(base / "cache", sequenza.name, impronta)
    ottenuti = riproduci(sequenza, muto, config, cache=lettura)
    assert muto.chiamate == 0, f"la riproduzione ha rifatto {muto.chiamate} inferenze"
    assert repr(ottenuti) == repr(attesi), (
        "la riproduzione dalla registrazione non coincide fotogramma per fotogramma")


@prova("cache del rilevatore: una registrazione interrotta riparte dalle sequenze mancanti")
def _cache_ripresa():
    import inspect
    from strumenti import benchmark
    from strumenti.cache_rilevatore import apri
    from strumenti.collauda import riproduci
    from vesta.config import Config

    base = Path(tempfile.mkdtemp(prefix="cache-", dir=os.environ["VESTA_DATI"]))
    sequenza = _sequenza_di_prova(base / "20260101_FIRE_prova")
    config, impronta = Config(), {"prova": 1}

    prima = apri(base / "cache", sequenza.name, impronta, registrazione=True)
    assert prima.scrittura, "una sequenza mai registrata non viene registrata"
    attesi = riproduci(sequenza, _RilevatoreFinto(), config, cache=prima)
    prima.chiudi()
    assert not list((base / "cache").glob("*.tmp")), "la scrittura atomica lascia file temporanei"

    muto = _RilevatoreFinto()
    seconda = apri(base / "cache", sequenza.name, impronta, registrazione=True)
    ottenuti = riproduci(sequenza, muto, config, cache=seconda)
    assert not seconda.scrittura and muto.chiamate == 0, (
        f"la ripresa ha rifatto {muto.chiamate} inferenze su una sequenza già registrata")
    assert repr(ottenuti) == repr(attesi), "la ripresa non rilegge le uscite registrate"
    assert "apri(" in inspect.getsource(benchmark._elabora_sequenza), (
        "il benchmark non usa apri(): --registra-rilevatore ripartirebbe da zero")


@prova("collaudo: una raccolta interrotta non unisce nella persistenza fotogrammi lontani")
def _riproduzione_con_orari():
    import shutil
    from strumenti.collauda import riproduci
    from vesta.config import Config

    base = Path(tempfile.mkdtemp(prefix="orari-", dir=os.environ["VESTA_DATI"]))
    sorgente = _sequenza_di_prova(base / "sintetica", fotogrammi=3)
    immagini = sorted(sorgente.iterdir())

    def conteggio_massimo(nomi):
        cartella = base / nomi[-1]
        cartella.mkdir()
        for immagine, nome in zip(immagini, nomi):
            shutil.copy(immagine, cartella / f"{nome}.jpg")
        return max(e["conteggio"] for e in riproduci(cartella, _RilevatoreFinto(), Config()))

    # tre minuti di fila confermano a K=3; con un riavvio di mezz'ora in mezzo
    # no, perché il terzo cade fuori dalla finestra di N minuti
    assert conteggio_massimo(["20260922_180100", "20260922_180200", "20260922_180300"]) >= 3, (
        "tre rilevamenti consecutivi non confermano: la prova non misura niente")
    assert conteggio_massimo(["20260922_190100", "20260922_190200", "20260922_193200"]) < 3, (
        "la riproduzione ignora l'orario nel nome: un buco di mezz'ora conta un minuto")


@prova("cache del rilevatore: l'impronta copre i parametri del rilevatore e non quelli della pipeline")
def _cache_impronta():
    from strumenti.cache_rilevatore import PARAMETRI_RILEVATORE, impronta
    from vesta.config import Config

    assert impronta(Config(), None) == impronta(Config(soglia_rilevamento=0.9), None), (
        "soglia_rilevamento invalida la registrazione: la applica la pipeline, non "
        "il rilevatore, ed è il parametro che si prova più spesso")
    assert impronta(Config(), None) == impronta(Config(larghezza_analisi=640), None), (
        "larghezza_analisi invalida la registrazione: dipende dalla RAM, e la cache "
        "non sarebbe riusabile su un altro computer")
    for chiave in PARAMETRI_RILEVATORE:
        valore = getattr(Config(), chiave)
        diverso = (not valore) if isinstance(valore, bool) else type(valore)(valore) + 1
        assert impronta(Config(**{chiave: diverso}), None) != impronta(Config(), None), (
            f"'{chiave}' cambia le uscite del rilevatore ma non l'impronta: la "
            f"registrazione verrebbe riusata per un modello diverso")


@prova("cache del rilevatore: un'impronta diversa e un fotogramma mancante si fermano subito")
def _cache_rifiuti():
    from strumenti.cache_rilevatore import CacheIncompatibile, CacheRilevatore

    base = Path(tempfile.mkdtemp(prefix="cache-", dir=os.environ["VESTA_DATI"])) / "cache"
    scrittura = CacheRilevatore(base, "seq", {"risoluzione_inferenza": 1024}, scrittura=True)
    scrittura.scrivi("a.jpg", _RilevatoreFinto().analizza(None))
    scrittura.chiudi()

    try:
        CacheRilevatore(base, "seq", {"risoluzione_inferenza": 640})
    except CacheIncompatibile as errore:
        assert "risoluzione_inferenza" in str(errore), errore
    else:
        raise AssertionError("una registrazione fatta con altri parametri è stata accettata")

    try:
        CacheRilevatore(base, "mai_registrata", {"risoluzione_inferenza": 1024})
    except CacheIncompatibile:
        pass
    else:
        raise AssertionError("una sequenza mai registrata è stata accettata")

    # un fotogramma assente è un errore: saltarlo darebbe una misura diversa
    # senza dirlo, ed è il modo in cui una registrazione interrotta mente
    lettura = CacheRilevatore(base, "seq", {"risoluzione_inferenza": 1024})
    try:
        lettura.leggi("b.jpg")
    except CacheIncompatibile as errore:
        assert "b.jpg" in str(errore), errore
    else:
        raise AssertionError("un fotogramma non registrato è stato accettato")


def _archivio_di_prova(dove: Path, file: dict) -> Path:
    import zipfile
    dove.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dove, "w") as z:
        for nome, contenuto in file.items():
            z.writestr(nome, contenuto)
    return dove


@solo_windows("installatore: non sovrascrive una cartella che non è VESTA")
def _installatore_cartelle():
    from vesta import installatore as inst

    base = Path(tempfile.mkdtemp(prefix="installatore-", dir=os.environ["VESTA_DATI"]))
    assert inst.motivo_rifiuto_cartella(base / "VESTA") is None, "una cartella nuova viene rifiutata"
    assert inst.motivo_rifiuto_cartella(Path("VESTA")), "un percorso relativo viene accettato"
    assert inst.motivo_rifiuto_cartella(Path(base.anchor)), "la radice del disco viene accettata"
    assert inst.motivo_rifiuto_cartella(base / "100%"), (
        "un % nel percorso finisce in una riga di PowerShell")

    altrui = base / "Documenti"
    altrui.mkdir()
    (altrui / "tesi.docx").write_bytes(b"x")
    assert inst.motivo_rifiuto_cartella(altrui), (
        "una cartella con file di altri programmi viene accettata: l'aggiornamento "
        "la sposterebbe e la eliminerebbe")
    archivio = _archivio_di_prova(base / "archivio.zip", {"VESTA.exe": b"exe"})
    try:
        inst.installa_programma(archivio, altrui, "9.9.9")
        raise AssertionError("installata sopra i documenti dell'utente")
    except inst.ErroreInstallazione:
        pass
    assert (altrui / "tesi.docx").exists(), "i file presenti sono stati eliminati"

    copiata = base / "Copiata"
    copiata.mkdir()
    (copiata / "VESTA.exe").write_bytes(b"x")
    assert "copiata manualmente" in (inst.motivo_rifiuto_cartella(copiata) or ""), (
        "una VESTA copiata manualmente, senza installazione.json, risulta installata: "
        "la disinstallazione eliminerebbe una cartella che non ha creato")

    try:
        inst.disinstalla_programma(altrui)
        raise AssertionError("la disinstallazione accetta una cartella senza installazione.json")
    except inst.ErroreInstallazione:
        pass
    assert (altrui / "tesi.docx").exists()

    esterno = _archivio_di_prova(base / "percorso-esterno.zip", {"VESTA.exe": b"exe", "../fuori.txt": b"x"})
    try:
        inst.installa_programma(esterno, base / "Esterno" / "VESTA", "9.9.9")
        raise AssertionError("un archivio con ../ scrive fuori dalla cartella")
    except inst.ErroreInstallazione:
        pass
    assert not (base / "Esterno" / "fuori.txt").exists(), "il file è stato scritto fuori dalla cartella"
    assert not (base / "Esterno" / "VESTA").exists(), "resta un'installazione incompleta"


@solo_windows("installatore: l'aggiornamento sostituisce l'intero programma")
def _installatore_aggiorna():
    from vesta import installatore as inst

    base = Path(tempfile.mkdtemp(prefix="installatore-", dir=os.environ["VESTA_DATI"]))
    cartella = base / "Programmi" / "VESTA"
    vecchio = _archivio_di_prova(base / "v1.zip", {"VESTA.exe": b"v1", "_internal/solo_v1.txt": b"x"})
    nuovo = _archivio_di_prova(base / "v2.zip", {"VESTA.exe": b"v2", "_internal/solo_v2.txt": b"x"})

    avanzamenti = []
    inst.installa_programma(vecchio, cartella, "1.0",
                            lambda fatti, totale, nome: avanzamenti.append((fatti, totale)))
    assert inst.installazione_valida(cartella), "installata ma senza installazione.json"
    assert avanzamenti and avanzamenti[-1][0] == avanzamenti[-1][1], avanzamenti

    inst.installa_programma(nuovo, cartella, "2.0")
    assert (cartella / "VESTA.exe").read_bytes() == b"v2"
    assert not (cartella / "_internal" / "solo_v1.txt").exists(), (
        "un file della versione precedente resta dopo l'aggiornamento: una DLL "
        "vecchia accanto a quelle nuove causa errori difficili da individuare")
    assert inst.leggi_installazione(cartella)["versione"] == "2.0"
    residui = sorted(p.name for p in cartella.parent.iterdir())
    assert residui == ["VESTA"], f"restano cartelle temporanee: {residui}"

    danneggiato = base / "danneggiato.zip"
    danneggiato.write_bytes(b"non e' uno zip")
    try:
        inst.installa_programma(danneggiato, cartella, "3.0")
        raise AssertionError("installato un archivio danneggiato")
    except inst.ErroreInstallazione:
        pass
    assert (cartella / "VESTA.exe").read_bytes() == b"v2", (
        "un archivio danneggiato ha modificato l'installazione funzionante")

    vero = inst.processi_nella_cartella
    inst.processi_nella_cartella = lambda c, escludi=None: [4242]
    try:
        inst.installa_programma(nuovo, cartella, "4.0")
        raise AssertionError("aggiornata mentre VESTA è in esecuzione da quella cartella")
    except inst.ErroreInstallazione as errore:
        assert "chiudila" in str(errore), errore
    finally:
        inst.processi_nella_cartella = vero
    assert inst.leggi_installazione(cartella)["versione"] == "2.0"

    if sys.platform == "win32":
        # in una .venv sys.executable è un lanciatore che avvia il Python di base:
        # il processo che esegue le prove ha l'immagine di quest'ultimo
        qui = Path(getattr(sys, "_base_executable", sys.executable)).parent
        assert os.getpid() in inst.processi_nella_cartella(qui, escludi=()), (
            "processi_nella_cartella non rileva nemmeno questo interprete: non "
            "saprebbe che VESTA è aperta prima di sostituirla")
        assert os.getpid() not in inst.processi_nella_cartella(qui), (
            "la disinstallazione conterebbe se stessa fra le istanze di VESTA aperte")


@prova("installatore: collegamenti e rimozione funzionano con un apostrofo nel percorso")
def _installatore_quotatura():
    import importlib.util
    import vesta.installatore as inst

    cartella = Path("C:/Users/D'Amico/AppData/Local/Programs/VESTA")
    script = inst.comando_collegamento(Path("C:/Users/D'Amico/Desktop/VESTA.lnk"),
                                       cartella / "VESTA.exe")[-1]
    assert "D''Amico" in script and "D'Amico" not in script.replace("D''Amico", ""), script
    rimozione = inst.comando_rimozione_differita(cartella, 1234)[-1]
    assert "D''Amico" in rimozione and "Wait-Process -Id 1234" in rimozione, rimozione

    ambiente = inst.ambiente_figlio()
    assert ambiente.get("PYINSTALLER_RESET_ENVIRONMENT") == "1", (
        "VESTA.exe lanciata dall'installatore a file unico cercherebbe i suoi file "
        "nella cartella temporanea dell'installatore")

    spec = importlib.util.spec_from_file_location("instradatore", RADICE / "vesta.py")
    instradatore = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instradatore)
    assert "disinstalla" in instradatore.COMANDI_ESEGUIBILE, (
        "compilata, VESTA.exe non conosce 'disinstalla', e la voce in App installate "
        "esegue un comando inesistente")


@prova("configurazione guidata: l'indirizzo Reolink si compone, e una password che lo spezzerebbe viene rifiutata")
def _indirizzo_reolink():
    from vesta.sorgenti import PERCORSI_REOLINK, indirizzo_reolink

    assert indirizzo_reolink(" 192.168.1.50 ", "admin", "Abc!123") == \
        "rtsp://admin:Abc!123@192.168.1.50:554/Preview_01_main"
    assert indirizzo_reolink("192.168.1.50", "admin", "x", PERCORSI_REOLINK[1]).endswith(
        "/h264Preview_01_main")
    for ip, utente, password, atteso in (
            ("", "admin", "x", "Manca l'indirizzo IP"),
            ("192.168.1.300", "admin", "x", "non è un indirizzo IP valido"),
            ("rtsp://192.168.1.50", "admin", "x", "senza rtsp://"),
            ("192.168.1.50", "", "x", "Manca il nome utente"),
            ("192.168.1.50", "admin", "pa@ss", "(@)"),
            ("192.168.1.50", "admin", "pa ss/1", "(spazio /)"),
            ("192.168.1.50", "admin", "100%", "(%)")):
        try:
            indirizzo_reolink(ip, utente, password)
        except ValueError as errore:
            assert atteso in str(errore), f"{ip!r} {password!r}: {errore}"
        else:
            raise AssertionError(f"{ip!r}, {utente!r}, {password!r} accettati: l'indirizzo "
                                 f"RTSP risultante non si aprirebbe, senza dire perché")


@prova("configurazione guidata: la prova della telecamera spiega l'errore invece di sollevarlo")
def _prova_sorgente():
    import socket
    import time
    import cv2
    import numpy as np
    from vesta.sorgenti import ProvaSorgente, prova_reolink, prova_sorgente

    esito = prova_sorgente("sintetica")
    assert esito.riuscita and (esito.larghezza, esito.altezza) == (1280, 720), esito.errore
    assert not esito.monocromatica and not esito.buia

    grigie = Path(tempfile.mkdtemp(prefix="vesta-grigie-"))
    for i in range(2):
        cv2.imwrite(str(grigie / f"{i}.jpg"), np.full((90, 160, 3), 128, np.uint8))
    esito = prova_sorgente(str(grigie))
    assert esito.riuscita and esito.monocromatica, (
        "un'immagine in bianco e nero non viene segnalata: chi configura non sa che "
        "nessuna allerta automatica potrà partire")

    esito = prova_sorgente(str(grigie / "inesistente"))
    assert not esito.riuscita and "non riconosciuta" in esito.errore, esito.errore

    # una porta appena liberata su 127.0.0.1 rifiuta la connessione: è la
    # telecamera accesa con RTSP spento
    with socket.socket() as libera:
        libera.bind(("127.0.0.1", 0))
        porta = libera.getsockname()[1]
    inizio = time.monotonic()
    esito = prova_sorgente(f"rtsp://admin:segreta@127.0.0.1:{porta}/Preview_01_main")
    assert time.monotonic() - inizio < 5, "la prova aspetta il timeout di OpenCV"
    assert not esito.riuscita and "RTSP è spento" in esito.errore, esito.errore
    assert "segreta" not in esito.errore + esito.dettaglio

    provati = []

    def finta(indirizzo):
        provati.append(indirizzo.rsplit("/", 1)[-1])
        if indirizzo.endswith("/h264Preview_01_main"):
            return prova_sorgente("sintetica")
        return ProvaSorgente(errore="no", dettaglio="impossibile aprire lo stream")

    indirizzo, esito = prova_reolink("10.0.0.5", "admin", "x", prova=finta)
    assert esito.riuscita and indirizzo.endswith("/h264Preview_01_main"), (
        "la telecamera che risponde solo al percorso del proprio codec resta inutilizzabile")
    provati.clear()
    _, esito = prova_reolink("10.0.0.5", "admin", "x",
                             prova=lambda u: provati.append(u) or ProvaSorgente(
                                 errore="non risponde", dettaglio="rete"))
    assert len(provati) == 1 and not esito.riuscita, (
        "un IP che non risponde viene riprovato con gli altri percorsi: un minuto d'attesa inutile")


@prova("Telegram: il gruppo si trova dagli aggiornamenti del bot, senza cercare il Chat ID")
def _telegram_gruppi():
    from vesta.notifiche import gruppi_da_aggiornamenti, trova_gruppi, verifica_token

    def membro(chat, stato="member"):
        return {"my_chat_member": {"chat": chat, "new_chat_member": {"status": stato}}}

    aggiornamenti = {"ok": True, "result": [
        membro({"id": -11, "title": "Vecchio gruppo", "type": "group"}),
        {"message": {"chat": {"id": 55, "first_name": "Mario", "type": "private"}}},
        membro({"id": -22, "title": "Squadra", "type": "group"}),
        {"message": {"chat": {"id": -22, "title": "Squadra", "type": "group"},
                     "migrate_to_chat_id": -1009}},
        {"message": {"chat": {"id": -1009, "title": "Squadra", "type": "supergroup"}}},
        membro({"id": -11, "title": "Vecchio gruppo", "type": "group"}, "kicked"),
        membro({"id": -33, "title": "Prove", "type": "group"}),
    ]}
    gruppi = gruppi_da_aggiornamenti(aggiornamenti)
    assert [(g.id, g.titolo) for g in gruppi] == [("-33", "Prove"), ("-1009", "Squadra"),
                                                   ("55", "Mario")], gruppi

    class Risposta:
        def __init__(self, codice, dati):
            self.status_code, self._dati = codice, dati

        def json(self):
            return self._dati

    chiamate = []

    def http(codice, dati):
        def chiama(url, json=None, timeout=None):
            chiamate.append(url)
            return Risposta(codice, dati)
        return chiama

    assert not verifica_token("non è un token", http=http(200, {})).riuscito
    assert not chiamate, "un token malformato arriva a Telegram"
    esito = verifica_token("123:abc", http=http(200, {"ok": True, "result": {"username": "vesta_bot"}}))
    assert esito.riuscito and esito.nome_bot == "vesta_bot"
    esito = verifica_token("123:abc", http=http(401, {"ok": False, "error_code": 401}))
    assert not esito.riuscito and "BotFather" in esito.dettaglio
    esito = trova_gruppi("123:abc", http=http(409, {"ok": False, "error_code": 409,
                                                     "description": "Conflict: webhook"}))
    assert not esito.riuscito and "altro programma" in esito.dettaglio, esito.dettaglio
    esito = trova_gruppi("123:abc", http=http(200, {"ok": True, "result": []}))
    assert not esito.riuscito and "/start@" in esito.dettaglio
    assert trova_gruppi("123:abc", http=http(200, aggiornamenti)).gruppi == gruppi


@prova("Telegram: il token del bot non compare negli errori di rete")
def _telegram_token_mascherato():
    import requests
    import vesta.notifiche as notifiche
    from vesta.config import maschera_credenziali_nel_testo

    token = "123456789:AAH-segreto_token"
    testo = (f"HTTPSConnectionPool(host='api.telegram.org', port=443): Max retries "
             f"exceeded with url: /bot{token}/sendMessage")
    assert token not in maschera_credenziali_nel_testo(testo)

    def rete_assente(url, **_):
        raise requests.exceptions.ConnectionError(testo)

    originale, tentativi = requests.post, notifiche.TENTATIVI
    requests.post, notifiche.TENTATIVI = rete_assente, 1
    try:
        esito = notifiche.NotificatoreTelegram(token, "-100", invio_attivo=True).invia_prova()
        rifiutato = notifiche.verifica_token(token)
    finally:
        requests.post, notifiche.TENTATIVI = originale, tentativi
    assert not esito.consegnato and "segreto" not in esito.dettaglio, (
        f"il dettaglio della consegna, che finisce nello storico e nel registro, "
        f"contiene il token: {esito.dettaglio}")
    assert "segreto" not in rifiutato.dettaglio, rifiutato.dettaglio


@prova("configurazione guidata: al primo avvio la sorveglianza aspetta la telecamera")
def _da_configurare():
    import json
    from dataclasses import asdict
    from vesta.config import Config, Telecamera, da_configurare
    from vesta.motore import Supervisore
    from vesta.nativa.stato import stato_operativo

    assert da_configurare(Config())
    assert not da_configurare(Config(telecamere=[Telecamera(sorgente="sintetica")]))
    assert not da_configurare(Config(configurazione_completata=True)), (
        "chi sceglie la webcam nella configurazione guidata la ritroverebbe a ogni avvio, "
        "e la sorveglianza non ripartirebbe mai da sola")

    # un config.json scritto prima della configurazione guidata non ha la chiave
    file = Path(tempfile.mkdtemp(prefix="vesta-config-")) / "config.json"
    dati = asdict(Config(telecamere=[Telecamera(sorgente="rtsp://a:b@10.0.0.5/x")]))
    dati.pop("configurazione_completata")
    file.write_text(json.dumps(dati), encoding="utf-8")
    assert not da_configurare(Config.carica(file)), (
        "una postazione già configurata si ferma dopo l'aggiornamento")

    istantanea = Supervisore(Config()).istantanea()
    stato = stato_operativo(istantanea)
    assert stato.titolo == "FERMO" and "Configurazione guidata" in stato.descrizione, stato


@prova("configurazione guidata: alla fine config.json ha telecamera e Telegram, e la sorveglianza parte")
def _configurazione_guidata():
    import json
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QDialog

    app = QApplication.instance() or QApplication([])
    from vesta.config import FILE_CONFIG, Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.nativa.configurazione_guidata import (INDIRIZZO, P_RIEPILOGO, REOLINK,
                                                     ConfigurazioneGuidata)
    from vesta.notifiche import EsitoInvio, EsitoTelegram, GruppoTelegram

    def apri(config):
        config.salva()
        supervisore = Supervisore(config)
        avvii = []
        supervisore.avvia = lambda: avvii.append(1)
        g = ConfigurazioneGuidata(supervisore)
        g._esegui = lambda funzione, al_termine, al_fallimento: al_termine(funzione())
        g.verifica_token = lambda token: EsitoTelegram(True, "", nome_bot="vesta_bot")
        g.trova_gruppi = lambda token: EsitoTelegram(
            True, "", gruppi=[GruppoTelegram("-1009", "Squadra", "supergroup")])
        g.invia_prova = lambda token, chat, postazione: EsitoInvio(True, "consegnato")
        return g, avvii

    g, avvii = apri(Config())
    assert g.tipo.checkedId() == REOLINK, "al primo avvio la scelta proposta è la webcam"
    g.avanti.click()
    g.tipo.button(INDIRIZZO).setChecked(True)
    g.indirizzo.setText("sintetica")
    assert not g.avanti.isEnabled(), "si prosegue senza aver provato la telecamera"
    g.pulsante_prova.click()
    assert g.avanti.isEnabled(), f"prova non riuscita: {g.esito_telecamera.text()}"
    g.avanti.click()
    g.avanti.click()
    assert not g.avanti.isEnabled(), "si prosegue con Telegram senza messaggio di prova"
    g.token.setText("123:abc")
    g.pulsante_controlla.click()
    g.pulsante_trova.click()
    g.pulsante_messaggio.click()
    g.avanti.click()
    assert g.pila.currentIndex() == P_RIEPILOGO
    g.avanti.click()
    salvata = json.loads(FILE_CONFIG.read_text(encoding="utf-8"))
    assert salvata["telecamere"][0]["sorgente"] == "sintetica"
    assert (salvata["telegram_token"], salvata["telegram_chat_id"]) == ("123:abc", "-1009")
    assert salvata["invio_attivo"] and salvata["configurazione_completata"], (
        "il messaggio di prova è arrivato ma le allerte restano spente")
    assert avvii == [1] and g.result() == QDialog.Accepted, "la sorveglianza non parte"

    g, avvii = apri(Config())
    prima = FILE_CONFIG.read_bytes()
    g.avanti.click()
    g.tipo.button(INDIRIZZO).setChecked(True)
    g.indirizzo.setText("sintetica")
    g.reject()
    assert FILE_CONFIG.read_bytes() == prima and not avvii, "Annulla ha salvato qualcosa"

    zone = [[[0.1, 0.1], [0.3, 0.1], [0.3, 0.3]]]
    esistente = Config(
        telecamere=[Telecamera(nome="Nord", sorgente="sintetica", azimut_centro=200.0,
                               zone_escluse=zone),
                    Telecamera(nome="Sud", sorgente="sintetica")],
        telegram_token="123:abc", telegram_chat_id="-1009", invio_attivo=True,
        configurazione_completata=True)
    g, avvii = apri(esistente)
    g.avanti.click()
    g.pulsante_prova.click()
    g.avanti.click()
    g.avanti.click()
    assert g.avanti.isEnabled(), "con Telegram già attivo bisogna rifare tutto"
    g.avanti.click()
    g.avanti.click()
    salvata = Config.carica()
    assert [t.nome for t in salvata.telecamere] == ["Nord", "Sud"], "la seconda telecamera è sparita"
    assert salvata.telecamere[0].zone_escluse == zone and salvata.telecamere[0].azimut_centro == 200.0, (
        "riaprire la configurazione guidata ha cancellato zone escluse o direzione")
    assert salvata.invio_attivo and salvata.telegram_chat_id == "-1009"

    g, _ = apri(Config(telecamere=[Telecamera(sorgente="rtsp://admin:segreta@10.0.0.5:554/stream1")],
                       configurazione_completata=True))
    assert g.tipo.checkedId() == INDIRIZZO and "segreta" not in g.indirizzo.text(), (
        "la password RTSP compare in chiaro nella finestra")
    assert g._sorgente_scelta()[0] == "rtsp://admin:segreta@10.0.0.5:554/stream1", (
        "l'indirizzo mostrato con *** sostituirebbe quello vero")
    g.reject()
    g, _ = apri(Config(telecamere=[Telecamera(sorgente="rtsp://admin:pw1@10.0.0.6:554/h264Preview_01_main")],
                       configurazione_completata=True))
    assert g.tipo.checkedId() == REOLINK and g.ip.text() == "10.0.0.6"
    assert g._sorgente_scelta()[0].endswith("/h264Preview_01_main"), (
        "riaprendo la finestra il percorso trovato dalla prova torna quello predefinito")
    g.reject()


@prova("registro delle modifiche: chi ha cambiato cosa, senza segreti e senza bloccare il salvataggio")
def _registro_modifiche():
    from vesta.config import Config, Telecamera, descrivi_modifica, leggi_modifiche

    cartella = Path(tempfile.mkdtemp(prefix="vesta-modifiche-", dir=os.environ["VESTA_DATI"]))
    file, registro = cartella / "config.json", cartella / "modifiche.jsonl"
    c = Config(telecamere=[Telecamera(nome="Nord", sorgente="rtsp://admin:pw-vecchia-7@10.0.0.5/x")],
               telegram_token="123:tok-primo-x", url_controllo_esterno="https://hc-ping.com/ping-uno")
    c.salva(file, origine="prova")
    assert not registro.exists(), "il primo salvataggio non cambia niente, ma è stato registrato"

    c.soglia_rilevamento = 0.2
    c.notifiche_sospese = True
    c.telecamere[0].sorgente = "rtsp://admin:pw-nuova-8@10.0.0.6/x"
    c.telegram_token = "123:tok-secondo-y"
    c.url_controllo_esterno = "https://hc-ping.com/ping-due"
    c.salva(file, origine="impostazioni")
    testo = registro.read_text(encoding="utf-8")
    for segreto in ("pw-vecchia-7", "pw-nuova-8", "tok-primo-x", "tok-secondo-y", "ping-uno", "ping-due"):
        assert segreto not in testo, f"{segreto} è finito in chiaro nel registro delle modifiche"
    voci = leggi_modifiche(percorso=registro)
    assert len(voci) == 1 and voci[0]["origine"] == "impostazioni", voci
    per_chiave = {(m.get("telecamera"), m["chiave"]): m for m in voci[0]["modifiche"]}
    soglia = per_chiave[(None, "soglia_rilevamento")]
    assert (soglia["prima"], soglia["dopo"], soglia["avanzata"]) == (
        Config().soglia_rilevamento, 0.2, True), soglia
    assert per_chiave[(None, "notifiche_sospese")]["dopo"] is True, "la sospensione non risulta"
    assert ("Nord", "sorgente") in per_chiave, "il cambio di telecamera non risulta"
    descrizioni = " ".join(descrivi_modifica(m) for m in voci[0]["modifiche"])
    assert "Token del bot Telegram cambiato" in descrizioni, descrizioni

    # un registro che non si scrive non deve costare le impostazioni
    registro.unlink()
    registro.mkdir()
    c.soglia_rilevamento = 0.25
    c.salva(file)
    assert Config.carica(file).soglia_rilevamento == 0.25, "registro non scrivibile: salvataggio perso"
    assert leggi_modifiche(percorso=registro) == []


@prova("rapporto giornaliero: le impostazioni cambiate compaiono, con ⚠️ se sono misurate")
def _rapporto_modifiche():
    from datetime import datetime
    from vesta.config import Config
    from vesta.motore import Storico, Supervisore, _riga_modifiche

    def rapporto(modifiche):
        m = Supervisore.__new__(Supervisore)
        m._config = Config(rapporto_giornaliero=True, ora_rapporto_giornaliero=8)
        m.storico = Storico(Path(tempfile.mkdtemp(dir=os.environ["VESTA_DATI"])) / "rapporto.db")
        m.motori = {"Telecamera 1": _motore_simulato()}
        m.memoria_mb = m._memoria_riferimento = 0.0
        m.stato_accesso_automatico = lambda: None
        voci = [{"istante": "2026-11-02T15:00:00", "utente": "volontario",
                 "origine": "impostazioni", "modifiche": modifiche}] if modifiche else []
        m.leggi_modifiche = lambda dal=None, al=None: voci
        partiti = []
        m.coda = _coda_finta({"accoda": lambda self, ev, immagine=None: partiti.append(ev)})
        m._rapporto_giornaliero_se_dovuto(datetime(2026, 11, 3, 9, 0), False)
        return partiti[-1]

    def riga(rapporto):
        righe = [r for r in rapporto["rapporto_giornaliero"].splitlines()
                 if "Impostazioni cambiate" in r]
        return righe[0] if righe else ""

    assert not riga(rapporto([])), "riga delle modifiche senza modifiche"
    normale = riga(rapporto([{"chiave": "postazione", "prima": "A", "dopo": "B", "avanzata": False}]))
    assert "volontario" in normale and "A → B" in normale and "⚠️" not in normale, normale
    misurata = riga(rapporto([{"chiave": "soglia_rilevamento", "prima": 0.3, "dopo": 0.5,
                               "avanzata": True}]))
    assert misurata.startswith("⚠️"), misurata

    # il rapporto di prova è già irregolare per i fotogrammi mancanti: il giudizio
    # sulle modifiche si controlla da solo
    voce = lambda *modifiche: [{"utente": "v", "modifiche": list(modifiche)}]
    assert _riga_modifiche(voce({"chiave": "postazione", "dopo": "B", "avanzata": False}))[1] is False
    for anomala in ({"chiave": "soglia_rilevamento", "dopo": 0.5, "avanzata": True},
                    {"chiave": "invio_attivo", "dopo": False, "avanzata": False},
                    {"chiave": "notifiche_sospese", "dopo": True, "avanzata": False}):
        assert _riga_modifiche(voce(anomala))[1] is True, f"{anomala['chiave']} passa in silenzio"


@prova("impostazioni: le avanzate restano chiuse, e salvarle chiede conferma")
def _impostazioni_avanzate():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta.config import FILE_CONFIG, Config, Telecamera
    from vesta.motore import Supervisore
    from vesta.nativa.pagine.impostazioni import PaginaImpostazioni
    from vesta.nativa.stile import palette_preferita
    from vesta.notifiche import EsitoInvio

    config = Config(telecamere=[Telecamera(nome="Nord", sorgente="sintetica",
                                           modo_verifica="disattivata", intervallo_secondi=120)],
                    soglia_rilevamento=0.25, telegram_token="123:salvato",
                    configurazione_completata=True)
    config.salva()
    imp = PaginaImpostazioni(Supervisore(config), palette_preferita())
    imp._esegui = lambda funzione, al_termine, al_fallimento: al_termine(funzione())
    assert imp._avanzate.isHidden(), "le impostazioni misurate sono aperte per impostazione predefinita"
    riepilogo = imp._riepilogo_avanzate.text()
    assert riepilogo.startswith("3 impostazioni avanzate") and "Soglia" in riepilogo, (
        f"da chiuse le avanzate nascondono una modifica: {riepilogo!r}")

    domande = []
    imp._conferma = lambda testo: domande.append(testo) or False
    imp._campi["postazione"].setText("Sede nord")
    imp._salva()
    assert not domande and Config.carica().postazione == "Sede nord", (
        "il nome della postazione chiede la conferma delle impostazioni misurate")

    prima = FILE_CONFIG.read_bytes()
    imp._imposta_campo("pausa_allerte_minuti", config.pausa_allerte_minuti + 5)
    imp._salva()
    assert domande and "Pausa" in domande[-1], f"nessuna conferma: {domande}"
    assert FILE_CONFIG.read_bytes() == prima, "rispondendo No il file è cambiato"
    imp._conferma = lambda testo: True
    imp._salva()
    assert Config.carica().pausa_allerte_minuti == config.pausa_allerte_minuti + 5

    imp._ripristina_valori_predefiniti()
    assert imp._telecamere[0].get("modo_verifica") is None and imp._telecamere[0].get(
        "intervallo_secondi") is None, (
        "il ripristino lascia i valori della telecamera, che scavalcano quelli generali")
    assert imp._valore_campo("soglia_rilevamento") == Config().soglia_rilevamento

    inviati = []
    imp.invia_prova = lambda token, chat, postazione: (
        inviati.append((token, chat)) or EsitoInvio(True, "consegnato"))
    imp._campi["telegram_chat_id"].setText("-100777")
    imp._btn_prova_telegram.click()
    assert inviati == [("123:salvato", "-100777")], (
        f"il messaggio di prova non usa i campi non salvati: {inviati}")
    assert "inviato" in imp._esito_telegram.text(), imp._esito_telegram.text()


@prova("guida: nel programma installato nessun testo rimanda a comandi da console")
def _guida_senza_comandi():
    import re
    from vesta import percorsi
    from vesta.config import rimedio_pesi_mancanti
    from vesta.nativa.guida_contenuto import sezioni_html
    from vesta.nativa.stile import palette_preferita

    assert "vesta.py" in rimedio_pesi_mancanti(), "da sorgente il comando serve"
    originale = percorsi.compilato
    percorsi.compilato = lambda: True
    try:
        sezioni = sezioni_html(palette_preferita())
        rimedio = rimedio_pesi_mancanti()
    finally:
        percorsi.compilato = originale
    # VESTA.exe non ha console: un comando citato non lo può eseguire nessuno
    comando = re.compile(r"vesta\.py|VESTA\.bat|VESTA\.exe\s+[a-z-]")
    assert not comando.search(rimedio), rimedio
    for ancora, _etichetta, html in sezioni:
        trovato = comando.search(html)
        assert not trovato, f"il capitolo {ancora} cita {trovato.group(0)!r}"


@prova("disinstallazione: propone di disattivare l'accesso automatico solo se è di questo utente")
def _disinstallazione_accesso_automatico():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication.instance() or QApplication([])
    from vesta.accesso_automatico import valuta
    from vesta.nativa.installatore import domanda_accesso_automatico, finestra_disinstallazione

    utente = "SEDE\\postazione"
    attivo = valuta({"AutoAdminLogon": "1", "DefaultUserName": "postazione",
                     "DefaultDomainName": "SEDE"}, utente)
    altro = valuta({"AutoAdminLogon": "1", "DefaultUserName": "chiosco"}, utente)
    assert domanda_accesso_automatico(None) is None
    assert domanda_accesso_automatico(valuta({}, utente)) is None
    assert domanda_accesso_automatico(altro) is None, (
        "VESTA propone di disattivare un accesso automatico che non ha attivato lei")
    domanda = domanda_accesso_automatico(attivo)
    assert domanda and "postazione" in domanda, domanda

    finestra, casella = finestra_disinstallazione("1.0", Path("C:/VESTA"), domanda)
    assert casella is not None and casella.isChecked(), (
        "la disinstallazione lascia il PC entrare senza password, se nessuno ci pensa")
    assert finestra.defaultButton() is finestra.button(QMessageBox.No)
    assert finestra.button(QMessageBox.Yes).text() == "Disinstalla", (
        "il pulsante dice Yes: Qt non ha le traduzioni italiane")
    _, casella = finestra_disinstallazione("1.0", Path("C:/VESTA"), None)
    assert casella is None


@prova("installatore: avvio automatico proposto, scelte di un aggiornamento mantenute")
def _installatore_scelte():
    import json
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from vesta import accesso_automatico as aa
    from vesta import installatore as inst
    from vesta.nativa.installatore import crea_finestra

    # registro e accesso automatico sono sostituiti anche per l'installazione nuova:
    # sul PC della postazione VESTA è già installata e l'accesso automatico è attivo
    def finestra(cartella_registrata, stato):
        registrata, stato_vero = inst.cartella_registrata, aa.stato_corrente
        inst.cartella_registrata = lambda: cartella_registrata
        aa.stato_corrente = lambda utente=None: stato
        try:
            return crea_finestra(archivio)
        finally:
            inst.cartella_registrata, aa.stato_corrente = registrata, stato_vero

    archivio = Path(tempfile.mkdtemp(dir=os.environ["VESTA_DATI"])) / "programma.zip"
    nuova = finestra(None, None)
    assert nuova.avvio_automatico.isChecked() and nuova.accesso_automatico.isChecked(), (
        "in un'installazione nuova l'avvio automatico non è proposto")
    nuova.close()

    precedente = Path(tempfile.mkdtemp(dir=os.environ["VESTA_DATI"]))
    (precedente / inst.NOME_ESEGUIBILE).write_bytes(b"")
    (precedente / inst.FILE_INSTALLAZIONE).write_text(
        json.dumps({"versione": "0.9", "avvio_automatico": False}), encoding="utf-8")
    aggiornamento = finestra(precedente, aa.valuta(
        {"AutoAdminLogon": "1", "DefaultUserName": "postazione"}, "postazione"))
    assert not aggiornamento.avvio_automatico.isChecked(), (
        "l'aggiornamento riattiva l'avvio automatico che era stato tolto")
    assert not aggiornamento.accesso_automatico.isEnabled() and "già attivo" in (
        aggiornamento.accesso_automatico.text()) and aggiornamento.accesso_gia_attivo, (
        "con l'accesso automatico già attivo l'aggiornamento chiede di nuovo la password")
    aggiornamento.close()


@prova("cartella dati: da sorgente VESTA-sviluppo, installata VESTA-dati, e le due si aprono insieme")
def _cartella_dati_sviluppo():
    from vesta import percorsi

    impostata = os.environ.pop("VESTA_DATI")
    originale = percorsi.compilato
    try:
        assert percorsi.cartella_dati() == Path.home() / "VESTA-sviluppo", percorsi.cartella_dati()
        mutex_sviluppo = percorsi.nome_mutex()
        percorsi.compilato = lambda: True
        assert percorsi.cartella_dati() == Path.home() / "VESTA-dati", percorsi.cartella_dati()
        assert percorsi.nome_mutex() != mutex_sviluppo, (
            "con lo stesso blocco di istanza la VESTA di sviluppo non parte accanto a quella installata")
        os.environ["VESTA_DATI"] = impostata
        assert percorsi.cartella_dati() == Path(impostata), "VESTA_DATI non ha la precedenza"
    finally:
        percorsi.compilato = originale
        os.environ["VESTA_DATI"] = impostata
    app = (RADICE / "vesta" / "nativa" / "app.py").read_text(encoding="utf-8")
    assert "NOME_MUTEX = percorsi.nome_mutex()" in app, "app.py non usa il nome del blocco di istanza"


@prova("sviluppo: prepara il PC un passo alla volta, non ripete i passi fatti e si ferma al primo problema")
def _sviluppo_preparazione():
    import ast
    from strumenti.sviluppo import Preparazione

    sorgente = (RADICE / "strumenti" / "sviluppo.py").read_text(encoding="utf-8")
    moduli = set()
    for nodo in ast.parse(sorgente).body:
        if isinstance(nodo, ast.Import):
            moduli |= {a.name for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom):
            moduli |= ({f"vesta.{a.name}" for a in nodo.names} if nodo.module == "vesta"
                       else {nodo.module})
    assert moduli <= {"__future__", "argparse", "os", "shutil", "subprocess", "sys", "pathlib",
                      "typing", "vesta.percorsi"}, f"parte prima delle librerie, ma importa {moduli}"

    originale = os.environ["VESTA_DATI"]
    base = Path(tempfile.mkdtemp(prefix="sviluppo-", dir=originale))
    os.environ["VESTA_DATI"] = str(base / "dati")

    import contextlib
    import io

    class PreparazioneMuta(Preparazione):
        # le tabelle simulate, con "NO ... Fermo qui", finirebbero nell'output di
        # 'vesta.py sviluppo' proprio prima di quella vera, e sembrerebbero un errore
        def esegui(self, con_prove=True, con_pesi=True):
            with contextlib.redirect_stdout(io.StringIO()):
                return super().esegui(con_prove, con_pesi)

    def preparazione(radice, **valori):
        p = PreparazioneMuta(radice)
        p.windows, p.versione, p.bit64 = True, (3, 12, 7), True
        p.eseguibile, p.prefisso = "C:\\Python312\\python.exe", "C:\\Python312"
        p.comandi, p.esiti_comandi = [], {}
        p._variabile_permanente = lambda: None
        for chiave, valore in valori.items():
            setattr(p, chiave, valore)

        def esegui(comando):
            p.comandi.append(" ".join(comando))
            if "venv" in comando:
                p.python_ambiente().parent.mkdir(parents=True, exist_ok=True)
                p.python_ambiente().write_bytes(b"")
                (radice / ".venv" / "pyvenv.cfg").write_text("home = C:\\Python312\nversion = 3.12.7\n")
            if "scarica" in comando:
                (base / "dati" / "pesi" / "prova").mkdir(parents=True, exist_ok=True)
                (base / "dati" / "pesi" / "prova" / "onnx_cpu.tar.gz").write_bytes(b"")
            return p.esiti_comandi.get(comando[-1], 0)
        p._esegui = esegui
        p._trova = lambda programma: f"C:\\Git\\cmd\\{programma}.exe"
        return p

    try:
        radice = base / "VESTA"
        prima = preparazione(radice)
        assert prima.esegui() == 0, prima.riepilogo()
        passi = ["-m venv", "--upgrade pip", "--require-hashes -r requisiti-windows.lock.txt",
                 "vesta.py scarica --pesi", "vesta.py prove"]
        assert len(prima.comandi) == len(passi) and all(
            atteso in comando for atteso, comando in zip(passi, prima.comandi)), prima.comandi
        assert "Pronto" in prima.riepilogo() and (base / "dati").is_dir()

        seconda = preparazione(radice)
        assert seconda.esegui() == 0, seconda.riepilogo()
        assert not any("-m venv" in c or "vesta.py scarica" in c for c in seconda.comandi), (
            f"la seconda esecuzione rifà ambiente o pesi: {seconda.comandi}")

        rifiuti = {
            "Microsoft Store": dict(eseguibile="C:\\Users\\a\\AppData\\Local\\Microsoft\\"
                                    "WindowsApps\\python.exe"),
            "32 bit": dict(bit64=False),
            "py -3.12": dict(versione=(3, 13, 1)),
        }
        for atteso, valori in rifiuti.items():
            p = preparazione(radice, **valori)
            assert p.esegui() == 1 and not p.comandi and atteso in p.esiti[0][2], (atteso, p.esiti)
            assert "Fermo qui" in p.riepilogo()

        p = preparazione(base / "OneDrive - Personale" / "VESTA")
        assert p.esegui() == 1 and "OneDrive" in p.esiti[-1][2] and not p.comandi, p.esiti

        p = preparazione(radice)
        p._trova = lambda programma: None
        assert p.esegui() == 1 and "Git" in p.esiti[-1][2], p.esiti

        os.environ["VESTA_DATI"] = str(Path.home() / "VESTA-dati")
        p = preparazione(radice)
        assert p.esegui() == 1 and "installata" in p.esiti[-1][2] and not p.comandi, (
            "la preparazione usa la cartella dati della VESTA installata")
        os.environ["VESTA_DATI"] = str(base / "dati")

        p = preparazione(radice, esiti_comandi={"prove": 1})
        assert p.esegui() == 1 and p.esiti[-1][0] == "prove", p.esiti

        p = preparazione(radice)
        p._variabile_permanente = lambda: "C:\\Users\\a\\VESTA-sviluppo"
        assert p.esegui() == 1 and "VESTA installata" in p.esiti[-1][2] and not p.comandi, (
            "una VESTA_DATI permanente cambierebbe la cartella della VESTA installata")

        vecchia = base / "vecchia"
        (vecchia / ".venv" / "Scripts").mkdir(parents=True)
        (vecchia / ".venv" / "Scripts" / "python.exe").write_bytes(b"")
        (vecchia / ".venv" / "pyvenv.cfg").write_text("home = C:\\Python313\nversion = 3.13.1\n")
        p = preparazione(vecchia)
        assert p.esegui() == 1 and "cancellare la cartella .venv" in p.esiti[-1][2], p.esiti
        assert not any("pip" in c for c in p.comandi), "installa nella .venv di un altro Python"

        p = preparazione(radice)
        assert p.esegui(con_pesi=False) == 0 and not any("scarica" in c for c in p.comandi)

        corrente = os.getcwd()
        os.chdir(base)
        os.environ["VESTA_DATI"] = "dati-relativa"
        try:
            p = preparazione(radice)
            p.esegui(con_prove=False, con_pesi=False)
            assert os.environ["VESTA_DATI"] == str((base / "dati-relativa").resolve()), (
                "scarica e prove, lanciati dalla cartella del repository, userebbero un'altra cartella")
        finally:
            os.chdir(corrente)
            os.environ["VESTA_DATI"] = str(base / "dati")

        linux = preparazione(radice, windows=False)
        assert linux.requisiti() == ["-r", "requisiti.txt"], linux.requisiti()

        from vesta import percorsi
        con_ambiente = base / "con-ambiente"
        python = percorsi.python_ambiente(con_ambiente, windows=True)
        senza_console = percorsi.python_ambiente(con_ambiente, windows=True, senza_console=True)
        rilanciato = os.environ.pop("VESTA_AMBIENTE_ATTIVO", None)
        try:
            usa = lambda prefisso, eseguibile="C:\\Python312\\python.exe": percorsi.ambiente_da_usare(  # noqa: E731
                con_ambiente, prefisso, eseguibile, windows=True)
            assert usa(sys.prefix) is None, "senza .venv"
            python.parent.mkdir(parents=True)
            python.write_bytes(b"")
            senza_console.write_bytes(b"")
            assert usa(sys.prefix) == python, (
                "'python vesta.py' con il Python di sistema non passa a quello della .venv")
            assert usa(sys.prefix, "C:\\Python312\\pythonw.exe") == senza_console, (
                "avviata con pythonw, VESTA si rilancerebbe con una finestra di console")
            assert usa(str(con_ambiente / ".venv")) is None, (
                "dentro la .venv vesta.py si rilancerebbe all'infinito")
            os.environ["VESTA_AMBIENTE_ATTIVO"] = "1"
            assert usa(sys.prefix) is None, "un processo già rilanciato si rilancerebbe ancora"
        finally:
            os.environ.pop("VESTA_AMBIENTE_ATTIVO", None)
            if rilanciato is not None:
                os.environ["VESTA_AMBIENTE_ATTIVO"] = rilanciato
    finally:
        os.environ["VESTA_DATI"] = originale


@prova("scarica --pesi: uno scaricamento non riuscito esce con 1, non con 0")
def _scarica_pesi_uscita():
    import strumenti.scarica as scarica

    originali = scarica.scarica_pesi, scarica.stampa_ambiente
    scarica.stampa_ambiente = lambda: None
    try:
        scarica.scarica_pesi = lambda nome: []
        assert scarica.main(["--pesi"]) == 1, "la CI e vesta.py sviluppo non vedono l'errore"
        scarica.scarica_pesi = lambda nome: [Path("modello.onnx")]
        assert scarica.main(["--pesi"]) == 0
    finally:
        scarica.scarica_pesi, scarica.stampa_ambiente = originali


@prova("rilancio nella .venv: Ctrl+C lascia chiudere in ordine il processo vero")
def _rilancio_ctrl_c():
    import signal
    import subprocess

    sorgente = (RADICE / "vesta" / "percorsi.py").read_text(encoding="utf-8")
    assert "subprocess.call(" not in sorgente, "subprocess.call uccide il figlio dopo Ctrl+C"
    if os.name == "nt":
        return
    base = Path(tempfile.mkdtemp(prefix="rilancio-", dir=os.environ["VESTA_DATI"]))
    python = base / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    segno = base / "chiuso.txt"
    figlio = base / "figlio.py"
    figlio.write_text(
        "import sys, time\n"
        "try:\n"
        "    print('pronto', flush=True)\n"
        "    time.sleep(30)\n"
        "except KeyboardInterrupt:\n"
        "    time.sleep(1)\n"
        "    open(sys.argv[1], 'w').write('chiuso')\n", encoding="utf-8")
    genitore = base / "genitore.py"
    genitore.write_text(
        f"import sys\nsys.path.insert(0, {str(RADICE)!r})\nfrom pathlib import Path\n"
        f"from vesta.percorsi import rilancia_in_ambiente\n"
        f"sys.exit(rilancia_in_ambiente(Path({str(base)!r}), Path({str(figlio)!r}), [{str(segno)!r}]))\n",
        encoding="utf-8")
    ambiente = {k: v for k, v in os.environ.items() if k != "VESTA_AMBIENTE_ATTIVO"}
    processo = subprocess.Popen([sys.executable, str(genitore)], env=ambiente, text=True,
                                stdout=subprocess.PIPE, start_new_session=True)
    try:
        assert processo.stdout.readline().strip() == "pronto", "il processo vero non è partito"
        os.killpg(processo.pid, signal.SIGINT)
        assert processo.wait(timeout=20) == 0, processo.returncode
    finally:
        if processo.poll() is None:
            os.killpg(processo.pid, signal.SIGKILL)
        processo.stdout.close()
    assert segno.exists(), "il processo vero è stato ucciso prima di chiudere in ordine"


@prova("da sorgente: chi aveva i dati in VESTA-dati viene avvisato della cartella nuova")
def _dati_precedenti():
    from vesta import percorsi

    casa = Path(tempfile.mkdtemp(prefix="casa-", dir=os.environ["VESTA_DATI"]))
    impostata = os.environ.pop("VESTA_DATI")
    try:
        assert percorsi.dati_precedenti(casa) is None, "senza dati di prima non c'è niente da dire"
        (casa / "VESTA-dati").mkdir()
        (casa / "VESTA-dati" / "config.json").write_text("{}", encoding="utf-8")
        assert percorsi.dati_precedenti(casa) == casa / "VESTA-dati"
        (casa / "VESTA-sviluppo").mkdir()
        (casa / "VESTA-sviluppo" / "config.json").write_text("{}", encoding="utf-8")
        assert percorsi.dati_precedenti(casa) is None, "l'avviso si ripeterebbe a ogni avvio"
        (casa / "VESTA-sviluppo" / "config.json").unlink()
        os.environ["VESTA_DATI"] = str(casa / "altrove")
        assert percorsi.dati_precedenti(casa) is None, "con VESTA_DATI la cartella è una scelta"
    finally:
        os.environ["VESTA_DATI"] = impostata
    app = (RADICE / "vesta" / "nativa" / "app.py").read_text(encoding="utf-8")
    assert app.index("percorsi.dati_precedenti()") < app.index("cfgmod.crea_cartelle()"), (
        "dopo crea_cartelle e salva la cartella nuova ha già un config.json e l'avviso non compare")


def main() -> int:
    print("\n  PROVE AUTOMATICHE DI VESTA\n")
    testo_saltate = f", {saltate} saltate" if saltate else ""
    print(f"  {superate} superate, {fallite} fallite{testo_saltate}")
    print()
    return 1 if fallite else 0


if __name__ == "__main__":
    sys.exit(main())
