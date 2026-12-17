@echo off
rem Double-cliquer pour mettre a jour le serveur (bibliotheques seulement).
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
  echo Installez d'abord le projet ^(MODE_D_EMPLOI.md, partie B^).
  pause
  exit /b 1
)
%PY% mettre_a_jour_les_dependances.py %*
echo.
pause
