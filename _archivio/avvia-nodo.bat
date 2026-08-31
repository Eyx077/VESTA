@echo off
chcp 65001 >nul
title Project VESTA - nodo di cattura
cd /d "%~dp0"

rem ---- DA MODIFICARE -------------------------------------------------------
set TELECAMERA=rtsp://utente:password@192.168.1.50:554/stream1
set CENTRALE=http://192.168.1.100:8321
set NOME=VAB C.M. - tetto sede
set CHIAVE=cambiami
rem --------------------------------------------------------------------------

python -m strumenti.nodo --sorgente "%TELECAMERA%" --centrale "%CENTRALE%" --nome "%NOME%" --chiave "%CHIAVE%"
pause
