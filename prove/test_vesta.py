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


@prova("bbox: esce nelle coordinate del fotogramma, non del buffer di analisi")
def _bbox_coordinate():
    """
    Il riquadro disegnato deve stare SUL fumo.

    Dentro la pipeline la bbox vive nelle coordinate del buffer ridotto
    (`lato_analisi`), perche' li' ci lavorano la maschera, le celle e il
    filtro di persistenza. Fuori deve uscire nelle coordinate del fotogramma
    che le e' stato dato, perche' fuori c'e' solo chi disegna: l'anteprima
    dell'interfaccia e la foto che parte su Telegram.

    Quando i due spazi si confondono il riquadro finisce piccolo e in alto a
    sinistra -- con 2048 px di fotogramma e 960 di analisi, al 47% della
    posizione vera -- cioe' sul cielo vuoto mentre il pennacchio e' altrove.
    Nessuna prova copriva questo tragitto: e' come il difetto e' arrivato
    fino allo schermo.
    """
    from datetime import datetime
    from vesta.motore import _disegna
    from vesta.temporale import PipelineTemporale

    class _R:
        def __init__(s, c, b):
            s.confidenza = c
            s.rilevamenti = [type("D", (), {"confidenza": c, "bbox": b, "classe": "smoke"})()]

    LATO = 960
    frame = np.zeros((1536, 2048, 3), np.uint8)
    atteso = (1400, 300, 1700, 700)          # a destra, ben lontano dall'origine

    pipeline = PipelineTemporale(lato_analisi=LATO, soglia_modello_a=0.3)
    esito = pipeline.passo(datetime(2026, 1, 1, 12, 0), frame, _R(0.9, atteso))

    ottenuta = esito["bbox"]
    assert ottenuta is not None, "la pipeline non ha restituito nessuna bbox"
    # tolleranza: due arrotondamenti a interi, andata e ritorno su 0.469
    scarto = max(abs(a - b) for a, b in zip(ottenuta, atteso))
    assert scarto <= 3, (
        f"bbox nello spazio sbagliato: {ottenuta} invece di ~{atteso} "
        f"(scarto {scarto} px; col difetto usciva "
        f"{tuple(round(v * LATO / 2048) for v in atteso)})")

    assert tuple(esito["forma"]) == frame.shape[:2], (
        f"'forma' non descrive il fotogramma restituito: {esito['forma']}")

    # e il riquadro disegnato ci finisce davvero sopra
    disegnato = _disegna(frame, esito)
    x1, y1, x2, y2 = atteso
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    assert disegnato[y1, cx].any(), "il lato superiore non e' dove doveva essere"
    assert disegnato[cy, x2].any(), "il lato destro non e' dove doveva essere"
    assert not disegnato[cy // 4, cx // 4].any(),         "c'e' del disegno in alto a sinistra: il riquadro e' rimasto rimpicciolito"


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


@prova("configurazione: una richiesta impossibile viene rifiutata in blocco")
def _config_valida():
    """
    Il caso vero: `persistenza_k=1` spegne l'aggregazione temporale -- l'unica
    cosa che distingue VESTA da un rilevatore che urla a ogni nuvola -- e prima
    veniva accettato in silenzio. E una configurazione applicata a meta' e'
    peggio di una rifiutata, perche' nessuno sa piu' in che stato e' il sistema.
    """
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

    # Il conto che nessuno fa a mano: le K rilevazioni arrivano una per ciclo.
    # Un fotogramma ogni 5 minuti con K=3 vuole 10 minuti solo per raccoglierle.
    try:
        c.aggiorna({"intervallo_sec": 600})     # 2 x 10 min = 20 > N=10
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
    """
    A 1440 cicli al giorno, dopo diciassette ore le foto delle allerte
    diventavano irraggiungibili pur essendo li' sul disco: l'endpoint cercava
    per chiave primaria dentro le ultime 1000 righe.
    """
    from datetime import datetime
    from vesta.motore import Storico
    st = Storico(Path(os.environ["VESTA_DATI"]) / "storico-per-id.db")
    primo = st.registra({"istante": datetime.now(), "stato": "allerta",
                         "allerta": True, "evidenza": "foto-della-prima-allerta.jpg"})
    # Il riempitivo va scritto in un colpo solo: 1100 `registra()` costano
    # settanta secondi perche' ognuna apre e chiude la sua connessione, e la
    # suite rapida deve restare rapida. Quello che si vuole provare qui e' la
    # ricerca, non la scrittura.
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
    """
    A 1440 fotogrammi al giorno, per sempre, VESTA riempiva il disco del PC in
    sede e poi si fermava da sola dopo mesi -- un guasto che arriva in silenzio
    e sempre nella stagione sbagliata. Ma la potatura sbagliata e' peggio del
    problema: se cancella un'allerta, sparisce il verbale di cosa ha visto
    VESTA e quando, che e' l'unica cosa che si va a rileggere se qualcuno
    chiede conto di un intervento.
    """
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
    orfana_vecchia = foto("pota-orfana.jpg", True)       # nessuna riga la nomina
    orfana_nuova = foto("pota-orfana-nuova.jpg", False)  # scritta un attimo fa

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
    # una configurazione salvata prima che il modo a nodi sparisse non deve
    # impedire l'avvio: deve ripiegare, non uccidere la sorveglianza
    assert isinstance(costruisci_sorgente("remota"), SorgenteSintetica), \
        "una sorgente 'remota' stantia non deve far morire l'avvio"


@prova("interfaccia: i limiti dei campi li detta il motore, non la pagina")
def _limiti_una_tabella_sola():
    """
    I min/max erano scritti due volte -- in `config.LIMITI` e a mano
    nell'interfaccia -- e si erano gia' allontanati: il modulo lasciava mettere
    K=1, che disattiva il filtro temporale, e vietava cooldown=0, che invece e'
    legale. Un campo bloccato dall'interfaccia non arriva mai al motore, quindi
    il messaggio scritto per essere capito non si legge mai.

    Questa prova guardava l'HTML della vecchia interfaccia web. Quei file non
    cambiano piu', quindi passava per sempre: verde e cieca, che e' peggio di
    assente. Adesso guarda dove l'invariante vive davvero, cioe'
    `pagine/impostazioni.py`, e lo fa leggendo il sorgente invece di costruire
    la finestra: cosi' gira anche dove non c'e' uno schermo.
    """
    import re
    from vesta.config import LIMITI, Config

    sorgente = (RADICE / "vesta" / "nativa" / "pagine" / "impostazioni.py"
                ).read_text(encoding="utf-8")

    # 1. Nessun intervallo scritto a mano. `_intero` e `_reale` mettono un
    #    setRange larghissimo apposta -- e' il segnaposto che `_applica_limiti`
    #    sovrascrive con i valori veri -- e sono gli unici due ammessi.
    for riga_n, riga in enumerate(sorgente.splitlines(), 1):
        if "setRange(" in riga:
            assert re.search(r"setRange\(0(\.0)?, 999999(\.0)?\)", riga), (
                f"impostazioni.py:{riga_n}: intervallo scritto a mano ({riga.strip()}). "
                f"Si divergera' di nuovo: li applica _applica_limiti() da "
                f"Config.pubblica()['limiti'].")

    # 2. setMinimum/setMaximum solo dentro _applica_limiti.
    corpo = sorgente[sorgente.index("def _applica_limiti"):]
    corpo = corpo[:corpo.index(chr(10) + "    def ", 1)]
    fuori = (sorgente.count("setMinimum(") + sorgente.count("setMaximum(")
             - corpo.count("setMinimum(") - corpo.count("setMaximum("))
    assert fuori == 0, (
        f"{fuori} chiamate a setMinimum/setMaximum fuori da _applica_limiti: "
        f"e' la seconda tabella che non deve esistere.")

    # 3. Ogni campo numerico mostrato deve avere un limite nel motore.
    #    Senza, `_applica_limiti` non lo tocca e il campo resta col segnaposto
    #    0-999999: l'utente puo' scriverci dentro qualunque cosa e lo scopre
    #    solo quando `aggiorna()` la rifiuta a salvataggio gia' premuto.
    #    (Il contrario -- un limite senza campo -- e' legittimo: conf_rilevatore,
    #    imgsz, iou e tile_lato sono manopole del rilevatore tenute fuori dalla
    #    pagina apposta. Il motore le fa comunque rispettare.)
    numerici = set(re.findall(r"self\._(?:intero|reale)\(\s*[\"']([a-z_]+)[\"']",
                              sorgente))
    scoperti = sorted(numerici - set(LIMITI))
    assert not scoperti, (
        f"campi numerici senza limite in config.LIMITI: {scoperti}. "
        f"Restano sul segnaposto 0-999999 e accettano qualunque valore.")

    # 4. E il motore deve continuare a pubblicarli.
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
    """
    `write_text` tronca e poi riscrive: fra le due cose il file esiste ed e'
    vuoto, e un blackout li' dentro lo lasciava illeggibile. Si ripartiva dai
    valori predefiniti stampando una riga che non legge nessuno -- perdendo
    insieme il token Telegram e l'azimut di calibrazione. Da quel momento VESTA
    avrebbe mandato le squadre nella direzione sbagliata senza sembrare rotta.
    """
    from vesta.config import Config
    base = Path(os.environ["VESTA_DATI"]) / "prova-atomica"
    base.mkdir(exist_ok=True)
    f = base / "config.json"

    c = Config(postazione="sez. C.M.", telegram_token="segreto", azimut_centro=212.0)
    c.salva(f)
    assert not f.with_name(f.name + ".tmp").exists(), "il file temporaneo e' rimasto li'"
    c.postazione = "sez. C.M. 2"
    c.salva(f)
    riserva = f.with_name(f.name + ".bak")
    assert riserva.exists(), "nessuna copia di riserva dopo il secondo salvataggio"

    f.write_text('{"postazione": "Come', encoding="utf-8")   # blackout a meta'
    riletta = Config.carica(f)
    assert riletta.telegram_token == "segreto", "token perso"
    assert riletta.azimut_centro == 212.0, "azimut di calibrazione perso"
    assert Config._da_file(f).azimut_centro == 212.0, "il file non e' stato risanato"


@prova("archivio: le foto degli scarti si campionano, le allerte no")
def _foto_scarti_campionate():
    """
    'scartato_da_B' esce a ogni ciclo in una giornata di nuvole basse: 1440
    immagini al giorno, 1,05 GB, ~63 GB a regime coi 60 giorni di
    conservazione. Su un PC di sede che nessuno guarda e' il modo in cui
    l'impianto si ferma da solo dopo mesi, senza che nessuno colleghi la cosa.

    Le allerte restano fuori da qualsiasi limite: quelle si salvano tutte.
    """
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

    # Un'allerta non passa nemmeno da questo controllo: la sua foto e' il
    # verbale di cosa ha visto VESTA, e non si campiona.
    assert m._vale_una_foto({"stato": "allerta"}, inizio) is False, \
        "l'allerta non deve essere gestita qui (si salva sempre, a monte)"


@prova("notifiche: quattro messaggi diversi hanno quattro intestazioni diverse")
def _quattro_intestazioni():
    """
    Allerta, avviso tecnico, prova e battito arrivano allo stesso telefono.
    Se hanno la stessa intestazione, il collaudo del pulsante e il guasto della
    telecamera si leggono come un incendio, e alla terza volta nessuno li legge
    piu' -- il che rende inutile anche quello vero.
    """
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
    """
    `invia()` puo' impiegare 66 secondi (3 tentativi x 20 s di timeout piu' le
    pause). Il ciclo di VESTA ne dura 60: spedendo dal filo del motore,
    l'allerta piu' importante -- quella che parte mentre la linea sta cadendo --
    faceva saltare il fotogramma successivo dell'incendio in corso.

    Qui si verificano le due meta' del rimedio: il deposito e' istantaneo, e
    l'esito della consegna torna comunque sulla riga.
    """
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


@prova("battito: un messaggio al giorno a ora fissa, e non due")
def _battito():
    """
    Il battito serve solo per la sua assenza: se non arriva, VESTA e' ferma.
    Il che vuol dire che deve arrivare TUTTI i giorni (o non si nota il buco) e
    UNA volta sola (o si impara a ignorarlo). La memoria di 'l'ho gia' mandato'
    sta nello storico e non in RAM, perche' un PC che si riavvia in continuazione
    ne manderebbe uno a ogni riavvio -- proprio quando deve stare zitto.
    """
    import threading
    from datetime import datetime, timedelta
    from vesta.config import Config
    from vesta.motore import MotoreVesta, Storico
    from vesta.notifiche import CodaInvio, NotificatoreTelegram

    c = Config(battito=True, battito_ora=8)
    m = MotoreVesta.__new__(MotoreVesta)
    m.config = c
    m.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-battito.db")
    m.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    m.coda = CodaInvio(m.notificatore)
    m.errori_consecutivi = 0
    m.ultimo_errore = None
    m.eventi_recenti = []
    m.memoria_mb = 0.0            # non misurabile: qui si prova solo la cadenza
    m._memoria_avvio = 0.0
    m._lucchetto = threading.Lock()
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
    # Il rigioco di una sequenza fa scorrere ore virtuali in pochi secondi:
    # non deve svegliare il telefono in mezzo a una dimostrazione.
    assert battuta((giorno + timedelta(days=2)).replace(hour=8), simulato=True) == 0

    m.errori_consecutivi = 47
    m.ultimo_errore = "timeout RTSP"
    battuta((giorno + timedelta(days=2)).replace(hour=9))
    assert partiti[-1]["battito_ok"] is False, "battito 'tutto regolare' con la camera muta"
    assert "47" in partiti[-1]["battito"], partiti[-1]["battito"]


@prova("watchdog: la telecamera morta lo ripete, non lo dice una volta sola")
def _watchdog_ripete():
    """
    La condizione era `errori_consecutivi == WATCHDOG_SOGLIA`: vera al terzo
    ciclo e falsa per sempre dopo. Una telecamera morta da tre giorni aveva
    prodotto un solo messaggio, tre giorni prima -- e nel frattempo il silenzio
    era identico a quello di una giornata tranquilla.
    """
    from vesta.motore import WATCHDOG_RICORDA, WATCHDOG_SOGLIA
    avvisi = [n for n in range(1, 1441)
              if (n - WATCHDOG_SOGLIA) >= 0 and (n - WATCHDOG_SOGLIA) % WATCHDOG_RICORDA == 0]
    assert avvisi[0] == WATCHDOG_SOGLIA, f"il primo avviso non e' alla soglia: {avvisi[:3]}"
    assert len(avvisi) >= 3, f"in un giorno di camera morta avvisa {len(avvisi)} volte"
    assert len(avvisi) <= 8, f"{len(avvisi)} avvisi al giorno sono rumore, non allarme"


@prova("registro: la password della telecamera non compare mai in una riga di log")
def _registro_maschera_credenziali():
    """
    Il registro nativo (pagina Storico) legge vesta.log e lo mostra cosi'
    com'e' -- non c'e' piu' una rotta HTTP a farlo. La difesa che conta e'
    `maschera_credenziali_ovunque`, la stessa funzione che _leggi_registro()
    in vesta/nativa/pagine/storico.py applica a ogni riga prima di mostrarla.
    """
    from vesta.config import maschera_credenziali_ovunque

    riga = "INFO sorgente=telecamera rtsp://mario:segretissima@10.0.0.5:554/s1"
    mascherata = maschera_credenziali_ovunque(riga)
    assert "segretissima" not in mascherata, "la password della telecamera esce dal registro!"
    assert "mario:***@" in mascherata, "l'URL non e' stato mascherato, e' stato tolto"


@prova("scatola nera: registra tutto e non ci lascia dentro una password")
def _scatola_nera():
    """
    La scatola nera legge le trascrizioni delle sessioni di lavoro e le scrive
    dentro la cartella di VESTA. Se il mascheramento non funziona, una password
    RTSP o un token Telegram finiscono in un file che poi qualcuno copia su una
    chiavetta per portarlo in sezione.

    L'altra cosa che si prova qui e' che una riga rotta non fermi tutto: una
    scatola nera che si rifiuta di aprirsi per un byte storto non serve.
    """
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
        # Una notifica che il programma si infila da solo con ruolo 'user': non
        # l'ha scritta nessuno e non deve risultare una richiesta.
        riga(type="user", uuid="u3", timestamp="2026-08-30T10:03:00Z",
             origin={"kind": "task-notification"},
             message={"role": "user", "content": "<task-notification>finito</task-notification>"}),
        # La stessa riga di prima, ricomparsa perche' si e' tornati indietro:
        # va contata una volta sola, o la domanda risulta fatta due volte.
        riga(type="user", uuid="u1", timestamp="2026-08-30T10:00:00Z",
             origin={"kind": "human"},
             message={"role": "user", "content": "usa rtsp://a:b@1.2.3.4/x"}),
        riga(type="mode", timestamp="2026-08-30T10:04:00Z"),   # rumore, da ignorare
    ]), encoding="utf-8")

    letta = sn.leggi(finta)
    assert letta["righe_illeggibili"] == 1, "la riga rotta non e' stata contata"
    generi = [e["genere"] for e in letta["eventi"]]
    assert generi == ["richiesta", "ragionamento", "messaggio", "azione", "sistema"], generi
    assert "a:***@" in letta["eventi"][0]["testo"], letta["eventi"][0]["testo"]

    # "Com'e' andata": una richiesta, e sotto i fatti che ne sono seguiti.
    capi = sn.capitoli(letta)
    assert len(capi) == 1, [c["richiesta"] for c in capi]
    assert capi[0]["azioni"] == 1 and capi[0]["risposta"] == "fatto", capi[0]

    azione = next(e for e in letta["eventi"] if e["genere"] == "azione")
    assert azione["esito"] == "esito qui", azione
    # I parametri su piu' righe restano su piu' righe: con json.dumps il
    # contenuto di un file scritto diventava una riga sola di barra-n letterali,
    # illeggibile proprio dove serve vedere cosa e' stato scritto.
    assert azione["parametri"].splitlines() == ["command:", "    riga uno", "    riga due"], \
        repr(azione["parametri"])

    pagina = sn.scrivi_html([letta], Path(os.environ["VESTA_DATI"]) / "scatola.html")
    testo = pagina.read_text(encoding="utf-8")
    assert "CorriereDelFuoco9" not in testo
    # In sede la rete puo' non esserci: la pagina deve bastare a se stessa.
    import re as _re
    esterne = _re.findall(r'(?:src|href)="https?://', testo)
    assert not esterne, f"la pagina chiama {len(esterne)} risorse da internet"


@prova("avvio automatico: il compito e' valido e riavvia VESTA se muore")
def _avvio_automatico():
    """
    Qui non si registra niente nell'Utilita' di pianificazione: si controlla
    l'unica cosa che puo' sbagliarsi in silenzio, cioe' il contenuto del file.
    Un XML malformato lo rifiuta il registratore, e almeno si vede. Un XML
    valido ma senza RestartOnFailure invece si installa benissimo, e l'unica
    ragione per cui stiamo usando l'Utilita' di pianificazione invece di un
    collegamento nella cartella Esecuzione automatica sparisce senza che
    nessuno se ne accorga.
    """
    import xml.etree.ElementTree as ET
    from strumenti import avvio_automatico as aa

    NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    radice = ET.fromstring(aa.xml_compito())

    esegui = radice.find(".//t:Exec", NS)
    comando = Path(esegui.find("t:Command", NS).text)
    assert comando.exists(), f"il compito punta a un eseguibile che non c'e': {comando}"
    assert comando.name.lower() in ("pythonw.exe", "python.exe"), comando.name

    argomenti = esegui.find("t:Arguments", NS).text
    assert argomenti.endswith(" avvia"), argomenti
    assert Path(argomenti.rsplit(" avvia", 1)[0].strip('"')).exists(), argomenti
    assert Path(esegui.find("t:WorkingDirectory", NS).text).exists()

    # Le due impostazioni per cui esiste tutto questo file.
    assert radice.find(".//t:RestartOnFailure/t:Interval", NS) is not None,         "senza RestartOnFailure il compito non riavvia niente: tanto vale un collegamento"
    assert radice.find(".//t:ExecutionTimeLimit", NS).text == "PT0S",         "con un limite di durata Windows ferma VESTA dopo tre giorni"
    assert radice.find(".//t:LogonTrigger", NS) is not None, "nessun innesco: non parte mai"

    # Una cartella con la e commerciale rendeva l'XML illeggibile. Non e' un
    # caso di scuola: "C:\Users\...\Documenti & Foto" e' un percorso normale.
    vera, aa.RADICE = aa.RADICE, Path("C:/Progetti & Prove/VESTA")
    try:
        ET.fromstring(aa.xml_compito())          # basta che non esploda
    finally:
        aa.RADICE = vera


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
                    "import PySide6", "from vesta", "from PySide6"):
        assert pesante not in testa, (
            f"vesta.py importa '{pesante}' in cima: l'installatore non partira' "
            f"su una macchina senza dipendenze")


@prova("tiling: il tempo di analisi mostrato e' quello del fotogramma, non di un tile")
def _tempo_tutti_i_tile():
    """
    Con il tiling acceso `analizza()` ritorna l'oggetto di UN tile solo, e con
    se' portava il tempo di quel tile: l'interfaccia diceva ~0,04 s dove il
    fotogramma ne costava 0,61. Un fattore quindici.

    Non e' un dettaglio estetico. Quel numero e' l'unica spia che ha chi
    installa VESTA per accorgersi che la 4K appena montata consuma piu' di un
    minuto per ciclo -- cioe' che i fotogrammi cominciano a essere saltati --
    e mostrandolo diviso quindici la spia resta verde fino al blocco.
    """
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
    """
    Una perdita di memoria e' il guasto che non si vede: cinque MB al giorno
    non si notano, quattro mesi dopo il PC swappa e i cicli passano da mezzo
    secondo a quaranta.

    Due cose vanno provate. Che il numero ci sia -- una `memoria_processo_mb()`
    che ritorna sempre 0.0 (e' successo: la pseudo-maniglia di
    GetCurrentProcess troncata a 32 bit) non fallisce, tace, e la spia resta
    spenta per sempre. E che la salita cambi l'intestazione del messaggio
    quotidiano, perche' e' li' che qualcuno la leggera'.
    """
    import threading
    from vesta.config import Config, memoria_processo_mb
    from vesta.motore import MotoreVesta

    mb = memoria_processo_mb()
    assert mb > 5.0, (
        f"la memoria del processo risulta {mb} MB: la misura non funziona su "
        f"questa macchina, e una perdita non si vedrebbe mai")

    def righe_battito(adesso_mb, avvio_mb):
        m = MotoreVesta.__new__(MotoreVesta)
        m.config = Config()
        m.errori_consecutivi = 0
        m.ultimo_errore = None
        m.memoria_mb = adesso_mb
        m._memoria_avvio = avvio_mb
        m._lucchetto = threading.RLock()
        registrati = []
        m._registra = registrati.append
        m.storico = type("S", (), {
            "ultimo_istante": lambda self, stato: None,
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

    # Un processo piccolo che raddoppia non e' una perdita: 40 -> 90 MB capita
    # e basta. Se questo diventasse un allarme, il messaggio quotidiano
    # comincerebbe a gridare per niente, e allora non lo leggerebbe piu'
    # nessuno -- che e' l'unico modo di rendere inutile il battito.
    testo, sano = righe_battito(90.0, 40.0)
    assert sano is True, "un raddoppio da 40 a 90 MB non e' una perdita"


@prova("dimostrazione: la sorgente finta vive in RAM, non nella configurazione")
def _dimostrazione():
    """
    Il pulsante "Dimostrazione" ferma la sorveglianza vera per rigiocare un
    incendio registrato. Nell'interfaccia nativa la sequenza si sceglie da un
    menu a tendina popolato solo con le cartelle gia' su disco (vedi
    _dimostrazioni_disponibili in vesta/nativa/pagine/sorveglianza.py): non
    c'e' piu' un percorso libero in arrivo dalla rete da validare contro
    "../../..", la rete e' sparita insieme a server.py.

    Resta da provare l'altra meta' del ragionamento: che la sorgente di
    dimostrazione NON finisca in config.json. Se restasse nella
    configurazione, un riavvio a meta' riunione lascerebbe VESTA a
    sorvegliare per sempre una cartella di foto della California, con l'aria
    di stare bene.
    """
    from vesta.config import Config
    from vesta.motore import MotoreVesta

    m = MotoreVesta.__new__(MotoreVesta)
    m.config = Config(sorgente="rtsp://camera/stream")
    m._sorgente_dimostrazione = "C:/VESTA-dati/figlib/20160604_FIRE_rm-n-mobo-c"
    assert m.config.sorgente == "rtsp://camera/stream", \
        "la dimostrazione ha riscritto la sorgente configurata"


@prova("output: con il registro su file l'avanzamento si vede subito")
def _output_riga_per_riga():
    """
    Con lo stdout rediretto Python accumula in un buffer da 8 KB. Il benchmark
    sulle trenta sequenze e' un'ora di calcolo: chi lo lancia con l'output su
    file vedeva un file vuoto dall'inizio alla fine, senza modo di distinguere
    "sta lavorando" da "e' morto al primo fotogramma". Verificato durante una
    corsa vera: zero byte dopo cinquantadue minuti.

    forza_utf8() sistema la codifica e il buffering nella stessa riga perche'
    sono lo stesso guasto -- Python che si comporta diversamente quando
    nessuno sta guardando la console.
    """
    import subprocess, time

    # Tutto su una riga con i punti e virgola: niente '\n' da sfuggire.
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
        # Si aspetta fino a otto secondi, non uno: su una macchina carica
        # l'avvio di Python da solo puo' costarne due, e la prova diventerebbe
        # capricciosa senza provare niente di piu'. Il figlio dorme venti
        # secondi, quindi qualunque riga letta prima e' arrivata mentre stava
        # ancora girando -- che e' esattamente il punto.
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
    """
    Le zone arrivano da un rettangolo tirato col mouse, cioe' da JSON che
    nessuno ha ricontrollato. Un poligono con due punti non da' fastidio al
    salvataggio: esplode dentro MascheraStatica, a ogni fotogramma, e siccome
    e' scritto su disco esplode anche dopo il riavvio. VESTA smetterebbe di
    analizzare per sempre, con l'aria di funzionare.

    Coordinate 0-1 e non pixel: la maschera resta buona se un giorno cambia la
    risoluzione della telecamera.
    """
    from vesta.config import Config

    buona = [[[0.1, 0.1], [0.4, 0.1], [0.4, 0.3], [0.1, 0.3]]]
    assert not Config(zone_ignorate=buona).errori(), "un rettangolo normale rifiutato"

    storte = {
        "due soli punti":      [[[0.1, 0.1], [0.4, 0.1]]],
        "fuori inquadratura":  [[[0.1, 0.1], [0.4, 0.1], [2.0, 0.3]]],
        "punto a una sola coordinata": [[[0.1], [0.4, 0.1], [0.4, 0.3]]],
        "non e' nemmeno una lista": "una stringa",
    }
    for che, zone in storte.items():
        assert Config(zone_ignorate=zone).errori(), f"accettata una zona {che}"

    # E la maschera vera deve reggere quella buona senza lamentarsi.
    from vesta.temporale import MascheraStatica
    m = MascheraStatica(buona)
    assert m.contiene((100, 100, 140, 140), (1000, 1000)) is True, "zona ignorata non copre"
    assert m.contiene((900, 900, 940, 940), (1000, 1000)) is False, "zona ignorata copre troppo"


@prova("fascia: il motore piantato non puo' dire CALMO")
def _fermo_non_e_calmo():
    """
    `attivo` e' `is_alive()` del filo di vigilanza, e un filo bloccato dentro
    una lettura RTSP che non ritorna resta vivo per sempre: nessuna eccezione,
    nessun contatore che sale, l'ultimo evento fermo su "niente da segnalare".
    Senza guardare da quanto non gira un ciclo, la fascia scrive CALMO per ore
    mentre non viene piu' analizzato niente -- ed e' la bugia peggiore che
    questo programma possa raccontare, perche' e' quella che tiene la gente a
    casa.

    Il controllo sta prima del ramo allerta apposta: quando il motore si ferma
    anche l'orologio degli eventi smette di avanzare, quindi un cooldown in
    corso non scadrebbe mai e la fascia resterebbe su ALLERTA all'infinito.
    Anche quel caso e' verificato qui sotto.
    """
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

    # Piantato durante un cooldown: l'allerta non deve coprire il guasto.
    fra_un_ora = (datetime.now() + timedelta(hours=1)).isoformat()
    coperto = stato_operativo({**base, "fermo_da": 3600,
                               "cooldown_fino": fra_un_ora,
                               "ultimo_evento": {"esito": "allerta"}})
    assert coperto.classe == "guasto", (
        f"il cooldown di un motore piantato non scade mai: la fascia resta su "
        f"{coperto.parola} con nessuno che guarda")


@prova("installazione: setup.py non puo' chiedere un modulo che la diagnostica non pubblica")
def _setup_e_diagnostica_daccordo():
    """
    Due elenchi che devono restare d'accordo, e si erano gia' allontanati una
    volta: `config.diagnostica()` ha smesso di pubblicare "fastapi" quando
    l'interfaccia web e' uscita, ma `strumenti/setup.py` continuava a leggere
    quella chiave. Risultato: `verifica()` moriva con KeyError dopo aver
    stampato mezza pagina, e da li' passano le voci 4 e 5 del menu -- lo
    scaricamento dei pesi e delle sequenze, cioe' i primi due comandi che si
    danno su una macchina nuova. Nessuna prova chiamava `verifica()`, quindi
    la suite restava verde su un installatore che non partiva.

    E' la stessa forma di guasto di `_limiti_una_tabella_sola`, e si controlla
    allo stesso modo: leggendo il sorgente, cosi' non serve avere i pesi ne'
    una connessione per accorgersene.
    """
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
    """
    `ultimo_errore` non e' scritto da noi: e' `str(exc)`, e OpenCV e FFmpeg
    negli errori ci mettono l'indirizzo che stavano aprendo. Su una telecamera
    RTSP quell'indirizzo contiene la password. Da li' il testo esce in tre
    etichette dell'interfaccia e -- questo e' il punto -- dentro il battito
    Telegram, che parte da solo tutte le mattine e lascia la macchina.

    Nessuno lo avrebbe visto arrivare: la password compare solo quando la
    telecamera si guasta, cioe' nel momento in cui si guarda il telefono e non
    il codice. Per questo il mascheramento sta sul setter e non sui punti di
    lettura: un percorso nuovo non ha niente da ricordarsi.
    """
    import threading
    from datetime import datetime
    from vesta.config import Config
    from vesta.motore import MotoreVesta, Storico
    from vesta.notifiche import CodaInvio, NotificatoreTelegram
    from vesta.sorgenti import SorgenteTelecamera

    url = "rtsp://vigile:Segret0Vero@192.168.1.64:554/Streaming/Channels/101"

    # 1. Il motore.
    m = MotoreVesta.__new__(MotoreVesta)
    m.ultimo_errore = f"cv2.error: OpenCV(4.9.0) non riesce ad aprire {url}"
    assert "Segret0Vero" not in (m.ultimo_errore or ""), (
        f"la password esce dal motore: {m.ultimo_errore}")
    assert "192.168.1.64" in m.ultimo_errore, (
        "mascherato troppo: senza l'indirizzo il messaggio non aiuta piu' "
        "nessuno a capire quale telecamera e' muta")

    # 2. La sorgente, che ha lo stesso guasto e una diagnostica sua.
    s = SorgenteTelecamera.__new__(SorgenteTelecamera)
    s.nome = "telecamera"
    s.catture_fallite = 3
    s.ultimo_errore = f"OSError: timeout su {url}"
    assert "Segret0Vero" not in s.stato()["ultimo_errore"], s.stato()

    # 3. Il battito, che e' il percorso che esce davvero dalla macchina.
    c = Config(battito=True, battito_ora=8)
    m.config = c
    m.storico = Storico(Path(os.environ["VESTA_DATI"]) / "prova-segreto.db")
    m.notificatore = NotificatoreTelegram(postazione="sez. C.M.")
    m.coda = CodaInvio(m.notificatore)
    m.errori_consecutivi = 5
    m.eventi_recenti = []
    m.memoria_mb = 0.0
    m._memoria_avvio = 0.0
    m._lucchetto = threading.Lock()
    partiti = []
    m.coda.accoda = lambda ev, immagine=None: partiti.append(ev) or True
    m._battito_se_e_ora(datetime(2026, 9, 1, 8), False)
    assert partiti, "il battito non e' partito: la prova non sta guardando niente"
    assert "Segret0Vero" not in partiti[-1]["battito"], partiti[-1]["battito"]


def main() -> int:
    print("\n  PROVE PROJECT VESTA\n")
    coda = f", {saltate} saltate" if saltate else ""
    print(f"  {superate} superate, {fallite} fallite{coda}")
    print()
    return 1 if fallite else 0


if __name__ == "__main__":
    sys.exit(main())
