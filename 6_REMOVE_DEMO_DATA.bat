@echo off
REM Deletes only the pretend DEMO-... and SAMPLE-... data. Your real ESP32 readings stay.
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% seed_demo.py --remove
%PY% import_dataset.py --remove
pause
