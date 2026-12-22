@echo off
rem Instala lo necesario la primera vez y abre el programa en su ventana.
cd /d "%~dp0"
python --version >nul 2>&1 || (echo Instala Python 3.10 o superior desde python.org y marca "Add Python to PATH". & pause & exit /b 1)
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || (pause & exit /b 1)
.venv\Scripts\python escritorio.py
