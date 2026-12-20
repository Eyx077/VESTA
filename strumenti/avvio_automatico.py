# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from vesta import percorsi

NOME_ATTIVITA = "VESTA"


def _eseguibile_senza_console() -> Path:
    python = Path(sys.executable)
    pythonw = python.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else python


def comando_attivita() -> "tuple[Path, str, Path]":
    # nell'eseguibile sys.executable È VESTA.exe: cercargli accanto un pythonw.exe
    # e passargli vesta.py produrrebbe un'attivita' pianificata che non parte, e
    # il guasto si scopre al primo blackout, cioè quando serve
    if percorsi.compilato():
        eseguibile = Path(sys.executable).resolve()
        return eseguibile, "avvia", eseguibile.parent
    return _eseguibile_senza_console(), f'"{RADICE / "vesta.py"}" avvia', RADICE


def _utente() -> str:
    dominio = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    nome = os.environ.get("USERNAME", "")
    return f"{dominio}\\{nome}" if dominio else nome


def xml_attivita() -> str:
    eseguibile, argomenti, cartella_lavoro = comando_attivita()

    utente = escape(_utente())
    argomenti = escape(argomenti)
    comando = escape(str(eseguibile))
    cartella = escape(str(cartella_lavoro))

    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>VESTA: rilevamento precoce di incendi boschivi. Avvia VESTA all'accesso a Windows e la riavvia se si chiude.</Description>
    <URI>\\{NOME_ATTIVITA}</URI>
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


def installa_attivita() -> Optional[str]:
    # XML in UTF-16 con BOM: schtasks rifiuta l'UTF-8 lamentandosi d'altro
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False,
                                     encoding="utf-16") as f:
        f.write(xml_attivita())
        percorso = f.name
    try:
        esito = _schtasks("/create", "/tn", NOME_ATTIVITA, "/xml", percorso, "/f")
    finally:
        os.unlink(percorso)
    if esito.returncode != 0:
        return (esito.stderr or esito.stdout).strip() or f"schtasks: codice {esito.returncode}"
    return None


def rimuovi_attivita() -> Optional[str]:
    esito = _schtasks("/delete", "/tn", NOME_ATTIVITA, "/f")
    if esito.returncode != 0:
        return (esito.stderr or esito.stdout).strip() or f"schtasks: codice {esito.returncode}"
    return None


# "altra copia": l'attività esiste ma avvia un'altra VESTA, per esempio una
# cartella spostata o una copia di sviluppo, e al prossimo accesso partirebbe quella
def stato_attivita() -> str:
    esito = _schtasks("/query", "/tn", NOME_ATTIVITA, "/xml")
    if esito.returncode != 0:
        return "assente"
    eseguibile = escape(str(comando_attivita()[0])).lower()
    return "attiva" if eseguibile in (esito.stdout or "").lower() else "altra copia"


def installa() -> int:
    errore = installa_attivita()
    if errore:
        print()
        print("  [!] Impossibile installare l'avvio automatico.")
        print(f"      {errore}")
        print()
        return 1

    print()
    print(f"  Avvio automatico installato (attività pianificata '{NOME_ATTIVITA}').")
    print()
    print(f"    avvio        30 secondi dopo l'accesso di {_utente()}")
    print("    riavvio      ogni minuto se il processo si chiude, fino a 999 volte")
    print("    finestra     visibile, come in un avvio manuale")
    print()
    _stampa_accesso_automatico()
    print("  Per rimuoverlo:  vesta.py avvio-automatico --rimuovi")
    print()
    return 0


def _stampa_accesso_automatico() -> None:
    from vesta.accesso_automatico import stato_corrente
    stato = stato_corrente()
    if stato is not None and stato.funziona:
        print(f"  Accesso automatico a Windows: attivo per {stato.utente_configurato}.")
        print("  Dopo un'interruzione di corrente VESTA riparte senza nessuno presente.")
    else:
        print("  Accesso automatico a Windows: NON pronto. Dopo un'interruzione di")
        print("  corrente Windows si ferma alla password e la sorveglianza resta ferma.")
        for problema in (stato.problemi if stato else []):
            print(f"    - {problema}")
        print("  Per configurarlo:  vesta.py accesso-automatico --configura")
    print()


def rimuovi() -> int:
    errore = rimuovi_attivita()
    if errore:
        print()
        print(f"  Nessuna attività pianificata da rimuovere: {errore}")
        print()
        return 1
    print(f"\n  Avvio automatico rimosso: VESTA va avviata manualmente.\n")
    return 0


def mostra_stato() -> int:
    esito = _schtasks("/query", "/tn", NOME_ATTIVITA, "/v", "/fo", "list")
    print()
    if esito.returncode != 0:
        print("  Avvio automatico: NON installato.")
        print()
        print("  Dopo un riavvio del PC VESTA resta chiusa finché qualcuno non")
        print("  la avvia: un blackout notturno lascia la postazione senza sorveglianza.")
        print()
        print("  Per installarlo:  vesta.py avvio-automatico --installa")
        print()
        return 1

    interessanti = ("Stato:", "Status:",
                    "Attivit", "Task To Run:",
                    "Ultima esecuzione:", "Last Run Time:",
                    "Ultimo esito:", "Last Result:")
    print(f"  Avvio automatico: installato (attività pianificata '{NOME_ATTIVITA}').")
    print()
    for riga in esito.stdout.splitlines():
        if any(riga.strip().startswith(p) for p in interessanti):
            print(f"    {riga.strip()}")
    print()
    _stampa_accesso_automatico()
    print("  Per rimuoverlo:  vesta.py avvio-automatico --rimuovi")
    print()
    return 0


def main(resto: list) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py avvio-automatico",
        description="Avvia VESTA all'accesso a Windows tramite un'attivita' pianificata. "
                    "Senza opzioni mostra lo stato.")
    p.add_argument("--installa", action="store_true", help="crea l'attivita' pianificata")
    p.add_argument("--rimuovi", action="store_true", help="elimina l'attivita' pianificata")
    args = p.parse_args(resto)

    if os.name != "nt":
        print()
        print("  L'avvio automatico è disponibile solo su Windows.")
        print("  Su Linux si configura con un servizio systemd.")
        print()
        return 1

    if args.installa and args.rimuovi:
        print("\n  --installa e --rimuovi non si possono usare insieme.\n")
        return 2
    if args.installa:
        return installa()
    if args.rimuovi:
        return rimuovi()
    return mostra_stato()
