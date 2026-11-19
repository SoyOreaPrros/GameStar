@echo off
rem GameStar - Computadora del LOCAL 2 (caja de la Sucursal 2, se conecta al servidor del local 1)
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "GAMESTAR_CONFIG=%~dp0config.local2.ini"
"%PY%" -m gamestar
