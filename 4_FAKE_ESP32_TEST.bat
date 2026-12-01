@echo off
REM Pretends to be the ESP32 (sends a reading every 3 s). Start 2_START_PROJECT.bat first. Close this window to stop.
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% fake_esp.py
pause
