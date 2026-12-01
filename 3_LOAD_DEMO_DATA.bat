@echo off
REM Adds 24 h of pretend readings for 4 areas (farm, greenhouse, cattle shed, vehicle area)
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% seed_demo.py
pause
