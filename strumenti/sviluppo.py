# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# solo la libreria standard e vesta.percorsi: questo comando parte con il Python
# appena installato, prima di qualsiasi libreria
from vesta import percorsi

RADICE = Path(__file__).resolve().parent.parent
LOCK_WINDOWS = "requisiti-windows.lock.txt"
VERSIONE_LOCK = (3, 12)

Esito = Tuple[str, bool, str]


class Preparazione:
    def __init__(self, radice: Path = RADICE):
        self.radice = radice
        self.windows = sys.platform == "win32"
        self.versione = tuple(sys.version_info[:3])
        self.bit64 = sys.maxsize > 2 ** 32
        self.eseguibile = sys.executable
        self.prefisso = sys.prefix
        self.esiti: List[Esito] = []

    def _esegui(self, comando: List[str]) -> int:
        return subprocess.call(comando, cwd=self.radice)

    def _trova(self, programma: str) -> Optional[str]:
        return shutil.which(programma)

    def python_ambiente(self) -> Path:
        return percorsi.python_ambiente(self.radice, self.windows)

    def _variabile_permanente(self) -> Optional[str]:
        # una VESTA_DATI scritta nel registro (setx) vale anche per la VESTA
        # installata, che al riavvio partirebbe dalla cartella di sviluppo
        if not self.windows:
            return None
        import winreg
        for radice, chiave in ((winreg.HKEY_CURRENT_USER, "Environment"),
                               (winreg.HKEY_LOCAL_MACHINE,
                                r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            try:
                with winreg.OpenKey(radice, chiave) as aperta:
                    return str(winreg.QueryValueEx(aperta, "VESTA_DATI")[0])
            except OSError:
                continue
        return None

    def _versione_ambiente(self) -> Optional[str]:
        try:
            righe = (self.radice / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8").splitlines()
        except OSError:
            return None
        for riga in righe:
            chiave, _, valore = riga.partition("=")
            if chiave.strip() in ("version", "version_info"):
                return valore.strip()
        return None

    def requisiti(self) -> List[str]:
        # il lock ha gli hash dei pacchetti per Windows: altrove gli intervalli
        if self.windows:
            return ["--require-hashes", "-r", LOCK_WINDOWS]
        return ["-r", "requisiti.txt"]

    def interprete(self) -> Esito:
        versione = ".".join(str(n) for n in self.versione)
        if self.windows and "WindowsApps" in self.eseguibile + self.prefisso:
            return ("Python", False, "è il Python del Microsoft Store, che sposta i file "
                    "in cartelle virtuali: installare Python 3.12 da python.org")
        if not self.bit64:
            return ("Python", False, f"Python {versione} a 32 bit: onnxruntime e PySide6 "
                    "esistono solo a 64 bit")
        if self.windows and self.versione[:2] != VERSIONE_LOCK:
            return ("Python", False, f"Python {versione}: il lock delle librerie è per la "
                    "3.12. Avviare con  py -3.12 vesta.py sviluppo")
        if self.versione[:2] < (3, 11):
            return ("Python", False, f"Python {versione}: serve almeno la 3.11")
        return ("Python", True, f"{versione} a 64 bit")

    def repository(self) -> Esito:
        # OneDrive sincronizza le migliaia di file della .venv e li blocca mentre pip
        # li scrive
        if any(parte.lower().startswith("onedrive") for parte in self.radice.parts):
            return ("cartella del repository", False, f"{self.radice} è dentro OneDrive: "
                    "clonare il repository altrove, per esempio in C:\\Sviluppo")
        git = self._trova("git")
        if not git:
            return ("cartella del repository", False, "manca Git: installare Git per Windows "
                    "da https://git-scm.com/download/win, che serve anche agli hook di "
                    "Claude Code")
        return ("cartella del repository", True, str(self.radice))

    def cartella_dati(self) -> Esito:
        permanente = self._variabile_permanente()
        if permanente:
            return ("cartella dati", False, f"VESTA_DATI è impostata in Windows ({permanente}) "
                    "e vale anche per la VESTA installata, che userebbe quella cartella: "
                    "toglierla dalle variabili d'ambiente di Windows. Da sorgente VESTA usa "
                    "da sola VESTA-sviluppo")
        cartella = percorsi.cartella_dati().resolve()
        installata = Path.home() / "VESTA-dati"
        if os.path.normcase(str(cartella)) == os.path.normcase(str(installata.resolve())):
            return ("cartella dati", False, "VESTA_DATI indica la cartella della VESTA "
                    "installata: toglierla dalle variabili d'ambiente di Windows. Da "
                    "sorgente VESTA usa da sola VESTA-sviluppo")
        if os.environ.get("VESTA_DATI"):
            # assoluta: scarica e prove girano dalla cartella del repository, e una
            # VESTA_DATI relativa li porterebbe in un'altra cartella
            os.environ["VESTA_DATI"] = str(cartella)
        try:
            cartella.mkdir(parents=True, exist_ok=True)
        except OSError as errore:
            return ("cartella dati", False, f"impossibile creare {cartella}: {errore}")
        return ("cartella dati", True, str(cartella))

    def ambiente(self) -> Esito:
        python = self.python_ambiente()
        if python.exists():
            attesa = ".".join(str(n) for n in self.versione[:2])
            versione = self._versione_ambiente()
            if versione and versione != attesa and not versione.startswith(attesa + "."):
                return ("ambiente .venv", False, f"la .venv è di Python {versione}, non {attesa}: "
                        "cancellare la cartella .venv e rilanciare lo stesso comando")
            return ("ambiente .venv", True, "già presente")
        if self._esegui([self.eseguibile, "-m", "venv", str(self.radice / ".venv")]) != 0 \
                or not python.exists():
            return ("ambiente .venv", False, "creazione non riuscita: il dettaglio è qui sopra")
        return ("ambiente .venv", True, "creato")

    def librerie(self) -> Esito:
        python = str(self.python_ambiente())
        print("\n  Installo le librerie: la prima volta servono alcuni minuti …\n")
        self._esegui([python, "-m", "pip", "install", "--upgrade", "pip", "--quiet"])
        if self._esegui([python, "-m", "pip", "install", "--disable-pip-version-check",
                         *self.requisiti()]) != 0:
            return ("librerie", False, "installazione non riuscita: il dettaglio è qui sopra")
        return ("librerie", True, self.requisiti()[-1])

    def _pesi_presenti(self) -> List[Path]:
        return sorted(p for p in (percorsi.cartella_dati() / "pesi").glob("**/*")
                      if percorsi.file_di_pesi(p))

    def pesi(self) -> Esito:
        if not self._pesi_presenti():
            self._esegui([str(self.python_ambiente()), "vesta.py", "scarica", "--pesi"])
        presenti = self._pesi_presenti()
        if not presenti:
            return ("pesi del modello", False, "scaricamento non riuscito: il dettaglio è qui "
                    "sopra. Serve la connessione a huggingface.co")
        return ("pesi del modello", True, presenti[0].name)

    def prove(self) -> Esito:
        uscita = self._esegui([str(self.python_ambiente()), "vesta.py", "prove"])
        if uscita != 0:
            return ("prove", False, f"uscita {uscita}: le prove fallite sono qui sopra")
        return ("prove", True, "uscita 0")

    def esegui(self, con_prove: bool = True, con_pesi: bool = True) -> int:
        passi = [self.interprete, self.repository, self.cartella_dati, self.ambiente,
                 self.librerie]
        if con_pesi:
            passi.append(self.pesi)
        if con_prove:
            passi.append(self.prove)
        for passo in passi:
            esito = passo()
            self.esiti.append(esito)
            if not esito[1]:
                break
        print(self.riepilogo())
        return 0 if len(self.esiti) == len(passi) and all(e[1] for e in self.esiti) else 1

    def riepilogo(self) -> str:
        righe = ["", "  VESTA, preparazione per lo sviluppo", ""]
        for nome, ok, dettaglio in self.esiti:
            righe.append(f"    {'ok' if ok else 'NO':<4}{nome:<26}{dettaglio}")
        righe.append("")
        if self.esiti and not self.esiti[-1][1]:
            righe.append("  Fermo qui. Corretto il problema, rilanciare lo stesso comando:")
            righe.append("  i passi già fatti non si ripetono.")
        else:
            righe.append("  Pronto. Per aprire la finestra senza telecamera:")
            righe.append("    python vesta.py avvia --sorgente sintetica")
            righe.append("  Poi aprire questa cartella nell'app di Claude (docs/SVILUPPO.md).")
        righe.append("")
        return "\n".join(righe)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="vesta.py sviluppo",
        description="Prepara questo computer per lavorare su VESTA da sorgente: ambiente "
                    ".venv, librerie, cartella dati VESTA-sviluppo, pesi e prove. Si può "
                    "ripetere: i passi già fatti non si ripetono.")
    p.add_argument("--senza-prove", action="store_true", help="non esegue le prove alla fine")
    p.add_argument("--senza-pesi", action="store_true",
                   help="non scarica i pesi: le prove non li usano (CI)")
    args = p.parse_args(argv)
    return Preparazione().esegui(con_prove=not args.senza_prove, con_pesi=not args.senza_pesi)


if __name__ == "__main__":
    sys.exit(main())
