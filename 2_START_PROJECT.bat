@echo off
REM ===== Farm Air Monitor - double-click to start (keep this window open) =====
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
if not exist "..\frontend\dist\index.html" (
  echo The dashboard is not built yet. Double-click 1_SETUP_FIRST_TIME.bat first.
  pause & exit /b 1
)
REM open the dashboard in the browser 3 seconds after the server starts
start "" cmd /c "timeout /t 3 >nul & start http://localhost:8000"
%PY% server.py
pause
