@echo off
rem Lancement du journal en un double-clic (Windows).
rem La premiere fois, l'environnement Python est cree et les dependances
rem installees ; ensuite le journal demarre directement.
title Bullet Journal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto lancer

where python >nul 2>nul
if errorlevel 1 (
    echo Python est introuvable.
    echo Installez-le depuis https://www.python.org/downloads/
    echo en cochant "Add python.exe to PATH", puis relancez ce fichier.
    pause
    exit /b 1
)

echo Premiere installation, une minute environ...
python -m venv .venv
if errorlevel 1 goto echec
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -e ".[web]"
if errorlevel 1 goto echec

:lancer
".venv\Scripts\python.exe" -m bujo.web.launcher
if errorlevel 1 pause
exit /b 0

:echec
echo L'installation a echoue. Le message d'erreur est affiche ci-dessus.
pause
exit /b 1
