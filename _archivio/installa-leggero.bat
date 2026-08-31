@echo off
chcp 65001 >nul
title Project VESTA - installazione profilo LEGGERO
echo.
echo   PROJECT VESTA - installazione per PC senza GPU
echo   ---------------------------------------------
echo   Nessun PyTorch: circa 70 MB in tutto.
echo.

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
    echo   [!] Python non trovato ^(oppure sul PATH c'e' solo lo stub del
    echo       Microsoft Store, che non conta: risponde ma non esegue nulla^).
    echo       Installa Python 3.10+ da python.org, spuntando "Add Python to PATH",
    echo       oppure da un terminale: winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)
echo   Interprete: %PYEXE%
echo.

%PYEXE% -m pip install --upgrade pip
if errorlevel 1 (
    echo.
    echo   [!] Aggiornamento di pip fallito. Vedi l'errore sopra.
    pause
    exit /b 1
)
%PYEXE% -m pip install -r requisiti-leggero.txt
if errorlevel 1 (
    echo.
    echo   [!] Installazione fallita. Vedi l'errore sopra.
    pause
    exit /b 1
)
echo.
echo   Scarico i pesi del rilevatore (Pyronear, ~25 MB)...
%PYEXE% -m strumenti.setup --scarica --backend onnx
if errorlevel 1 (
    echo.
    echo   [!] Scaricamento dei pesi fallito. Vedi l'errore sopra.
    pause
    exit /b 1
)
echo.
echo   Fatto. Avvia con avvia.bat
echo.
pause
