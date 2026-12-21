# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

WINLOGON = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon"
SENZA_PASSWORD = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\PasswordLess\Device"
SEGRETO_LSA = "DefaultPassword"
PASSWORD_ERRATA = 1326


class ErroreAccesso(Exception):
    pass


@dataclass
class StatoAccesso:
    attivo: bool
    utente_configurato: str
    per_questo_utente: bool
    funziona: bool
    problemi: List[str] = field(default_factory=list)

    def descrizione(self) -> str:
        if self.funziona and not self.problemi:
            return f"attivo per {self.utente_configurato}"
        return "; ".join(self.problemi) or "non attivo"


def dividi_utente(utente: str) -> Tuple[str, str]:
    dominio, _, nome = utente.rpartition("\\")
    return dominio, nome


def utente_corrente() -> str:
    dominio = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    nome = os.environ.get("USERNAME", "")
    return f"{dominio}\\{nome}" if dominio else nome


def valuta(valori: Dict[str, Any], utente: str) -> StatoAccesso:
    nome_conf = str(valori.get("DefaultUserName") or "")
    dominio_conf = str(valori.get("DefaultDomainName") or "")
    attivo = str(valori.get("AutoAdminLogon") or "0").strip() == "1" and bool(nome_conf)
    configurato = f"{dominio_conf}\\{nome_conf}" if dominio_conf else nome_conf
    dominio, nome = dividi_utente(utente)
    # il dominio si confronta solo se c'è da entrambe le parti: per un account
    # locale Windows scrive a volte il nome del computer, a volte niente
    stesso = (nome_conf.lower() == nome.lower()
              and (not dominio_conf or not dominio or dominio_conf.lower() == dominio.lower()))
    problemi = []
    if not attivo:
        problemi.append("accesso automatico a Windows non attivo: dopo un riavvio Windows "
                        "si ferma alla richiesta della password e VESTA non parte")
    elif not stesso:
        problemi.append(f"accesso automatico attivo per {configurato}, ma VESTA si avvia "
                        f"all'accesso di {utente}")
    conteggio = valori.get("AutoLogonCount")
    if attivo and conteggio is not None:
        problemi.append(f"accesso automatico limitato a {conteggio} accessi: poi Windows "
                        f"lo disattiva da solo")
    if attivo and valori.get("DevicePasswordLessBuildVersion") == 2:
        problemi.append("Windows accetta solo l'accesso con Windows Hello: l'accesso "
                        "automatico con password non funziona")
    if valori.get("password_in_chiaro"):
        problemi.append("la password di Windows è salvata in chiaro nel registro, leggibile "
                        "da chiunque usi il PC: riconfigurarlo da Impostazioni, "
                        "Avvio con Windows")
    funziona = (attivo and stesso and conteggio is None
                and valori.get("DevicePasswordLessBuildVersion") != 2)
    return StatoAccesso(attivo=attivo, utente_configurato=configurato,
                        per_questo_utente=attivo and stesso, funziona=funziona,
                        problemi=problemi)


class RegistroWindows:
    def leggi_valori(self) -> Dict[str, Any]:
        import winreg
        valori: Dict[str, Any] = {}
        accesso = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, WINLOGON, 0, accesso) as chiave:
            for nome in ("AutoAdminLogon", "DefaultUserName", "DefaultDomainName",
                         "AutoLogonCount"):
                try:
                    valori[nome] = winreg.QueryValueEx(chiave, nome)[0]
                except OSError:
                    pass
            try:
                winreg.QueryValueEx(chiave, "DefaultPassword")
                valori["password_in_chiaro"] = True
            except OSError:
                valori["password_in_chiaro"] = False
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SENZA_PASSWORD, 0, accesso) as chiave:
                valori["DevicePasswordLessBuildVersion"] = winreg.QueryValueEx(
                    chiave, "DevicePasswordLessBuildVersion")[0]
        except OSError:
            pass
        return valori

    def scrivi(self, percorso: str, nome: str, valore) -> None:
        import winreg
        tipo = winreg.REG_DWORD if isinstance(valore, int) else winreg.REG_SZ
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, percorso, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as chiave:
            winreg.SetValueEx(chiave, nome, 0, tipo, valore)

    def elimina(self, percorso: str, nome: str) -> None:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, percorso, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as chiave:
                winreg.DeleteValue(chiave, nome)
        except FileNotFoundError:
            pass


def _stringa_lsa(testo: Optional[str]):
    import ctypes
    from ctypes import wintypes

    class LSA_UNICODE_STRING(ctypes.Structure):
        _fields_ = [("Length", wintypes.USHORT), ("MaximumLength", wintypes.USHORT),
                    ("Buffer", ctypes.c_wchar_p)]
    if testo is None:
        return None
    lunghezza = len(testo.encode("utf-16-le"))
    return LSA_UNICODE_STRING(lunghezza, lunghezza + 2, testo)


def salva_segreto(password: Optional[str]) -> None:
    # è il segreto che Winlogon legge prima di DefaultPassword, lo stesso che
    # usa Autologon di Microsoft: cifrato, leggibile solo con i permessi di
    # amministratore. Con None il segreto si cancella
    import ctypes
    from ctypes import wintypes

    class LSA_OBJECT_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Length", wintypes.ULONG), ("RootDirectory", wintypes.HANDLE),
                    ("ObjectName", ctypes.c_void_p), ("Attributes", wintypes.ULONG),
                    ("SecurityDescriptor", ctypes.c_void_p),
                    ("SecurityQualityOfService", ctypes.c_void_p)]
    advapi = ctypes.WinDLL("advapi32")                                 # type: ignore
    attributi = LSA_OBJECT_ATTRIBUTES()
    attributi.Length = ctypes.sizeof(attributi)
    politica = wintypes.HANDLE()
    stato = advapi.LsaOpenPolicy(None, ctypes.byref(attributi), 0x00F0FFF,
                                 ctypes.byref(politica))
    if stato:
        raise ErroreAccesso(f"impossibile aprire la politica di sicurezza locale "
                            f"(errore {advapi.LsaNtStatusToWinError(stato)}): servono i "
                            f"permessi di amministratore")
    try:
        chiave = _stringa_lsa(SEGRETO_LSA)
        dati = _stringa_lsa(password)
        stato = advapi.LsaStorePrivateData(politica, ctypes.byref(chiave),
                                           ctypes.byref(dati) if dati is not None else None)
        if stato:
            raise ErroreAccesso(f"segreto non salvato (errore "
                                f"{advapi.LsaNtStatusToWinError(stato)})")
    finally:
        advapi.LsaClose(politica)


def verifica_password(nome: str, dominio: str, password: str) -> None:
    import ctypes
    from ctypes import wintypes
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)          # type: ignore
    token = wintypes.HANDLE()
    riuscito = advapi.LogonUserW(nome, dominio or None, password, 2, 0, ctypes.byref(token))
    if riuscito:
        ctypes.windll.kernel32.CloseHandle(token)                    # type: ignore
        return
    errore = ctypes.get_last_error()
    if errore == PASSWORD_ERRATA:
        raise ErroreAccesso(f"la password non è corretta per {dominio}\\{nome}: "
                            f"non è stato salvato niente")
    raise ErroreAccesso(f"Windows non ha accettato l'accesso di {dominio}\\{nome} "
                        f"(errore {errore}): non è stato salvato niente")


def configura(utente: str, password: str, *, registro=None,
              segreto: Callable[[Optional[str]], None] = None,
              verifica: Callable[[str, str, str], None] = None) -> Tuple[StatoAccesso, List[str]]:
    registro = registro or RegistroWindows()
    segreto = segreto or salva_segreto
    verifica = verifica or verifica_password
    dominio, nome = dividi_utente(utente)
    if not nome:
        raise ErroreAccesso("utente non indicato")
    # prima di scrivere: con una password sbagliata Windows si fermerebbe alla
    # schermata di accesso, cioè proprio il guasto che questa funzione corregge
    verifica(nome, dominio, password)
    segreto(password)
    avvisi = []
    registro.scrivi(WINLOGON, "AutoAdminLogon", "1")
    registro.scrivi(WINLOGON, "DefaultUserName", nome)
    registro.scrivi(WINLOGON, "DefaultDomainName", dominio)
    registro.elimina(WINLOGON, "DefaultPassword")
    registro.elimina(WINLOGON, "AutoLogonCount")
    if registro.leggi_valori().get("DevicePasswordLessBuildVersion") == 2:
        registro.scrivi(SENZA_PASSWORD, "DevicePasswordLessBuildVersion", 0)
        avvisi.append("disattivato l'obbligo di accedere solo con Windows Hello, che "
                      "impediva l'accesso automatico")
    return valuta(registro.leggi_valori(), utente), avvisi


def disattiva(*, registro=None, segreto: Callable[[Optional[str]], None] = None) -> None:
    registro = registro or RegistroWindows()
    segreto = segreto or salva_segreto
    registro.scrivi(WINLOGON, "AutoAdminLogon", "0")
    registro.elimina(WINLOGON, "DefaultPassword")
    segreto(None)


def stato_corrente(utente: Optional[str] = None) -> Optional[StatoAccesso]:
    if os.name != "nt":
        return None
    try:
        valori = RegistroWindows().leggi_valori()
    except OSError:
        return None
    return valuta(valori, utente or utente_corrente())


def amministratore() -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())          # type: ignore
    except Exception:
        return False


def esegui_come_amministratore(eseguibile: str, parametri: str) -> int:
    # la finestra UAC la mostra Windows: se l'utente rifiuta, ShellExecuteEx
    # fallisce con ERROR_CANCELLED e non parte niente
    import ctypes
    from ctypes import wintypes

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG),
                    ("hwnd", wintypes.HWND), ("lpVerb", wintypes.LPCWSTR),
                    ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                    ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int),
                    ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                    ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE),
                    ("hProcess", wintypes.HANDLE)]
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040
    info.lpVerb = "runas"
    info.lpFile = eseguibile
    info.lpParameters = parametri
    info.nShow = 1
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)          # type: ignore
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        errore = ctypes.get_last_error()
        if errore == 1223:
            raise ErroreAccesso("richiesta dei permessi di amministratore annullata")
        raise ErroreAccesso(f"impossibile chiedere i permessi di amministratore (errore {errore})")
    kernel32 = ctypes.windll.kernel32                                # type: ignore
    kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
    codice = wintypes.DWORD()
    kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(codice))
    kernel32.CloseHandle(info.hProcess)
    return int(codice.value)


def comando_vesta(argomenti: str) -> Tuple[str, str]:
    from . import percorsi
    if percorsi.compilato():
        return sys.executable, argomenti
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return sys.executable, f'"{os.path.join(radice, "vesta.py")}" {argomenti}'
