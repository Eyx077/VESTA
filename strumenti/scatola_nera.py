#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/scatola_nera.py
Il registratore di bordo: tutto quello che e' stato detto e fatto.

    vesta.py scatola                 rigenera la scatola nera
    vesta.py scatola --apri          e la apre nel browser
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


def leggi(percorso: Path) -> Dict[str, Any]:
    """
    Una sessione: i suoi eventi in ordine, gia' mascherati.

    Righe illeggibili si saltano invece di far fallire tutto. Una scatola nera
    che si rifiuta di aprirsi perche' un byte e' storto non serve a niente:
    quello che si puo' leggere si legge.
    """
    eventi: List[Dict[str, Any]] = []
    esiti: Dict[str, str] = {}
    saltate = 0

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

            quando = d.get("timestamp") or ""
            ruolo = messaggio.get("role")
            contenuto = messaggio.get("content")

            if isinstance(contenuto, str):
                eventi.append({"quando": quando, "genere": "messaggio",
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
                    eventi.append({
                        "quando": quando,
                        "genere": "ragionamento" if tipo == "thinking" else "messaggio",
                        "chi": ruolo, "testo": maschera(testo)})
                elif tipo == "tool_use":
                    eventi.append({
                        "quando": quando, "genere": "azione", "chi": "sistema",
                        "id": b.get("id"), "strumento": b.get("name"),
                        "parametri": maschera(_parametri(b.get("input")))})
                elif tipo == "tool_result":
                    esiti[b.get("tool_use_id")] = maschera(_esito(b))

    for e in eventi:
        if e["genere"] == "azione":
            e["esito"] = esiti.get(e.get("id"), "")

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
const conteggio = document.getElementById('conteggio');

function applica(){
  const q = campo.value.trim().toLowerCase();
  let visti = 0;
  for (const el of document.querySelectorAll('[data-genere]')){
    const genere = el.dataset.genere;
    let ok = true;
    if (genere === 'azione' && !spuntaAzioni.checked) ok = false;
    if (genere === 'ragionamento' && !spuntaRagio.checked) ok = false;
    if (ok && q) ok = el.textContent.toLowerCase().includes(q);
    el.hidden = !ok;
    if (ok) visti++;
  }
  // Un'intestazione di giorno senza niente sotto e' rumore: sparisce con loro.
  for (const g of document.querySelectorAll('.giorno')){
    let n = g.nextElementSibling, pieno = false;
    while (n && !n.classList.contains('giorno') && !n.classList.contains('sessione')){
      if (!n.hidden) { pieno = true; break; }
      n = n.nextElementSibling;
    }
    g.hidden = !pieno;
  }
  conteggio.textContent = visti + ' voci mostrate';
}
campo.addEventListener('input', applica);
spuntaAzioni.addEventListener('change', applica);
spuntaRagio.addEventListener('change', applica);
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

    utente = e.get("chi") == "user"
    classe = "utente" if utente else "claude"
    chi = "richiesta" if utente else "Claude"
    return (f'<div class="ev {classe}" data-genere="messaggio">'
            f'<span class="ora">{ora}</span><span class="chi">{chi}</span>'
            f'<div class="testo">{html.escape(e["testo"])}</div></div>')


def scrivi_html(archivio: List[Dict[str, Any]], destinazione: Path) -> Path:
    corpo: List[str] = []
    for s in archivio:
        eventi = s["eventi"]
        messaggi = sum(1 for e in eventi if e["genere"] == "messaggio")
        azioni = sum(1 for e in eventi if e["genere"] == "azione")
        corpo.append(
            f'<div class="sessione"><b>Sessione {html.escape(s["id"][:8])}</b> '
            f'&mdash; dal {html.escape(_quando(s["dal"]))} '
            f'al {html.escape(_quando(s["al"]))} '
            f'&middot; {messaggi} messaggi &middot; {azioni} azioni</div>')
        ultimo = None
        for e in eventi:
            g = _giorno(e["quando"])
            if g != ultimo:
                corpo.append(f'<div class="giorno">{html.escape(g)}</div>')
                ultimo = g
            corpo.append(_blocco_html(e))

    if not corpo:
        corpo.append('<div class="vuoto">Nessuna trascrizione trovata.</div>')

    tot_messaggi = sum(1 for s in archivio for e in s["eventi"] if e["genere"] == "messaggio")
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
  <p><b>Le due tracce.</b> I <i>messaggi</i> sono il registratore delle voci: le
  decisioni. Le <i>azioni</i> sono il registratore dei dati di volo: ogni comando
  con i suoi parametri e il suo esito, per rispondere a "questa cosa e' stata
  provata davvero?". I <i>ragionamenti</i> sono spenti di serie perche' sono
  lunghi; la spunta in alto li accende.</p>
  <p><b>Password e token</b> sono mascherati prima della scrittura. La cartella
  resta comunque fuori da git, come <code>config.json</code>.</p>
  <p><b>Cosa non c'e'.</b> Le schermate e le immagini restituite dai comandi
  compaiono come <code>[immagine]</code>: erano dieci megabyte di dati binari
  travestiti da testo, illeggibili sia qui sia nel JSON. Il testo invece c'e'
  tutto: quello che in questa pagina e' tagliato sta intero in
  <code>scatola-nera.json</code>.</p>
  <p><b>Si rigenera</b> con <code>vesta.py scatola</code>. Non si aggiorna da
  sola: e' una fotografia del momento in cui e' stata fatta.</p>
</footer>
<script>{_SCRIPT}</script>
</body></html>
"""
    destinazione.write_text(pagina, encoding="utf-8")
    return destinazione


# =============================================================================
# COMANDO
# =============================================================================

def genera(senza_esiti: bool = False, apri: bool = False) -> int:
    cartella = cartella_sessioni()
    trovate = sessioni(cartella)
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
    print(f"  Leggo {len(trovate)} sessioni da {cartella}")

    archivio = []
    for f in trovate:
        s = leggi(f)
        if senza_esiti:
            for e in s["eventi"]:
                e.pop("esito", None)
        archivio.append(s)
        messaggi = sum(1 for e in s["eventi"] if e["genere"] == "messaggio")
        azioni = sum(1 for e in s["eventi"] if e["genere"] == "azione")
        avviso = (f"  ({s['righe_illeggibili']} righe illeggibili, saltate)"
                  if s["righe_illeggibili"] else "")
        print(f"    {s['id'][:8]}  {messaggi:5d} messaggi  {azioni:5d} azioni{avviso}")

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
    args = p.parse_args(resto)
    return genera(senza_esiti=args.senza_esiti, apri=args.apri)
