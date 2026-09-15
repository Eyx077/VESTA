@echo off
chcp 65001 >nul
title VESTA
cd /d "%~dp0"

rem ============================================================================
rem  VESTA - menu di avvio da sorgente.
rem
rem  REGOLE PER CHI MODIFICA QUESTO FILE
rem  1. Fine riga CRLF. Con i fine riga LF cmd spezza i blocchi fra parentesi
rem     ed esegue frammenti di riga come comandi.
rem  2. Solo caratteri ASCII. Con lettere accentate, trattini lunghi o
rem     caratteri di disegno il parser di cmd tronca le righe e il file smette
rem     di funzionare senza un errore comprensibile. Gli accenti vanno
rem     nell'output di Python.
rem ============================================================================

rem --- ricerca dell'interprete Python ----------------------------------------
rem  Su Windows 'python' nel PATH e' spesso l'alias del Microsoft Store: risponde
rem  a 'where python' ma non esegue nulla e apre lo Store. Va escluso, altrimenti
rem  ogni comando fallisce con un errore che non indica la causa.
set "PYEXE="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "PYEXE=py -3"
)
if not defined PYEXE (
    for /f "usebackq delims=" %%P in (`where python 2^>nul`) do (
        echo %%P | findstr /i "WindowsApps" >nul
        if errorlevel 1 if not defined PYEXE set "PYEXE=python"
    )
)
if not defined PYEXE (
    echo.
    echo   [!] Python non trovato. Nel PATH c'e' solo l'alias del Microsoft
    echo       Store, oppure nessun interprete.
    echo.
    echo       Installare Python da python.org selezionando "Add Python to PATH",
    echo       oppure da terminale:  winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)

rem --- con argomenti il menu non compare ----------------------------------------
if not "%~1"=="" (
    %PYEXE% vesta.py %*
    exit /b %errorlevel%
)

:menu
cls
echo.
echo   ============================================================
echo     VESTA - rilevamento precoce di incendi boschivi
echo   ============================================================
echo.
echo     SORVEGLIANZA
echo       1.  Avvia VESTA
echo       2.  Dimostrazione
echo.
echo     PREPARAZIONE
echo       3.  Installa o aggiorna le dipendenze
echo       4.  Scarica i pesi del modello
echo       5.  Scarica gli incendi reali per la dimostrazione
echo       6.  Avvio automatico all'accesso a Windows
echo.
echo       7.  Diagnostica
echo.
echo     0.  Esci
echo.
set "SCELTA="
set /p "SCELTA=  Scelta:  "

if "%SCELTA%"=="1" ( %PYEXE% vesta.py avvia & goto fine )
if "%SCELTA%"=="2" goto dimostrazione
if "%SCELTA%"=="3" ( %PYEXE% vesta.py installa & goto fine )
if "%SCELTA%"=="4" ( %PYEXE% vesta.py scarica --pesi & goto fine )
if "%SCELTA%"=="5" ( %PYEXE% vesta.py scarica --figlib & goto fine )
if "%SCELTA%"=="6" goto avvioautomatico
if "%SCELTA%"=="7" ( %PYEXE% vesta.py diagnostica & goto fine )
if "%SCELTA%"=="0" exit /b 0
goto menu

rem --- dimostrazione ---------------------------------------------------------
rem Riproduce un incendio reale della raccolta FIgLib (HPWREN / UC San Diego),
rem un fotogramma per ogni minuto registrato.
:dimostrazione
echo.
%PYEXE% vesta.py dimostra --elenco
echo   Invio: la prima sequenza dell'elenco.
set "SEQ="
set /p "SEQ=  Sequenza:  "
if "%SEQ%"=="" (
    %PYEXE% vesta.py dimostra
) else (
    %PYEXE% vesta.py dimostra --sequenza "%SEQ%"
)
goto fine


rem --- avvio automatico ------------------------------------------------------
rem Mostra lo stato attuale prima di chiedere: premere Invio non deve rimuovere
rem un'attivita' pianificata gia' installata.
:avvioautomatico
echo.
%PYEXE% vesta.py avvio-automatico
echo     1.  Installa: VESTA si avvia trenta secondi dopo l'accesso a Windows
echo     2.  Rimuovi: VESTA va avviata manualmente
echo     Invio: nessuna modifica.
echo.
set "AA="
set /p "AA=  Scelta:  "
if "%AA%"=="1" %PYEXE% vesta.py avvio-automatico --installa
if "%AA%"=="2" %PYEXE% vesta.py avvio-automatico --rimuovi
goto fine


:fine
echo.
pause
goto menu
