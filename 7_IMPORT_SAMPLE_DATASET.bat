@echo off
setlocal
title Farm Air Monitor - import dataset
cd /d "%~dp0"
echo.
echo ==== Farm Air Monitor: import dataset ====
echo Folder: "%CD%"
if not exist "%~dp0backend\server.py" goto NOT_EXTRACTED
call :FIND_PYTHON
if not defined PY goto NO_PYTHON
cd /d "%~dp0backend"
if "%~1"=="" goto SAMPLE
echo Importing your file: %1
%PY% import_dataset.py "%~1" --keep-dates
goto END
:SAMPLE
%PY% import_dataset.py
goto END

:NOT_EXTRACTED
echo.
echo  PROBLEM: the project folders are not next to this file.
echo  You probably double-clicked it INSIDE the ZIP file.
echo  FIX: close this window, right-click the ZIP, choose "Extract All...",
echo       open the extracted Farm_Air_Monitor folder and double-click this file there.
goto END

:NO_PYTHON
echo.
echo  PROBLEM: Python 3.10 or newer was not found.
echo  FIX: install Python from https://www.python.org/downloads/
echo       and TICK the box "Add python.exe to PATH" on the first install screen.
echo       Then close this window and double-click this file again.
goto END

:END
echo.
pause
endlocal
exit /b

:FIND_PYTHON
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto :eof
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PY=python"
goto :eof
