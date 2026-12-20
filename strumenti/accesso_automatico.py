# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from vesta import accesso_automatico as aa


def _mostra_stato() -> int:
    stato = aa.stato_corrente()
    print()
    if stato is None:
        print("  Accesso automatico: stato non leggibile.")
        print()
        return 1
    if stato.funziona:
        print(f"  Accesso automatico a Windows: attivo per {stato.utente_configurato}.")
        print("  Dopo un riavvio Windows entra da solo e l'avvio automatico fa partire VESTA.")
    else:
        print("  Accesso automatico a Windows: NON pronto.")
    for problema in stato.problemi:
        print(f"    - {problema}")
    if not stato.funziona or stato.problemi:
        print()
        print("  Per configurarlo:  accesso-automatico --configura")
    print()
    return 0 if stato.funziona else 1


def _chiedi_password(utente: str):
    from PySide6.QtWidgets import QApplication, QInputDialog, QLineEdit
    app = QApplication.instance() or QApplication(sys.argv[:1])
    testo, confermato = QInputDialog.getText(
        None, "VESTA: accesso automatico a Windows",
        f"Password di Windows dell'utente {utente}.\n\n"
        "Dopo un'interruzione di corrente Windows entrerà da solo con questo utente e "
        "VESTA ripartirà senza che nessuno sia presente.\n"
        "La password resta cifrata nel sistema, come con Autologon di Microsoft, ma chi "
        "ha i permessi di amministratore su questo PC può recuperarla: conviene un utente "
        "Windows dedicato alla postazione.",
        QLineEdit.EchoMode.Password)
    del app
    return testo if confermato else None


def _mostra_esito(titolo: str, testo: str, errore: bool = False) -> None:
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance() or QApplication(sys.argv[:1])
        (QMessageBox.warning if errore else QMessageBox.information)(None, titolo, testo)
        del app
    except Exception:
        print(f"\n  {titolo}: {testo}\n")


def _configura(utente: str) -> int:
    password = _chiedi_password(utente)
    if not password:
        _mostra_esito("VESTA", "Accesso automatico non configurato: nessuna password inserita.",
                      errore=True)
        return 1
    try:
        stato, avvisi = aa.configura(utente, password)
    except aa.ErroreAccesso as errore:
        _mostra_esito("VESTA", f"Accesso automatico non configurato: {errore}.", errore=True)
        return 1
    finally:
        password = None
    righe = [f"Accesso automatico attivo per {stato.utente_configurato}."
             if stato.funziona else "Accesso automatico configurato, ma non ancora pronto:"]
    righe += avvisi + stato.problemi
    _mostra_esito("VESTA", "\n".join(righe), errore=not stato.funziona)
    return 0 if stato.funziona else 1


def _disattiva() -> int:
    try:
        aa.disattiva()
    except aa.ErroreAccesso as errore:
        _mostra_esito("VESTA", f"Accesso automatico non disattivato: {errore}.", errore=True)
        return 1
    _mostra_esito("VESTA", "Accesso automatico disattivato: dopo un riavvio Windows chiederà "
                           "la password e VESTA partirà solo dopo l'accesso.")
    return 0


def main(resto: list) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py accesso-automatico",
        description="Fa entrare Windows da solo dopo un riavvio, così l'avvio automatico "
                    "fa ripartire VESTA. Senza opzioni mostra lo stato.")
    p.add_argument("--configura", action="store_true",
                   help="chiede la password di Windows e attiva l'accesso automatico")
    p.add_argument("--disattiva", action="store_true", help="disattiva l'accesso automatico")
    p.add_argument("--utente", help=argparse.SUPPRESS)
    args = p.parse_args(resto)

    if os.name != "nt":
        print("\n  L'accesso automatico riguarda solo Windows.\n")
        return 1
    if args.configura and args.disattiva:
        p.error("--configura e --disattiva si escludono")
    if not (args.configura or args.disattiva):
        return _mostra_stato()

    # dopo l'elevazione il processo può appartenere a un altro utente (chi ha
    # inserito le credenziali di amministratore): l'utente della postazione va
    # passato da qui, non ricavato di nuovo
    utente = args.utente or aa.utente_corrente()
    if not aa.amministratore():
        azione = "--configura" if args.configura else "--disattiva"
        eseguibile, parametri = aa.comando_vesta(
            f'accesso-automatico {azione} --utente "{utente}"')
        try:
            return aa.esegui_come_amministratore(eseguibile, parametri)
        except aa.ErroreAccesso as errore:
            _mostra_esito("VESTA", f"Accesso automatico non modificato: {errore}.", errore=True)
            return 1
    return _configura(utente) if args.configura else _disattiva()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
