@echo off
REM Stores the 7-day sample dataset (datasets\farm_air_sample_7days.csv, simulated, 4 areas) in the database.
REM To import your own CSV: drag the .csv file onto this .bat file.
cd /d "%~dp0backend"
where py >nul 2>nul && (set PY=py) || (set PY=python)
if "%~1"=="" (
  %PY% import_dataset.py
) else (
  %PY% import_dataset.py "%~1" --keep-dates
)
pause
