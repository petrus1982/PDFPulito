@echo off
cd /d "%~dp0"
if not exist "python\python.exe" (
  echo Runtime assente. Estrarre il pacchetto completo.
  pause
  exit /b 1
)
"python\python.exe" -E -s -B diagnostics.py %*
if errorlevel 1 (
  echo Diagnostica non riuscita.
  pause
  exit /b 1
)
pause
