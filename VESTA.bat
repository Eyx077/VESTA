@echo off
chcp 65001 >nul
title Project VESTA
cd /d "%~dp0"

rem ============================================================================
rem  Project VESTA - l'unico file da aprire.
rem
rem  Prima ce n'erano sette. Chi doveva usare VESTA in sede doveva sapere
rem  QUALE cliccare, e non era mai ovvio. Adesso si apre questo e si sceglie
rem  un numero.
rem
rem  DUE REGOLE PER CHI TOCCA QUESTO FILE
rem  1. Va salvato con fine riga CRLF (Windows). Con i fine riga Unix cmd
rem     spezza i blocchi fra parentesi ed esegue pezzi di riga come comandi.
rem  2. Solo caratteri ASCII qui dentro. Niente accenti, niente trattini
rem     lunghi, niente caratteri di disegno: il parser di cmd li taglia a
rem     meta' e il file smette di funzionare in modi incomprensibili.
rem     (L'italiano con gli accenti va bene nell'output di Python, non qui.)
rem ============================================================================

rem --- trova un Python vero ---------------------------------------------------
rem  Su Windows 'python' sul PATH e' spesso lo stub del Microsoft Store: un file
rem  da zero byte che risponde a 'where python' ma non esegue niente e apre lo
rem  Store. Va riconosciuto ed escluso, altrimenti ogni comando fallisce con un
rem  errore che non spiega nulla.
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
    echo   [!] Python non trovato, oppure sul PATH c'e' solo lo stub del
    echo       Microsoft Store, che non conta: risponde ma non esegue nulla.
    echo.
    echo       Installalo da python.org spuntando "Add Python to PATH",
    echo       oppure da un terminale:  winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)

rem --- se sono stati passati argomenti, si va diretti -------------------------
if not "%~1"=="" (
    %PYEXE% vesta.py %*
    exit /b %errorlevel%
)

:menu
cls
echo.
echo   ============================================================
echo     PROJECT VESTA - rilevamento precoce di incendi boschivi
echo   ============================================================
echo.
echo     SORVEGLIANZA
echo       1.  Avvia VESTA
echo       2.  Dimostrazione su un incendio vero (senza telecamera)
echo.
echo     PREPARAZIONE
echo       3.  Installa o aggiorna
echo       4.  Scarica i pesi del modello
echo       5.  Scarica gli incendi veri per la dimostrazione
echo       6.  Avvio automatico: che riparta da sola dopo un blackout
echo.
echo     VERIFICA
echo       7.  Collauda: misura ritardo e falsi allarmi
echo       8.  Diagnostica: cosa c'e' e cosa manca
echo       9.  Prove automatiche
echo      10.  Scatola nera: cosa e' stato detto e fatto
echo.
echo     0.  Esci
echo.
set "SCELTA="
set /p "SCELTA=  Scegli e premi Invio:  "

if "%SCELTA%"=="1" ( %PYEXE% vesta.py avvia & goto fine )
if "%SCELTA%"=="2" goto dimostrazione
if "%SCELTA%"=="3" ( %PYEXE% vesta.py installa & goto fine )
if "%SCELTA%"=="4" ( %PYEXE% vesta.py dati --scarica & goto fine )
if "%SCELTA%"=="5" ( %PYEXE% vesta.py dati --figlib & goto fine )
if "%SCELTA%"=="6" goto avvioauto
if "%SCELTA%"=="7" goto collaudo
if "%SCELTA%"=="8" ( %PYEXE% vesta.py diagnostica & goto fine )
if "%SCELTA%"=="9" ( %PYEXE% vesta.py prove & goto fine )
if "%SCELTA%"=="10" ( %PYEXE% vesta.py scatola --apri & goto fine )
if "%SCELTA%"=="0" exit /b 0
goto menu

rem --- dimostrazione ---------------------------------------------------------
rem Rigioca un incendio vero della raccolta FIgLib (HPWREN / UC San Diego)
rem alla stessa cadenza della telecamera, un fotogramma al minuto, ma con il
rem tempo accelerato: ottanta minuti d'incendio stanno in poco piu' di un
rem minuto reale, cioe' dentro una riunione.
:dimostrazione
echo.
%PYEXE% vesta.py dimostra --elenco
echo   Invio = il primo della lista.
set "SEQ="
set /p "SEQ=  Quale incendio:  "
if "%SEQ%"=="" (
    %PYEXE% vesta.py dimostra
) else (
    %PYEXE% vesta.py dimostra --sequenza "%SEQ%"
)
goto fine


rem --- avvio automatico ------------------------------------------------------
rem Prima dice com'e' adesso, poi chiede. Si usa una volta sola, ma chi riapre
rem la voce per curiosita' non deve rischiare di disinstallarlo premendo Invio.
:avvioauto
echo.
%PYEXE% vesta.py avvio
echo     1.  Installa: VESTA parte da sola trenta secondi dopo l'accesso
echo     2.  Togli: torna a partire solo a mano
echo     Invio per lasciare le cose come stanno.
echo.
set "AA="
set /p "AA=  Scegli:  "
if "%AA%"=="1" %PYEXE% vesta.py avvio --installa
if "%AA%"=="2" %PYEXE% vesta.py avvio --rimuovi
goto fine


:collaudo
echo.
echo   Serve una cartella di immagini, una per minuto, in ordine di nome.
set "CARTELLA="
set /p "CARTELLA=  Cartella con l'incendio:  "
set "MINUTO="
set /p "MINUTO=  A quale fotogramma inizia (Invio = deducilo dai nomi):  "
if "%MINUTO%"=="" (
    %PYEXE% vesta.py collauda --incendio "%CARTELLA%" --ignizione auto
) else (
    %PYEXE% vesta.py collauda --incendio "%CARTELLA%" --ignizione %MINUTO%
)
goto fine

:fine
echo.
pause
goto menu
