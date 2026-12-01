@echo off
REM Runs the automatic backend tests (should end with OK)
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% -m unittest discover -s tests -v
pause
