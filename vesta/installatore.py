# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import ctypes
import json
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

NOME_ESEGUIBILE = "VESTA.exe"
FILE_INSTALLAZIONE = "installazione.json"
NOME_ARCHIVIO = "VESTA.zip"
EDITORE = "VAB sez. C.M."
CHIAVE_DISINSTALLA = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\VESTA"
NOME_ATTIVITA = "VESTA"

_SENZA_FINESTRA = 0x08000000
_NUOVO_GRUPPO = 0x00000200

Avanzamento = Callable[[int, int, str], None]


class ErroreInstallazione(Exception):
    pass


def cartella_predefinita() -> Path:
    # per l'utente e non in Program Files: nessuna richiesta di amministratore,
    # e l'attivita' pianificata dell'avvio automatico usa comunque i diritti dell'utente
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / "VESTA"


def installazione_valida(cartella: Path) -> bool:
    return (cartella / FILE_INSTALLAZIONE).is_file() and (cartella / NOME_ESEGUIBILE).is_file()


def leggi_installazione(cartella: Path) -> dict:
    try:
        return json.loads((cartella / FILE_INSTALLAZIONE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def motivo_rifiuto_cartella(cartella: Path) -> Optional[str]:
    testo = str(cartella)
    if not cartella.is_absolute() or not cartella.drive:
        return "serve un percorso completo, con la lettera del disco"
    # il percorso finisce in un comando PowerShell e nel registro di sistema: un
    # doppio apice o un % non hanno motivo di esserci e rompono la quotatura
    if any(c in testo for c in '"%<>|?*'):
        return "il percorso contiene caratteri che Windows non accetta in una cartella"
    if cartella.parent == cartella:
        return "l'installazione nella radice di un disco non è consentita"
    if cartella.exists() and not cartella.is_dir():
        return "esiste già un file con questo nome"
    # un aggiornamento cancella la cartella precedente: se non contiene
    # un'installazione di VESTA, i file appartengono ad altri
    if cartella.is_dir() and any(cartella.iterdir()) and not installazione_valida(cartella):
        if (cartella / NOME_ESEGUIBILE).is_file():
            return ("la cartella contiene una VESTA copiata manualmente, non installata: "
                    "spostala o scegli un'altra cartella")
        return "la cartella non è vuota e non contiene un'installazione di VESTA: scegline un'altra"
    return None


def spazio_libero_mb(cartella: Path) -> Optional[float]:
    esistente = cartella
    while not esistente.exists():
        if esistente.parent == esistente:
            return None
        esistente = esistente.parent
    try:
        return shutil.disk_usage(esistente).free / 1e6
    except OSError:
        return None


def processi_nella_cartella(cartella: Path, escludi=None) -> List[int]:
    # il mutex di VESTA non basta: indica che una VESTA è aperta, non da quale
    # cartella. Una VESTA di sviluppo in esecuzione bloccherebbe l'installazione altrove
    if sys.platform != "win32":
        return []
    escludi = {os.getpid()} if escludi is None else set(escludi)
    try:
        cartella = cartella.resolve()
    except OSError:
        return []
    psapi, kernel32 = ctypes.windll.psapi, ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    pid_processi = (ctypes.c_ulong * 4096)()
    byte_restituiti = ctypes.c_ulong()
    if not psapi.EnumProcesses(pid_processi, ctypes.sizeof(pid_processi),
                               ctypes.byref(byte_restituiti)):
        return []
    trovati = []
    for pid in pid_processi[:byte_restituiti.value // ctypes.sizeof(ctypes.c_ulong)]:
        if not pid or pid in escludi:
            continue
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            continue
        try:
            buffer_percorso = ctypes.create_unicode_buffer(32768)
            lunghezza = ctypes.c_ulong(len(buffer_percorso))
            if kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(handle), 0,
                                                   buffer_percorso, ctypes.byref(lunghezza)):
                immagine = Path(buffer_percorso.value)
                if cartella == immagine.parent or cartella in immagine.parents:
                    trovati.append(pid)
        finally:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
    return trovati


def _percorso_interno(base: Path, nome: str) -> Path:
    destinazione = (base / nome).resolve()
    if destinazione != base and base not in destinazione.parents:
        raise ErroreInstallazione(f"archivio danneggiato: {nome!r} punta fuori dalla cartella di destinazione")
    return destinazione


def estrai(archivio: Path, destinazione: Path, avanzamento: Optional[Avanzamento] = None) -> int:
    destinazione.mkdir(parents=True, exist_ok=True)
    base = destinazione.resolve()
    try:
        pacchetto = zipfile.ZipFile(archivio)
    except (OSError, zipfile.BadZipFile) as errore:
        raise ErroreInstallazione(f"impossibile aprire l'archivio: {errore}")
    with pacchetto:
        voci = pacchetto.infolist()
        totale = sum(v.file_size for v in voci) or 1
        estratti = 0
        for voce in voci:
            percorso = _percorso_interno(base, voce.filename)
            if voce.is_dir():
                percorso.mkdir(parents=True, exist_ok=True)
                continue
            percorso.parent.mkdir(parents=True, exist_ok=True)
            with pacchetto.open(voce) as sorgente, open(percorso, "wb") as uscita:
                shutil.copyfileobj(sorgente, uscita, 1 << 20)
            estratti += voce.file_size
            if avanzamento:
                avanzamento(estratti, totale, voce.filename)
        return totale


def installa_programma(archivio: Path, cartella: Path, versione: str,
                       avanzamento: Optional[Avanzamento] = None) -> dict:
    motivo = motivo_rifiuto_cartella(cartella)
    if motivo:
        raise ErroreInstallazione(motivo)
    if cartella.is_dir() and processi_nella_cartella(cartella):
        raise ErroreInstallazione(
            "VESTA è in esecuzione da questa cartella: chiudila e riprova. "
            "Se si riapre da sola, è attivo l'avvio automatico")

    cartella.parent.mkdir(parents=True, exist_ok=True)
    temporanea = cartella.with_name(cartella.name + ".aggiornamento")
    precedente = cartella.with_name(cartella.name + ".precedente")
    if temporanea.exists():
        if not ((temporanea / NOME_ESEGUIBILE).exists() or (temporanea / "_internal").exists()):
            raise ErroreInstallazione(f"{temporanea} esiste già e non contiene VESTA: spostala")
        shutil.rmtree(temporanea, ignore_errors=True)
    # si estrae in una cartella adiacente e si sostituisce alla fine: un'estrazione
    # interrotta (disco pieno, antivirus) lascia intatta e funzionante la versione precedente
    try:
        totale = estrai(archivio, temporanea, avanzamento)
        if not (temporanea / NOME_ESEGUIBILE).is_file():
            raise ErroreInstallazione(f"l'archivio non contiene {NOME_ESEGUIBILE}")
        dati_installazione = {"programma": "VESTA", "versione": versione,
                              "installata_il": datetime.now().isoformat(timespec="seconds"),
                              "dimensione_kb": totale // 1024, "collegamenti": [],
                              "registrata": False}
        (temporanea / FILE_INSTALLAZIONE).write_text(json.dumps(dati_installazione, indent=2),
                                                     encoding="utf-8")
    except BaseException:
        shutil.rmtree(temporanea, ignore_errors=True)
        raise

    if cartella.exists():
        if precedente.exists():
            if not installazione_valida(precedente):
                shutil.rmtree(temporanea, ignore_errors=True)
                raise ErroreInstallazione(f"{precedente} esiste già e non contiene VESTA: spostala")
            shutil.rmtree(precedente, ignore_errors=True)
        try:
            os.replace(cartella, precedente)
        except OSError as errore:
            shutil.rmtree(temporanea, ignore_errors=True)
            raise ErroreInstallazione(
                f"impossibile sostituire la versione installata ({errore.strerror}): "
                "un suo file è in uso, chiudi VESTA e riprova")
    os.replace(temporanea, cartella)
    shutil.rmtree(precedente, ignore_errors=True)
    return dati_installazione


def aggiorna_installazione(cartella: Path, **campi) -> None:
    dati_installazione = leggi_installazione(cartella)
    dati_installazione.update(campi)
    (cartella / FILE_INSTALLAZIONE).write_text(json.dumps(dati_installazione, indent=2),
                                               encoding="utf-8")


def _cartella_speciale(csidl: int) -> Optional[Path]:
    if sys.platform != "win32":
        return None
    buffer_percorso = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buffer_percorso) != 0:
        return None
    return Path(buffer_percorso.value)


def cartella_desktop() -> Optional[Path]:
    # non Path.home()/"Desktop": con OneDrive il desktop effettivo si trova altrove
    return _cartella_speciale(0x0010)


def cartella_menu_start() -> Optional[Path]:
    return _cartella_speciale(0x0002)


def _stringa_powershell(testo: str) -> str:
    return "'" + str(testo).replace("'", "''") + "'"


def comando_collegamento(collegamento: Path, eseguibile: Path) -> List[str]:
    script = ("$c = (New-Object -ComObject WScript.Shell).CreateShortcut("
              f"{_stringa_powershell(collegamento)}); "
              f"$c.TargetPath = {_stringa_powershell(eseguibile)}; "
              f"$c.WorkingDirectory = {_stringa_powershell(eseguibile.parent)}; "
              f"$c.IconLocation = {_stringa_powershell(str(eseguibile) + ',0')}; "
              "$c.Description = 'VESTA - rilevamento precoce di incendi boschivi'; "
              "$c.Save()")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]


def ambiente_figlio(**aggiunte: str) -> dict:
    # l'installatore è un exe a file unico: il suo bootloader lascia
    # nell'ambiente il percorso di estrazione, e VESTA.exe, anch'essa
    # PyInstaller, lo leggerebbe e cercherebbe lì i propri file
    ambiente = {k: v for k, v in os.environ.items()
                if not k.upper().startswith(("_PYI_", "_MEIPASS"))}
    ambiente["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    ambiente.update(aggiunte)
    return ambiente


def _esegui(comando: List[str], attesa: int = 60, **ambiente: str) -> subprocess.CompletedProcess:
    return subprocess.run(comando, capture_output=True, text=True, timeout=attesa,
                          errors="replace", stdin=subprocess.DEVNULL,
                          env=ambiente_figlio(**ambiente),
                          creationflags=_SENZA_FINESTRA if sys.platform == "win32" else 0)


def avvia_vesta(cartella: Path) -> None:
    subprocess.Popen([str(cartella / NOME_ESEGUIBILE)], cwd=str(cartella),
                     env=ambiente_figlio(), close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     creationflags=_NUOVO_GRUPPO if sys.platform == "win32" else 0)


def diagnostica_installata(cartella: Path, attesa: int = 180) -> dict:
    import tempfile
    cartella_prova = Path(tempfile.mkdtemp(prefix="vesta-installata-"))
    try:
        esito = _esegui([str(cartella / NOME_ESEGUIBILE), "diagnostica"], attesa=attesa,
                        VESTA_DATI=str(cartella_prova))
        file_diagnostica = cartella_prova / "diagnostica.json"
        if not file_diagnostica.exists():
            return {"errore": f"codice di uscita {esito.returncode}, nessuna diagnostica scritta"}
        return json.loads(file_diagnostica.read_text(encoding="utf-8"))
    except (OSError, ValueError, subprocess.SubprocessError) as errore:
        return {"errore": f"{type(errore).__name__}: {errore}"}
    finally:
        shutil.rmtree(cartella_prova, ignore_errors=True)


def crea_collegamenti(cartella: Path, desktop: bool, menu_start: bool) -> "tuple[list, list]":
    eseguibile = cartella / NOME_ESEGUIBILE
    creati, avvisi = [], []
    for richiesto, cartella_collegamento, descrizione in (
            (desktop, cartella_desktop(), "sul desktop"),
            (menu_start, cartella_menu_start(), "nel menu Start")):
        if not richiesto:
            continue
        if cartella_collegamento is None:
            avvisi.append(f"collegamento {descrizione}: Windows non restituisce il percorso della cartella")
            continue
        collegamento = cartella_collegamento / "VESTA.lnk"
        try:
            esito = _esegui(comando_collegamento(collegamento, eseguibile))
            if esito.returncode != 0 or not collegamento.exists():
                raise OSError((esito.stderr or esito.stdout).strip() or "nessuna risposta")
            creati.append(str(collegamento))
        except (OSError, subprocess.SubprocessError) as errore:
            avvisi.append(f"collegamento {descrizione} non creato: {errore}")
    return creati, avvisi


def registra_in_app_installate(cartella: Path, versione: str, dimensione_kb: int) -> None:
    import winreg
    eseguibile = cartella / NOME_ESEGUIBILE
    valori = {
        "DisplayName": "VESTA",
        "DisplayVersion": versione,
        "Publisher": EDITORE,
        "InstallLocation": str(cartella),
        "DisplayIcon": f"{eseguibile},0",
        "UninstallString": f'"{eseguibile}" disinstalla',
        "QuietUninstallString": f'"{eseguibile}" disinstalla --silenzioso',
    }
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHIAVE_DISINSTALLA) as chiave:
        for nome, valore in valori.items():
            winreg.SetValueEx(chiave, nome, 0, winreg.REG_SZ, valore)
        for nome, valore in (("NoModify", 1), ("NoRepair", 1),
                             ("EstimatedSize", int(dimensione_kb))):
            winreg.SetValueEx(chiave, nome, 0, winreg.REG_DWORD, valore)


def cartella_registrata() -> Optional[Path]:
    if sys.platform != "win32":
        return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHIAVE_DISINSTALLA) as chiave:
            return Path(winreg.QueryValueEx(chiave, "InstallLocation")[0])
    except OSError:
        return None


def installa_avvio_automatico(cartella: Path) -> Optional[str]:
    # lo chiede alla VESTA appena installata e non a questo processo: l'attivita'
    # pianificata prende il comando da sys.executable, e qui sys.executable è
    # l'installatore, che dopo l'installazione l'utente cancella
    try:
        esito = _esegui([str(cartella / NOME_ESEGUIBILE), "avvio-automatico", "--installa"],
                        attesa=120)
    except (OSError, subprocess.SubprocessError) as errore:
        return f"avvio automatico non installato: {errore}"
    if esito.returncode != 0:
        return "avvio automatico non installato: schtasks ha rifiutato l'attivita' pianificata"
    return None


def configura_accesso_automatico(cartella: Path) -> Optional[str]:
    # anche questo lo fa la VESTA installata: chiede i permessi di amministratore
    # e la password con una sua finestra, e l'attesa copre il tempo di scriverla
    try:
        esito = _esegui([str(cartella / NOME_ESEGUIBILE), "accesso-automatico", "--configura"],
                        attesa=900)
    except (OSError, subprocess.SubprocessError) as errore:
        return f"accesso automatico a Windows non configurato: {errore}"
    if esito.returncode != 0:
        return ("accesso automatico a Windows non configurato: dopo un'interruzione di "
                "corrente VESTA partirà solo quando qualcuno accede a Windows. Si può "
                "configurare in seguito da VESTA, in Impostazioni, Avvio con Windows")
    return None


def _attivita_punta_a(cartella: Path) -> bool:
    try:
        esito = _esegui(["schtasks", "/query", "/tn", NOME_ATTIVITA, "/xml"])
    except (OSError, subprocess.SubprocessError):
        return False
    return esito.returncode == 0 and str(cartella).lower() in (esito.stdout or "").lower()


def comando_rimozione_differita(cartella: Path, pid: int) -> List[str]:
    script = (f"Wait-Process -Id {int(pid)} -ErrorAction SilentlyContinue; "
              "Start-Sleep -Milliseconds 500; "
              f"Remove-Item -LiteralPath {_stringa_powershell(cartella)} "
              "-Recurse -Force -ErrorAction SilentlyContinue")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]


def disinstalla_programma(cartella: Path) -> List[str]:
    if not installazione_valida(cartella):
        raise ErroreInstallazione(
            f"{cartella} non è un'installazione creata dall'installatore di VESTA: "
            "nessun file rimosso")
    if processi_nella_cartella(cartella):
        raise ErroreInstallazione("VESTA è in esecuzione: chiudila e riprova")

    avvisi = []
    dati_installazione = leggi_installazione(cartella)
    # un'attivita' pianificata che punta a un exe cancellato riprova 999 volte a
    # ogni accesso senza avvisare nessuno
    if _attivita_punta_a(cartella):
        try:
            if _esegui(["schtasks", "/delete", "/tn", NOME_ATTIVITA, "/f"]).returncode != 0:
                avvisi.append("impossibile rimuovere l'attivita' pianificata dell'avvio "
                              "automatico: rimuoverla manualmente dall'Utilita' di pianificazione")
        except (OSError, subprocess.SubprocessError) as errore:
            avvisi.append(f"avvio automatico non rimosso: {errore}")

    for collegamento in dati_installazione.get("collegamenti") or []:
        percorso = Path(collegamento)
        if percorso.suffix.lower() == ".lnk":
            try:
                percorso.unlink(missing_ok=True)
            except OSError as errore:
                avvisi.append(f"collegamento {percorso} non rimosso: {errore.strerror}")

    registrata = cartella_registrata()
    if registrata is not None and _stesso_percorso(registrata, cartella):
        import winreg
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, CHIAVE_DISINSTALLA)
        except OSError as errore:
            avvisi.append(f"impossibile rimuovere la voce da App installate: {errore.strerror}")

    # il processo di disinstallazione è in esecuzione dalla cartella stessa: la
    # rimozione la esegue un altro processo, dopo la sua uscita
    subprocess.Popen(comando_rimozione_differita(cartella, os.getpid()),
                     cwd=str(Path(os.environ.get("TEMP") or Path.home())),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True, env=ambiente_figlio(),
                     creationflags=(_SENZA_FINESTRA | _NUOVO_GRUPPO)
                     if sys.platform == "win32" else 0)
    return avvisi


def _stesso_percorso(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return str(a).lower() == str(b).lower()
