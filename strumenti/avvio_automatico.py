#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from vesta import percorsi

NOME_COMPITO = "VESTA"


def _eseguibile_senza_console() -> Path:
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else python


def comando_compito() -> "tuple[Path, str, Path]":
    # congelata sys.executable E' VESTA.exe: cercargli accanto un pythonw.exe
    # e passargli vesta.py produrrebbe un compito che non parte, e il guasto si
    # scopre al primo blackout, cioe' quando serve
    if percorsi.congelato():
        eseguibile = Path(sys.executable).resolve()
        return eseguibile, "avvia", eseguibile.parent
    return _eseguibile_senza_console(), f'"{RADICE / "vesta.py"}" avvia', RADICE


def _utente() -> str:
    dominio = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    nome = os.environ.get("USERNAME", "")
    return f"{dominio}\\{nome}" if dominio else nome


def xml_compito() -> str:
    eseguibile, argomenti, cartella_lavoro = comando_compito()

    utente = escape(_utente())
    argomenti = escape(argomenti)
    comando = escape(str(eseguibile))
    cartella = escape(str(cartella_lavoro))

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


def _schtasks(*argomenti: str) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *argomenti], capture_output=True,
                          text=True, encoding="cp850", errors="replace")


def installa() -> int:
    # XML in UTF-16 con BOM: schtasks rifiuta l'UTF-8 lamentandosi d'altro
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False,
                                     encoding="utf-16") as f:
        f.write(xml_compito())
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
    print("    finestra   si apre da sola, come un avvio a mano")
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
        return installa()
    if args.rimuovi:
        return rimuovi()
    return stato()
