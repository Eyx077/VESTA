@echo off
chcp 65001 >nul
title Project VESTA - installazione profilo POTENZA
echo.
echo   PROJECT VESTA - installazione per PC con GPU NVIDIA
echo   --------------------------------------------------
echo   Include PyTorch con CUDA: circa 2,5 GB, ci vuole pazienza.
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
echo.
echo   [1/3] PyTorch con CUDA 12.1...
%PYEXE% -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
if errorlevel 1 (
    echo.
    echo   [!] Installazione di PyTorch fallita. Vedi l'errore sopra.
    pause
    exit /b 1
)
echo.
echo   [2/3] Resto delle dipendenze...
%PYEXE% -m pip install -r requisiti-potenza.txt
if errorlevel 1 (
    echo.
    echo   [!] Installazione fallita. Vedi l'errore sopra.
    pause
    exit /b 1
)
echo.
echo   [3/3] Pesi del rilevatore (Pyronear)...
%PYEXE% -m strumenti.setup --scarica --tutto
if errorlevel 1 (
    echo.
    echo   [!] Scaricamento dei pesi fallito. Vedi l'errore sopra.
    pause
    exit /b 1
)
echo.
%PYEXE% avvia.py --diagnostica
echo.
echo   Fatto. Avvia con avvia.bat
echo.
pause
