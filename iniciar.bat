@echo off
rem Doble clic para abrir la pagina en este equipo.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -c "import flask, psycopg, tzdata" 2>nul || ".venv\Scripts\python.exe" -m pip install -r requirements.txt
start "" /b ".venv\Scripts\python.exe" -c "import time,webbrowser; time.sleep(3); webbrowser.open('http://localhost:5000')"
echo Pagina abierta en http://localhost:5000  -  cierra esta ventana para apagarla.
".venv\Scripts\python.exe" app.py
pause
