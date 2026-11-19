@echo off
rem GameStar - Computadora del LOCAL 1 (servidor + caja de la Sucursal 1)
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "GAMESTAR_CONFIG=%~dp0config.local1.ini"
start "Servidor GameStar" "%PY%" -m gamestar.servidor
timeout /t 2 /nobreak >nul
"%PY%" -m gamestar
