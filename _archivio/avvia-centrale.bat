@echo off
chcp 65001 >nul
title Project VESTA - centrale
cd /d "%~dp0"
echo   Modo centrale: riceve i fotogrammi dai nodi e li analizza.
echo   Visibile agli altri PC della rete.
echo.
python avvia.py --modo centrale --lan
if errorlevel 1 pause
