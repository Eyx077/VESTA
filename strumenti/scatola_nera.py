#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/scatola_nera.py
Il registratore di bordo: tutto quello che e' stato detto e fatto.

    vesta.py scatola                 la conversazione in corso
    vesta.py scatola --apri          e la apre nel browser
    vesta.py scatola --tutte         tutte le conversazioni del progetto
    vesta.py scatola --sessione ID   una conversazione precisa
    vesta.py scatola --senza-esiti   solo le decisioni, niente output dei comandi

PERCHE' ESISTE
--------------
Il codice di VESTA dice **cosa** fa. Non dice perche' la soglia del singolo
fotogramma non si alza, perche' l'avvio automatico non e' un collegamento nella
cartella Esecuzione automatica, perche' FLAME e' stato scartato e Pyronear no.
Quelle ragioni stanno nelle conversazioni, e le conversazioni stanno in
`~/.claude/projects/`: una cartella che non e' dentro il progetto, che nessuno
sa di avere, che non viene copiata quando si copia VESTA su un'altra macchina e
che sparisce se si ripulisce lo stato di Claude Code.

Cioe': **il ragionamento dietro ogni scelta e' oggi la parte meno protetta del
progetto.** Questo strumento lo tira dentro la cartella di VESTA, in due file
che si leggono anche fra dieci anni e senza internet.

I DUE REGISTRATORI, COME SUGLI AEREI
------------------------------------
Un aereo di linea non ha una scatola nera: ne ha due, e registrano cose diverse.

  CVR -- il registratore delle voci.  Qui: i messaggi. Cosa e' stato chiesto e
         cosa e' stato risposto. E' la parte corta -- meno di mezzo megabyte su
         diciassette -- ed e' quella che conta.

  FDR -- il registratore dei dati di volo.  Qui: ogni comando eseguito, con i
         suoi parametri e il suo esito. E' la parte grossa, e serve per
         rispondere a "ma questa cosa e' stata provata davvero?".

Tenerli distinti e' il punto: il verbale si legge, i dati si consultano.

E poi c'e' la terza cosa, che sull'aereo non c'e' perche' la scrive la
commissione d'inchiesta dopo: **com'e' andata.** Una cronologia di mille voci
in fila non risponde a "questa cosa e' finita bene?" -- bisogna leggersele
tutte. Per questo la conversazione viene tagliata in capitoli, uno per ogni
cosa chiesta da una persona, e di ognuno si dice cosa e' successo dopo: quante
azioni, quanti comandi falliti, quali file toccati, che numero hanno dato le
prove, che commit ne e' uscito. Quei conti vengono dai fatti registrati, non
dal racconto che ne ho fatto io: e' l'unica parte della scatola nera che non
posso addolcire.

Di serie si registra **la conversazione in corso** e basta, perche' quella e'
la domanda che si fa: questa chat, cosa ti ho detto, cosa hai fatto, com'e'
andata. Le altre restano a un'opzione di distanza (`--tutte`).

COSA NON FINISCE DENTRO
-----------------------
Le trascrizioni contengono quello che si e' scritto durante il lavoro, e li'
dentro possono esserci una password RTSP o un token Telegram copiato per
sbaglio. La scatola nera li maschera prima di scrivere. Non e' una promessa
assoluta -- e' un filtro su quello che in questo progetto puo' davvero
comparire -- e la cartella resta fuori da git per la stessa ragione per cui ci
sta fuori `config.json`.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

RADICE = Path(__file__).resolve().parent.parent
CARTELLA = RADICE / "scatola-nera"

# Quanto di un esito si conserva nella pagina leggibile. Il file JSON tiene
# tutto: qui si taglia perche' un `ls -la` di trecento righe, riportato per
# intero mille volte, rende la pagina illeggibile e pesante senza aggiungere
# niente a quello che si va a cercare.
TAGLIO_ESITO = 1600


# =============================================================================
# DOVE STANNO LE TRASCRIZIONI
# =============================================================================

def cartella_sessioni(progetto: Path = RADICE) -> Path:
    """
    Claude Code tiene le trascrizioni in ~/.claude/projects/<percorso-storpiato>,
    dove lo storpiamento e' "ogni carattere che non e' una lettera o una cifra
    diventa un trattino".  C:\\Users\\Tommaso Pieri\\Desktop\\VESTA diventa
    C--Users-Tommaso-Pieri-Desktop-VESTA.
    """
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(progetto.resolve()))
    return Path.home() / ".claude" / "projects" / slug


def sessioni(cartella: Optional[Path] = None) -> List[Path]:
    """Le trascrizioni, dalla piu' vecchia alla piu' recente."""
    c = cartella or cartella_sessioni()
    if not c.is_dir():
        return []
    return sorted(c.glob("*.jsonl"), key=lambda f: f.stat().st_mtime)


# =============================================================================
# MASCHERATURA
# =============================================================================

# Un token di @BotFather: numero di bot, due punti, trentacinque caratteri.
_TOKEN_TELEGRAM = re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")
# rtsp://utente:password@indirizzo -- la sola forma in cui in questo progetto
# una password puo' comparire in una riga di comando o in un file di config.
_URL_CON_PASSWORD = re.compile(r"(\w+://[^\s:/@]+):([^\s@]+)@")
# "telegram_token": "...", chiave_accesso=..., e simili
_CAMPO_SEGRETO = re.compile(
    r"((?:token|password|chiave_accesso|api_key)[\"']?\s*[:=]\s*[\"']?)([^\"',}\s]{8,})",
    re.IGNORECASE)


def maschera(testo: str) -> str:
    if not testo:
        return testo
    testo = _TOKEN_TELEGRAM.sub("***token-mascherato***", testo)
    testo = _URL_CON_PASSWORD.sub(r"\1:***@", testo)
    return _CAMPO_SEGRETO.sub(r"\1***", testo)


# =============================================================================
# LETTURA
# =============================================================================

def _testo(blocco: Dict[str, Any]) -> str:
    t = blocco.get("type")
    if t == "text":
        return blocco.get("text") or ""
    if t == "thinking":
        return blocco.get("thinking") or ""
    return ""


def _parametri(input_: Any) -> str:
    """
    I parametri di un comando, leggibili.

    Con `json.dumps` il contenuto di un file scritto diventa una riga sola con
    dentro migliaia di `\\n` letterali: proprio dove serve vedere cos'e' stato
    scritto, non si legge niente. Qui ogni parametro e' un blocco, e i valori
    su piu' righe restano su piu' righe.
    """
    if not isinstance(input_, dict):
        return json.dumps(input_, ensure_ascii=False)
    righe = []
    for chiave, valore in input_.items():
        if isinstance(valore, str):
            testo = valore
        else:
            testo = json.dumps(valore, ensure_ascii=False, indent=1)
        if "\n" in testo:
            corpo = "\n".join("    " + r for r in testo.splitlines())
            righe.append(f"{chiave}:\n{corpo}")
        else:
            righe.append(f"{chiave}: {testo}")
    return "\n".join(righe)


def _esito(blocco: Dict[str, Any]) -> str:
    c = blocco.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        pezzi = []
        for b in c:
            if isinstance(b, dict) and b.get("type") == "text":
                pezzi.append(b.get("text") or "")
            elif isinstance(b, dict) and b.get("type") == "image":
                pezzi.append("[immagine]")
        return "\n".join(pezzi)
    return ""


def _genere_utente(record: Dict[str, Any]) -> str:
    """
    Distingue quello che ha scritto una persona da quello che il programma si
    e' infilato da solo nella conversazione con lo stesso ruolo.

    Serve a rispondere a "cosa ti ho detto". In una sessione lunga le righe con
    ruolo `user` sono in larga maggioranza notifiche di lavori finiti, riassunti
    automatici del contesto e comandi barra: contarle tutte come parole
    dell'utente rende la domanda senza risposta. Il criterio non e' il testo --
    che si puo' sempre imitare -- ma il campo che Claude Code scrive in ogni
    riga: `origin.kind == "human"`.
    """
    if (record.get("origin") or {}).get("kind") == "human":
        return "richiesta"
    if record.get("isCompactSummary"):
        return "riassunto"
    return "sistema"


def leggi(percorso: Path) -> Dict[str, Any]:
    """
    Una sessione: i suoi eventi in ordine, gia' mascherati.

    Righe illeggibili si saltano invece di far fallire tutto. Una scatola nera
    che si rifiuta di aprirsi perche' un byte e' storto non serve a niente:
    quello che si puo' leggere si legge.
    """
    eventi: List[Dict[str, Any]] = []
    esiti: Dict[str, Dict[str, Any]] = {}
    saltate = 0
    visti = set()

    with percorso.open(encoding="utf-8", errors="replace") as f:
        for riga in f:
            try:
                d = json.loads(riga)
            except Exception:
                saltate += 1
                continue
            if d.get("type") not in ("user", "assistant"):
                continue
            messaggio = d.get("message")
            if not isinstance(messaggio, dict):
                continue
            # Il file contiene anche i rami abbandonati: quando si torna
            # indietro e si riprova, le stesse righe ricompaiono piu' avanti.
            # Senza questo la stessa domanda risulta fatta due volte.
            uuid = d.get("uuid")
            if uuid:
                if uuid in visti:
                    continue
                visti.add(uuid)

            quando = d.get("timestamp") or ""
            ruolo = messaggio.get("role")
            contenuto = messaggio.get("content")
            genere_u = _genere_utente(d) if ruolo == "user" else "messaggio"

            if isinstance(contenuto, str):
                eventi.append({"quando": quando, "genere": genere_u,
                               "chi": ruolo, "testo": maschera(contenuto)})
                continue
            if not isinstance(contenuto, list):
                continue

            for b in contenuto:
                if not isinstance(b, dict):
                    continue
                tipo = b.get("type")
                if tipo in ("text", "thinking"):
                    testo = _testo(b).strip()
                    if not testo:
                        continue
                    genere = ("ragionamento" if tipo == "thinking"
                              else genere_u if ruolo == "user" else "messaggio")
                    eventi.append({
                        "quando": quando, "genere": genere,
                        "chi": ruolo, "testo": maschera(testo)})
                elif tipo == "tool_use":
                    eventi.append({
                        "quando": quando, "genere": "azione", "chi": "sistema",
                        "id": b.get("id"), "strumento": b.get("name"),
                        "parametri": maschera(_parametri(b.get("input")))})
                elif tipo == "tool_result":
                    esiti[b.get("tool_use_id")] = {
                        "testo": maschera(_esito(b)),
                        "errore": bool(b.get("is_error"))}

    for e in eventi:
        if e["genere"] == "azione":
            r = esiti.get(e.get("id")) or {}
            e["esito"] = r.get("testo", "")
            e["errore"] = r.get("errore", False)

    istanti = [e["quando"] for e in eventi if e["quando"]]
    return {
        "file": percorso.name,
        "id": percorso.stem,
        "dal": min(istanti) if istanti else "",
        "al": max(istanti) if istanti else "",
        "eventi": eventi,
        "righe_illeggibili": saltate,
    }


# =============================================================================
# COM'E' ANDATA
# =============================================================================
#
# La cronologia da sola non risponde a "com'e' andata": sono migliaia di voci
# in fila, e per sapere se una richiesta e' finita bene bisogna leggersele
# tutte. Qui la sessione viene tagliata in capitoli -- uno per ogni cosa
# chiesta da una persona -- e di ognuno si dice cosa e' successo dopo, preso
# dai fatti registrati e non da come l'ho raccontato: quali file sono stati
# toccati, quali comandi sono falliti, che numero hanno dato le prove, quali
# commit sono usciti.

_CHIUSURE_FINTE = ("You've hit your session limit", "No response requested",
                   "[Request interrupted", "Ho raggiunto il mio limite di utilizzo")
_FILE_TOCCATO = re.compile(r"^(?:file_path|notebook_path): (.+)$", re.MULTILINE)
_PROVE = re.compile(r"(\d+) superate, (\d+) fallite")
_COMMIT = re.compile(r"^\[[\w./-]+ ([0-9a-f]{7,})\] (.+)$", re.MULTILINE)


def _riassunto_richiesta(testo: str, quanto: int = 300) -> str:
    testo = " ".join(testo.split())
    return testo if len(testo) <= quanto else testo[:quanto].rstrip() + "..."


def capitoli(sessione: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Un capitolo per ogni richiesta di una persona, con com'e' finita."""
    fette: List[Dict[str, Any]] = []
    corrente: Optional[Dict[str, Any]] = None

    for e in sessione["eventi"]:
        if e["genere"] == "richiesta":
            corrente = {"quando": e["quando"], "richiesta": e["testo"], "dopo": []}
            fette.append(corrente)
        elif corrente is not None:
            corrente["dopo"].append(e)

    capitoli_: List[Dict[str, Any]] = []
    for n, f in enumerate(fette, 1):
        azioni = [e for e in f["dopo"] if e["genere"] == "azione"]
        file_: List[str] = []
        commit: List[str] = []
        prove = None
        for a in azioni:
            for p in _FILE_TOCCATO.findall(a.get("parametri") or ""):
                nome = p.strip()
                if nome not in file_:
                    file_.append(nome)
            esito = a.get("esito") or ""
            if "git commit" in (a.get("parametri") or ""):
                for _, oggetto in _COMMIT.findall(esito):
                    commit.append(oggetto)
            ultima = None
            for m in _PROVE.finditer(esito):
                ultima = (int(m.group(1)), int(m.group(2)))
            if ultima:
                prove = ultima            # vale l'ultima passata, non la prima
        # "Com'e' finita" e' l'ultima cosa che ho detto, ma non una riga messa
        # li' dal programma. Chiusure come "No response requested." o
        # "You've hit your session limit" hanno il mio ruolo e non le ho scritte
        # io: farle passare per la conclusione del lavoro sarebbe falso. La
        # lista e' quella che si e' vista davvero, non una garanzia.
        risposte = [e["testo"] for e in f["dopo"]
                    if e["genere"] == "messaggio" and e.get("chi") == "assistant"]
        piene = [r for r in risposte
                 if len(r) > 60 and not r.startswith(_CHIUSURE_FINTE)]
        risposte = piene or risposte
        istanti = [e["quando"] for e in f["dopo"] if e["quando"]] or [f["quando"]]
        capitoli_.append({
            "n": n,
            "ancora": f"c{n}",
            "quando": f["quando"],
            "fino": max(istanti),
            "richiesta": f["richiesta"],
            "azioni": len(azioni),
            "falliti": sum(1 for a in azioni if a.get("errore")),
            "file": file_,
            "commit": commit,
            "prove": prove,
            "risposta": risposte[-1] if risposte else "",
        })
    return capitoli_


# =============================================================================
# SCRITTURA
# =============================================================================

def _quando(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime(
            "%d/%m/%Y %H:%M")
    except Exception:
        return iso[:16].replace("T", " ")


def _giorno(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime(
            "%d/%m/%Y")
    except Exception:
        return iso[:10]


_STILE = """
:root{
  --sfondo:#f4f5f3; --carta:#fff; --carta-2:#eceee9; --bordo:#d5d8d1;
  --testo:#1b1f1a; --tenue:#5c6357; --voce:#1d5b34; --dati:#7a4a12;
  --mono:'Consolas','DejaVu Sans Mono',monospace;
}
@media (prefers-color-scheme:dark){:root{
  --sfondo:#14161a; --carta:#1c1f24; --carta-2:#23272e; --bordo:#333941;
  --testo:#e6e9e4; --tenue:#98a094; --voce:#7bd39c; --dati:#e0aa6a;
}}
*{box-sizing:border-box}
body{margin:0;background:var(--sfondo);color:var(--testo);
  font:15px/1.6 -apple-system,'Segoe UI',system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--carta);
  border-bottom:1px solid var(--bordo);padding:14px 22px}
h1{margin:0;font-size:17px;letter-spacing:.14em;text-transform:uppercase}
h1 span{color:var(--tenue);letter-spacing:0;text-transform:none;font-weight:400;
  font-size:13px;margin-left:12px}
.barra{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:10px}
input[type=search]{flex:1;min-width:220px;padding:7px 11px;border-radius:6px;
  border:1px solid var(--bordo);background:var(--sfondo);color:var(--testo);font:inherit}
label.filtro{font-size:13px;color:var(--tenue);display:flex;gap:5px;align-items:center}
main{max-width:1000px;margin:0 auto;padding:22px}
.sessione{margin:26px 0 10px;padding:11px 15px;background:var(--carta-2);
  border-radius:8px;font-size:13px;color:var(--tenue)}
.sessione b{color:var(--testo);font-size:15px}
.giorno{margin:22px 0 8px;font-size:12px;letter-spacing:.1em;color:var(--tenue);
  text-transform:uppercase;border-bottom:1px solid var(--bordo);padding-bottom:5px}
.ev{margin:9px 0;padding:11px 15px;background:var(--carta);
  border:1px solid var(--bordo);border-radius:8px;border-left:3px solid var(--bordo)}
.ev.utente{border-left-color:var(--voce);background:var(--carta-2)}
.ev.claude{border-left-color:var(--bordo)}
.ora{font-size:11px;color:var(--tenue);font-family:var(--mono)}
.chi{font-size:11px;letter-spacing:.09em;text-transform:uppercase;color:var(--tenue);
  margin-left:9px}
.ev.utente .chi{color:var(--voce)}
.testo{white-space:pre-wrap;overflow-wrap:break-word;margin-top:5px}
details.azione{margin:5px 0;padding:6px 13px;background:var(--carta);
  border:1px solid var(--bordo);border-left:3px solid var(--dati);border-radius:6px}
details.azione summary{cursor:pointer;font-family:var(--mono);font-size:12.5px;
  color:var(--tenue)}
details.azione summary b{color:var(--dati);font-weight:600}
details.ragionamento{margin:5px 0;padding:6px 13px;background:transparent;
  border:1px dashed var(--bordo);border-radius:6px}
details.ragionamento summary{cursor:pointer;font-size:12px;color:var(--tenue)}
details.servizio{margin:5px 0;padding:6px 13px;background:transparent;
  border:1px dotted var(--bordo);border-radius:6px;opacity:.75}
details.servizio summary{cursor:pointer;font-size:12px;color:var(--tenue)}
.riepilogo{display:flex;flex-direction:column;gap:10px;margin:10px 0 6px}
.capitolo{padding:13px 16px;background:var(--carta);border:1px solid var(--bordo);
  border-left:3px solid var(--voce);border-radius:8px}
.cap-testa{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.salta{font-size:11.5px;color:var(--tenue);text-decoration:none;white-space:nowrap}
.salta:hover{color:var(--voce);text-decoration:underline}
.chiesto{margin:6px 0 9px;font-size:15.5px;line-height:1.5}
.segni{display:flex;flex-wrap:wrap;gap:6px}
.segno{font-size:11.5px;font-family:var(--mono);padding:2px 8px;border-radius:20px;
  background:var(--carta-2);color:var(--tenue);border:1px solid var(--bordo)}
.segno.bene{color:var(--voce);border-color:var(--voce)}
.segno.male{color:#b3261e;border-color:#b3261e}
@media (prefers-color-scheme:dark){.segno.male{color:#ff8a80;border-color:#ff8a80}}
.dettaglio{margin-top:7px;font-size:13px;color:var(--tenue);line-height:1.55}
.dettaglio b{color:var(--testo);font-weight:600;letter-spacing:.04em;
  text-transform:uppercase;font-size:11px;margin-right:6px}
pre{white-space:pre-wrap;overflow-wrap:break-word;font-family:var(--mono);
  font-size:12.5px;background:var(--carta-2);padding:9px 11px;border-radius:5px;
  margin:7px 0;max-height:400px;overflow:auto}
.vuoto{padding:40px;text-align:center;color:var(--tenue)}
footer{max-width:1000px;margin:0 auto;padding:26px 22px 50px;color:var(--tenue);
  font-size:12.5px;line-height:1.7;border-top:1px solid var(--bordo)}
"""

_SCRIPT = """
const campo = document.getElementById('cerca');
const spuntaAzioni = document.getElementById('f-azioni');
const spuntaRagio = document.getElementById('f-ragionamento');
const spuntaServizio = document.getElementById('f-servizio');
const conteggio = document.getElementById('conteggio');

function applica(){
  const q = campo.value.trim().toLowerCase();
  let visti = 0;
  for (const el of document.querySelectorAll('[data-genere]')){
    const genere = el.dataset.genere;
    let ok = true;
    if (genere === 'azione' && !spuntaAzioni.checked) ok = false;
    if (genere === 'ragionamento' && !spuntaRagio.checked) ok = false;
    if (genere === 'servizio' && !spuntaServizio.checked) ok = false;
    if (ok && q) ok = el.textContent.toLowerCase().includes(q);
    el.hidden = !ok;
    if (ok) visti++;
  }
  // Un'intestazione di giorno senza niente sotto e' rumore: sparisce con loro.
  // Le due intestazioni di sezione (.sezione) racchiudono contenuto avvolto
  // in un div (.riepilogo) o punteggiato di sotto-intestazioni per data: per
  // loro si guarda dentro ogni fratello, senza fermarsi al primo giorno per
  // data incontrato. Le intestazioni per data restano invece limitate al
  // proprio giorno.
  for (const g of document.querySelectorAll('.giorno')){
    const sezione = g.classList.contains('sezione');
    let n = g.nextElementSibling, pieno = false;
    while (n){
      if (n.classList.contains('sessione')) break;
      if (sezione ? n.classList.contains('sezione') : n.classList.contains('giorno')) break;
      if ((n.matches('[data-genere]') && !n.hidden) ||
          (n.querySelector && n.querySelector('[data-genere]:not([hidden])'))) {
        pieno = true; break;
      }
      n = n.nextElementSibling;
    }
    g.hidden = !pieno;
  }
  conteggio.textContent = visti + ' voci mostrate';
}
campo.addEventListener('input', applica);
spuntaAzioni.addEventListener('change', applica);
spuntaRagio.addEventListener('change', applica);
spuntaServizio.addEventListener('change', applica);
applica();
"""


def _taglia(testo: Optional[str]) -> str:
    """Nella pagina si taglia; nel JSON no. Il taglio si dichiara, non si nasconde."""
    testo = testo or ""
    if len(testo) <= TAGLIO_ESITO:
        return testo
    resto = len(testo) - TAGLIO_ESITO
    return (testo[:TAGLIO_ESITO] +
            f"\n\n[... altri {resto} caratteri, per intero in scatola-nera.json]")


def _blocco_html(e: Dict[str, Any]) -> str:
    genere = e["genere"]
    ora = html.escape(_quando(e["quando"]))

    if genere == "azione":
        parti = [f'<details class="azione" data-genere="azione">',
                 f'<summary><b>{html.escape(str(e.get("strumento")))}</b> '
                 f'&middot; {ora}</summary>',
                 f'<pre>{html.escape(_taglia(e.get("parametri")))}</pre>']
        esito = _taglia(e.get("esito"))
        if esito:
            parti.append(f'<pre>{html.escape(esito)}</pre>')
        parti.append("</details>")
        return "".join(parti)

    if genere == "ragionamento":
        return (f'<details class="ragionamento" data-genere="ragionamento">'
                f'<summary>ragionamento &middot; {ora}</summary>'
                f'<div class="testo">{html.escape(e["testo"])}</div></details>')

    if genere in ("sistema", "riassunto"):
        etichetta = ("riassunto automatico del contesto" if genere == "riassunto"
                     else "voce di servizio")
        return (f'<details class="servizio" data-genere="servizio">'
                f'<summary>{etichetta} &middot; {ora}</summary>'
                f'<div class="testo">{html.escape(_taglia(e["testo"]))}</div></details>')

    if genere == "richiesta":
        ancora = f' id="{html.escape(e["ancora"])}"' if e.get("ancora") else ""
        return (f'<div class="ev utente" data-genere="messaggio"{ancora}>'
                f'<span class="ora">{ora}</span><span class="chi">Tommaso</span>'
                f'<div class="testo">{html.escape(e["testo"])}</div></div>')

    return (f'<div class="ev claude" data-genere="messaggio">'
            f'<span class="ora">{ora}</span><span class="chi">Claude</span>'
            f'<div class="testo">{html.escape(e["testo"])}</div></div>')


def _durata(dal: str, al: str) -> str:
    try:
        a = datetime.fromisoformat(dal.replace("Z", "+00:00"))
        b = datetime.fromisoformat(al.replace("Z", "+00:00"))
    except Exception:
        return ""
    minuti = int((b - a).total_seconds() // 60)
    if minuti < 60:
        return f"{minuti} min"
    return f"{minuti // 60}h {minuti % 60:02d}m"


def _plurale(n: int, uno: str, molti: str) -> str:
    return f"{n} {uno if n == 1 else molti}"


def _capitolo_html(c: Dict[str, Any]) -> str:
    segni = [f'<span class="segno">{_plurale(c["azioni"], "azione", "azioni")}</span>']
    if c["falliti"]:
        segni.append(f'<span class="segno male">'
                     f'{_plurale(c["falliti"], "comando fallito", "comandi falliti")}</span>')
    if c["file"]:
        segni.append(f'<span class="segno">'
                     f'{_plurale(len(c["file"]), "file toccato", "file toccati")}</span>')
    if c["prove"]:
        superate, fallite = c["prove"]
        classe = "male" if fallite else "bene"
        segni.append(f'<span class="segno {classe}">prove {superate}/{superate + fallite}'
                     f'</span>')
    for oggetto in c["commit"]:
        segni.append(f'<span class="segno bene">commit</span>')
        break
    durata = _durata(c["quando"], c["fino"])
    if durata:
        # E' tempo trascorso, non tempo lavorato: dentro ci sono anche le pause
        # e le notti. Detto qui, invece di lasciarlo credere.
        segni.append(f'<span class="segno" title="tempo trascorso fra la richiesta '
                     f'e l\'ultima azione, pause comprese">{durata}</span>')

    parti = [f'<div class="capitolo" data-genere="capitolo">',
             f'<div class="cap-testa"><span class="ora">{html.escape(_quando(c["quando"]))}'
             f'</span> <a class="salta" href="#{c["ancora"]}">vai al punto</a></div>',
             f'<div class="chiesto">{html.escape(_riassunto_richiesta(c["richiesta"], 600))}'
             f'</div>',
             f'<div class="segni">{"".join(segni)}</div>']
    if c["file"]:
        elenco = ", ".join(html.escape(Path(f).name) for f in c["file"][:12])
        se_altri = f" e altri {len(c['file']) - 12}" if len(c["file"]) > 12 else ""
        parti.append(f'<div class="dettaglio"><b>file</b> {elenco}{se_altri}</div>')
    for oggetto in c["commit"]:
        parti.append(f'<div class="dettaglio"><b>commit</b> '
                     f'{html.escape(oggetto)}</div>')
    if c["risposta"]:
        parti.append(f'<div class="dettaglio"><b>com\'e\' finita</b> '
                     f'{html.escape(_riassunto_richiesta(c["risposta"], 400))}</div>')
    parti.append("</div>")
    return "".join(parti)


def scrivi_html(archivio: List[Dict[str, Any]], destinazione: Path) -> Path:
    corpo: List[str] = []
    for s in archivio:
        eventi = s["eventi"]
        capi = capitoli(s)
        # L'ancora lega il capitolo al punto esatto della cronologia.
        indice = 0
        for e in eventi:
            if e["genere"] == "richiesta":
                indice += 1
                e["ancora"] = f"c{indice}"

        richieste = sum(1 for e in eventi if e["genere"] == "richiesta")
        azioni = sum(1 for e in eventi if e["genere"] == "azione")
        corpo.append(
            f'<div class="sessione"><b>Sessione {html.escape(s["id"][:8])}</b> '
            f'&mdash; dal {html.escape(_quando(s["dal"]))} '
            f'al {html.escape(_quando(s["al"]))} '
            f'&middot; {richieste} richieste &middot; {azioni} azioni</div>')

        if capi:
            corpo.append('<div class="giorno sezione">Come e\' andata</div>')
            corpo.append('<div class="riepilogo">')
            corpo.extend(_capitolo_html(c) for c in capi)
            corpo.append('</div>')
            corpo.append('<div class="giorno sezione">La cronologia, per intero</div>')

        ultimo = None
        for e in eventi:
            g = _giorno(e["quando"])
            if g != ultimo:
                corpo.append(f'<div class="giorno">{html.escape(g)}</div>')
                ultimo = g
            corpo.append(_blocco_html(e))

    if not corpo:
        corpo.append('<div class="vuoto">Nessuna trascrizione trovata.</div>')

    tot_messaggi = sum(1 for s in archivio for e in s["eventi"]
                       if e["genere"] in ("messaggio", "richiesta"))
    tot_azioni = sum(1 for s in archivio for e in s["eventi"] if e["genere"] == "azione")

    pagina = f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Scatola Nera -- Project VESTA</title>
<style>{_STILE}</style></head><body>
<header>
  <h1>Scatola Nera<span>Project VESTA &middot; {len(archivio)} sessioni &middot;
  {tot_messaggi} messaggi &middot; {tot_azioni} azioni &middot;
  generata il {datetime.now():%d/%m/%Y %H:%M}</span></h1>
  <div class="barra">
    <input type="search" id="cerca" placeholder="cerca in tutto: una parola, un comando, un errore">
    <label class="filtro"><input type="checkbox" id="f-azioni" checked> azioni</label>
    <label class="filtro"><input type="checkbox" id="f-ragionamento"> ragionamenti</label>
    <label class="filtro"><input type="checkbox" id="f-servizio"> voci di servizio</label>
    <span class="filtro" id="conteggio"></span>
  </div>
</header>
<main>
{chr(10).join(corpo)}
</main>
<footer>
  <p><b>Che cos'e'.</b> Il registratore di bordo di VESTA: tutto quello che e'
  stato chiesto, risposto ed eseguito mentre il progetto veniva costruito. Il
  codice dice cosa fa VESTA; questo dice <b>perche' e' fatta cosi'</b>.</p>
  <p><b>Come e' andata.</b> In cima, un riquadro per ogni cosa chiesta da una
  persona: quante azioni sono seguite, quanti comandi sono falliti, quali file
  sono stati toccati, che numero hanno dato le prove, se ne e' uscito un commit.
  Quei conti sono presi <b>dai fatti registrati</b>, non da come li ho
  raccontati io: se una cosa e' fallita, li' si vede lo stesso. Il tempo indicato
  e' quello trascorso, pause comprese, non quello lavorato.</p>
  <p><b>Le due tracce.</b> I <i>messaggi</i> sono il registratore delle voci: le
  decisioni. Le <i>azioni</i> sono il registratore dei dati di volo: ogni comando
  con i suoi parametri e il suo esito, per rispondere a "questa cosa e' stata
  provata davvero?". I <i>ragionamenti</i> sono spenti di serie perche' sono
  lunghi; la spunta in alto li accende. Le <i>voci di servizio</i> sono quello
  che il programma si e' infilato da solo nella conversazione &mdash; notifiche,
  riassunti automatici, comandi barra &mdash; tenute da parte perche' non le ha
  scritte nessuno.</p>
  <p><b>Password e token</b> sono mascherati prima della scrittura. La cartella
  resta comunque fuori da git, come <code>config.json</code>.</p>
  <p><b>Cosa non c'e'.</b> Le schermate e le immagini restituite dai comandi
  compaiono come <code>[immagine]</code>: erano dieci megabyte di dati binari
  travestiti da testo, illeggibili sia qui sia nel JSON. Il testo invece c'e'
  tutto: quello che in questa pagina e' tagliato sta intero in
  <code>scatola-nera.json</code>.</p>
  <p><b>Si rigenera</b> con <code>vesta.py scatola</code>, che registra la
  conversazione in corso. Per rivedere anche quelle vecchie:
  <code>vesta.py scatola --tutte</code>. Non si aggiorna da sola: e' una
  fotografia del momento in cui e' stata fatta.</p>
</footer>
<script>{_SCRIPT}</script>
</body></html>
"""
    destinazione.write_text(pagina, encoding="utf-8")
    return destinazione


# =============================================================================
# COMANDO
# =============================================================================

def _scegli(trovate: List[Path], tutte: bool, quale: Optional[str]) -> List[Path]:
    """
    Di serie: **solo la conversazione in corso**, che e' quella l'ultima toccata.

    E' la domanda che si fa davvero -- "questa chat: cosa ti ho detto, cosa hai
    fatto, com'e' andata" -- e mettere in fila anche le sessioni di settimane
    fa la annega. Le altre restano a un'opzione di distanza.
    """
    if tutte:
        return trovate
    if quale:
        scelte = [f for f in trovate if f.stem.startswith(quale)]
        return scelte or []
    return trovate[-1:]


def genera(senza_esiti: bool = False, apri: bool = False,
           tutte: bool = False, quale: Optional[str] = None) -> int:
    cartella = cartella_sessioni()
    trovate = _scegli(sessioni(cartella), tutte, quale)
    if not trovate and quale:
        print()
        print(f"  Nessuna sessione che cominci per '{quale}'.")
        print(f"  Cercavo in: {cartella}")
        print()
        return 1
    if not trovate:
        print()
        print("  Nessuna trascrizione da registrare.")
        print()
        print(f"  Cercavo in: {cartella}")
        print("  E' la cartella dove Claude Code tiene le conversazioni di questo")
        print("  progetto. Se hai lavorato da un'altra cartella, la scatola nera")
        print("  di quel lavoro sta li', non qui.")
        print()
        return 1

    CARTELLA.mkdir(parents=True, exist_ok=True)
    print()
    quali = "tutte le sessioni" if tutte else "la conversazione in corso"
    print(f"  Leggo {quali} ({len(trovate)}) da {cartella}")

    archivio = []
    for f in trovate:
        s = leggi(f)
        s["capitoli"] = capitoli(s)
        if senza_esiti:
            for e in s["eventi"]:
                e.pop("esito", None)
        archivio.append(s)
        richieste = sum(1 for e in s["eventi"] if e["genere"] == "richiesta")
        azioni = sum(1 for e in s["eventi"] if e["genere"] == "azione")
        avviso = (f"  ({s['righe_illeggibili']} righe illeggibili, saltate)"
                  if s["righe_illeggibili"] else "")
        print(f"    {s['id'][:8]}  {richieste:4d} richieste  {azioni:5d} azioni{avviso}")

    pagina = scrivi_html(archivio, CARTELLA / "scatola-nera.html")
    dati = CARTELLA / "scatola-nera.json"
    dati.write_text(json.dumps(archivio, ensure_ascii=False, indent=1), encoding="utf-8")

    print()
    print("  Scatola nera scritta.")
    print()
    print(f"    da leggere    {pagina}  ({pagina.stat().st_size / 1_048_576:.1f} MB)")
    print(f"    da consultare {dati}  ({dati.stat().st_size / 1_048_576:.1f} MB)")
    print()
    print("  Sta dentro la cartella di VESTA: chi copia la cartella si porta")
    print("  dietro anche il perche' di ogni scelta, non solo il codice.")
    print()

    if apri:
        webbrowser.open(pagina.as_uri())
    return 0


def main(resto: list) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py scatola",
        description="Il registratore di bordo: messaggi, comandi ed esiti")
    p.add_argument("--apri", action="store_true", help="aprila nel browser")
    p.add_argument("--senza-esiti", action="store_true",
                   help="solo decisioni e comandi, senza l'output: molto piu' leggera")
    p.add_argument("--tutte", action="store_true",
                   help="tutte le conversazioni del progetto, non solo quella in corso")
    p.add_argument("--sessione", metavar="ID",
                   help="una conversazione precisa (bastano le prime lettere del suo id)")
    args = p.parse_args(resto)
    return genera(senza_esiti=args.senza_esiti, apri=args.apri,
                  tutte=args.tutte, quale=args.sessione)
