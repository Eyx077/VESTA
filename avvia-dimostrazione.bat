@echo off
rem Compatibilita': l'ingresso vero e' VESTA.bat.
rem
rem NOTA: con i pesi veri scaricati questa dimostrazione non produce allerte.
rem La scena sintetica e' una macchia grigia disegnata a mano, e il modello --
rem addestrato su fumo vero ripreso da torri di avvistamento -- non la
rem riconosce, nemmeno abbassando la soglia. Non e' un guasto: e' il modello
rem che fa il suo mestiere. Per vedere VESTA rilevare davvero, usa
rem "Collauda" dal menu di VESTA.bat con delle foto reali.
cd /d "%~dp0"
call VESTA.bat avvia --sorgente sintetica %*
