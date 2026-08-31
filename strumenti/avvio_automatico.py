#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Project VESTA -- strumenti/avvio_automatico.py
Fa ripartire VESTA da sola, senza che nessuno debba ricordarsene.

    vesta.py avvio                  dice se e' installato e cosa fa
    vesta.py avvio --installa       lo installa per l'utente di adesso
    vesta.py avvio --rimuovi        lo toglie

PERCHE' NON BASTA LA CARTELLA "ESECUZIONE AUTOMATICA"
-----------------------------------------------------
Il modo classico -- un collegamento in shell:startup -- avvia il programma una
volta e poi se ne disinteressa. Per un sistema di vigilanza non basta: se il
processo muore alle tre di notte, nessuno se ne accorge fino alla volta
successiva che qualcuno passa dalla sede, e nel frattempo il monitor mostra una
pagina che non risponde. E' esattamente il modo in cui questi impianti smettono
di funzionare senza che nessuno lo sappia.

L'Utilita' di pianificazione sa fare la cosa che serve: **riprovare**. Il
compito qui sotto ha RestartOnFailure -- ogni minuto, fino a 999 volte -- e
nessun limite di durata. Dopo un blackout, al rientro della corrente e al primo
accesso, VESTA torna su da sola; se crolla, ci riprova da sola.

PERCHE' ALL'ACCESSO E NON ALL'ACCENSIONE
----------------------------------------
Un compito "all'avvio del sistema" gira come SYSTEM, senza sessione grafica:
l'interfaccia non si vedrebbe su nessun monitor, e per registrarlo servono i
diritti di amministratore. All'accesso invece gira come l'utente, vede lo
schermo, e si installa senza chiedere niente a nessuno. Il PC della sede va
lasciato con l'accesso automatico: e' un requisito, ed e' scritto nella Guida.

PERCHE' pythonw E NON python
----------------------------
python.exe si porta dietro una finestra nera del terminale che l'utente prima o
poi chiude "perche' era aperta", spegnendo la vigilanza. pythonw non ne ha una.
Non si perde niente: il registro va comunque nel file di log, che e' il posto
dove lo si va a cercare davvero.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

RADICE = Path(__file__).resolve().parent.parent
NOME_COMPITO = "VESTA"


# =============================================================================
# IL COMPITO
# =============================================================================

def _eseguibile_senza_console() -> Path:
    """
    pythonw.exe accanto al python in uso. Se non c'e' (installazioni ridotte,
    ambienti virtuali strani) si ripiega su quello che c'e': meglio una
    finestra nera che nessuna vigilanza.
    """
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else python


def _utente() -> str:
    dominio = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    nome = os.environ.get("USERNAME", "")
    return f"{dominio}\\{nome}" if dominio else nome


def xml_compito(senza_interfaccia: bool = False) -> str:
    """
    L'XML del compito. Si passa da qui e non dagli argomenti di `schtasks`
    perche' dalla riga di comando non si possono impostare ne' il riavvio
    automatico ne' la durata illimitata, che sono le due sole ragioni per cui
    stiamo usando l'Utilita' di pianificazione invece di un collegamento.

    L'ordine degli elementi dentro <Settings> non e' a piacere: e' quello dello
    schema, e se si sbaglia il registratore rifiuta il file senza spiegare.
    """
    argomenti = f'"{RADICE / "vesta.py"}" avvia'
    if senza_interfaccia:
        argomenti += " --niente-browser"

    # Percorsi e nome utente finiscono dentro l'XML: se contengono & o < il file
    # diventa illeggibile e schtasks lo rifiuta parlando d'altro. Non e' un caso
    # di scuola -- basta una cartella "Documenti & Foto" o un dominio con la e
    # commerciale, cioe' una macchina che non e' questa.
    utente = escape(_utente())
    argomenti = escape(argomenti)
    comando = escape(str(_eseguibile_senza_console()))
    cartella = escape(str(RADICE))

    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Project VESTA -- rilevamento precoce di incendi boschivi. Riparte da sola dopo un riavvio o un blackout.</Description>
    <URI>\\{NOME_COMPITO}</URI>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{utente}</UserId>
      <Delay>PT30S</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{utente}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>999</Count>
    </RestartOnFailure>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>6</Priority>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{comando}</Command>
      <Arguments>{argomenti}</Arguments>
      <WorkingDirectory>{cartella}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


# =============================================================================
# COMANDI
# =============================================================================

def _schtasks(*argomenti: str) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *argomenti], capture_output=True,
                          text=True, encoding="cp850", errors="replace")


def installa(senza_interfaccia: bool = False) -> int:
    # L'XML deve essere UTF-16 con il segno d'ordine: schtasks rifiuta l'UTF-8
    # con un messaggio che parla di file non valido e non dice perche'.
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False,
                                     encoding="utf-16") as f:
        f.write(xml_compito(senza_interfaccia))
        percorso = f.name
    try:
        esito = _schtasks("/create", "/tn", NOME_COMPITO, "/xml", percorso, "/f")
    finally:
        os.unlink(percorso)

    if esito.returncode != 0:
        print()
        print("  [!] Non sono riuscito a installare l'avvio automatico.")
        print(f"      {(esito.stderr or esito.stdout).strip()}")
        print()
        return 1

    print()
    print(f"  Avvio automatico installato (compito '{NOME_COMPITO}').")
    print()
    print(f"    parte      trenta secondi dopo l'accesso di {_utente()}")
    print("    riprova    ogni minuto se il processo muore, fino a 999 volte")
    print("    finestra   nessuna: il registro va nel file di log")
    print()
    print("  Perche' funzioni davvero, il PC della sede deve fare l'accesso da")
    print("  solo dopo un blackout: senza, il compito aspetta che qualcuno")
    print("  digiti la password, e nel frattempo nessuno sorveglia niente.")
    print()
    print("  Per toglierlo:  vesta.py avvio --rimuovi")
    print()
    return 0


def rimuovi() -> int:
    esito = _schtasks("/delete", "/tn", NOME_COMPITO, "/f")
    if esito.returncode != 0:
        testo = (esito.stderr or esito.stdout).strip()
        print()
        print(f"  Non c'era niente da togliere, oppure: {testo}")
        print()
        return 1
    print(f"\n  Avvio automatico rimosso. VESTA ora parte solo a mano.\n")
    return 0


def stato() -> int:
    esito = _schtasks("/query", "/tn", NOME_COMPITO, "/v", "/fo", "list")
    print()
    if esito.returncode != 0:
        print("  Avvio automatico: NON installato.")
        print()
        print("  VESTA riparte solo se qualcuno la riavvia a mano. Dopo un")
        print("  blackout notturno vuol dire una mattina senza sorveglianza.")
        print()
        print("  Si installa con:  vesta.py avvio --installa")
        print()
        return 1

    # Di tutto quello che stampa schtasks interessano quattro righe: che sia
    # acceso, cosa esegue, e com'e' finita l'ultima volta. I nomi delle
    # etichette dipendono dalla lingua di Windows, quindi si confrontano
    # prefissi corti e senza accenti: "Attivit" prende sia "Attivita' da
    # eseguire" sia la variante accentata, senza dipendere da come e' andata
    # la decodifica della codepage.
    interessanti = ("Stato:", "Status:",
                    "Attivit", "Task To Run:",
                    "Ultima esecuzione:", "Last Run Time:",
                    "Ultimo esito:", "Last Result:")
    print(f"  Avvio automatico: installato (compito '{NOME_COMPITO}').")
    print()
    for riga in esito.stdout.splitlines():
        if any(riga.strip().startswith(p) for p in interessanti):
            print(f"    {riga.strip()}")
    print()
    print("  Per toglierlo:  vesta.py avvio --rimuovi")
    print()
    return 0


def main(resto: list) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py avvio",
        description="Fa ripartire VESTA da sola dopo un riavvio o un blackout")
    p.add_argument("--installa", action="store_true")
    p.add_argument("--rimuovi", action="store_true")
    p.add_argument("--senza-interfaccia", action="store_true",
                   help="per un PC senza monitor: non apre il browser all'avvio")
    args = p.parse_args(resto)

    if os.name != "nt":
        print()
        print("  L'avvio automatico qui dentro e' scritto per Windows, che e' il")
        print("  sistema del PC in sede. Su Linux si fa con un servizio systemd.")
        print()
        return 1

    if args.installa and args.rimuovi:
        print("\n  --installa e --rimuovi insieme non vogliono dire niente.\n")
        return 2
    if args.installa:
        return installa(args.senza_interfaccia)
    if args.rimuovi:
        return rimuovi()
    return stato()
