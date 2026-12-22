@echo off
rem Crea dist\GestorOficios.exe, que funciona sin instalar Python.
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt pyinstaller || (pause & exit /b 1)
.venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --name GestorOficios ^
  --add-data "gestor\templates;gestor\templates" ^
  --add-data "gestor\static;gestor\static" ^
  --add-data "gestor\esquema.sql;gestor" ^
  --collect-all webview escritorio.py
echo.
if exist dist\GestorOficios.exe (echo Listo: dist\GestorOficios.exe) else (echo No se pudo crear. Revisa los mensajes de arriba.)
pause
