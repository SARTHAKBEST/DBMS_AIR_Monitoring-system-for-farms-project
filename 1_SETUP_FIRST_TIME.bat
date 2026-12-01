@echo off
setlocal
title Farm Air Monitor - first-time setup
cd /d "%~dp0"
echo.
echo ==== Farm Air Monitor: first-time setup ====
echo Folder: "%CD%"
if not exist "%~dp0backend\server.py" goto NOT_EXTRACTED
call :FIND_PYTHON
if not defined PY goto NO_PYTHON
echo Python: OK (%PY%)
where npm >nul 2>&1
if errorlevel 1 goto NO_NODE
echo Node.js / npm: OK
echo.
echo [0/3] Installing pyserial - lets the laptop read the ESP32 through the USB cable...
%PY% -m pip install --user --disable-pip-version-check -q pyserial
if errorlevel 1 echo  WARNING: pyserial could not be installed - check internet. USB mode needs it, Wi-Fi mode still works.
echo.
echo [1/3] Installing the dashboard packages (1-3 minutes, needs internet)...
cd /d "%~dp0frontend"
call npm install --no-audit --no-fund
if errorlevel 1 goto NPM_FAILED
echo.
echo [2/3] Building the dashboard...
call npm run build
if errorlevel 1 goto NPM_FAILED
echo.
echo [3/3] Creating backend\.env (settings) and the database...
cd /d "%~dp0backend"
%PY% -c "import config, database; database.init_db(); print('OK - DEVICE_KEY =', config.DEVICE_KEY)"
if errorlevel 1 goto PY_FAILED
echo.
echo ============================================================
echo  SETUP DONE.
echo  Notepad now opens backend\.env :
echo   - PRIVATE zip: your OpenAI key is already there, just close Notepad.
echo   - otherwise paste your key after OPENAI_API_KEY=  and Save.
echo  Next: double-click 8_ALLOW_FIREWALL.bat, then 2_START_PROJECT.bat
echo ============================================================
start "" notepad "%~dp0backend\.env"
goto END

:NO_NODE
echo.
echo  PROBLEM: Node.js (npm) was not found.
echo  FIX: install the LTS version from https://nodejs.org , RESTART the PC,
echo       then double-click this file again.
goto END

:NPM_FAILED
echo.
echo  PROBLEM: npm failed (read the red messages above).
echo  FIX: check the internet connection, move the folder to a short path like C:\FarmAir,
echo       then double-click this file again. Or run 0_CHECK_MY_PC.bat and send check_report.txt.
goto END

:PY_FAILED
echo.
echo  PROBLEM: Python could not create the settings/database (read the message above).
echo  FIX: run 0_CHECK_MY_PC.bat and send check_report.txt.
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
