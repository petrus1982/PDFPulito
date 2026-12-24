@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Installa Python 3.12 a 64 bit da python.org, poi riprova.
    pause
    exit /b 1
  )
  py -3.12 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\deps-ok" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo ok> ".venv\deps-ok"
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Errore: verifica Python, connessione iniziale e messaggi sopra.
pause
exit /b 1
