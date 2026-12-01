@echo off
setlocal
title Farm Air Monitor - dashboard server
cd /d "%~dp0"
echo.
echo ==== Farm Air Monitor: dashboard server ====
echo Folder: "%CD%"
if not exist "%~dp0backend\server.py" goto NOT_EXTRACTED
call :FIND_PYTHON
if not defined PY goto NO_PYTHON
if not exist "%~dp0frontend\dist\index.html" goto BUILD_FIRST
:BUILT
netstat -ano | findstr /c:":8000 " | findstr /c:"LISTENING" >nul
if not errorlevel 1 goto ALREADY_RUNNING
%PY% -c "import serial" >nul 2>&1
if errorlevel 1 echo Installing pyserial for USB mode - one time only...
if errorlevel 1 %PY% -m pip install --user --disable-pip-version-check -q pyserial
echo Opening http://localhost:8000 in your browser in a few seconds...
start "" /min cmd /c "timeout /t 4 /nobreak >nul & start http://localhost:8000"
cd /d "%~dp0backend"
echo KEEP THIS WINDOW OPEN while you use the dashboard. Close it to stop.
echo.
%PY% server.py
echo.
echo  The server stopped. If you see an error above, take a photo of this window and send it,
echo  or run 0_CHECK_MY_PC.bat and send check_report.txt.
goto END

:BUILD_FIRST
echo The dashboard is not built yet - building it now (first time only)...
where npm >nul 2>&1
if errorlevel 1 goto NO_NODE
cd /d "%~dp0frontend"
call npm install --no-audit --no-fund
if errorlevel 1 goto NO_NODE
call npm run build
if errorlevel 1 goto NO_NODE
cd /d "%~dp0"
goto BUILT

:ALREADY_RUNNING
echo.
echo  The dashboard server is ALREADY running (in another black window).
echo  Opening http://localhost:8000 ...
start http://localhost:8000
goto END

:NO_NODE
echo.
echo  PROBLEM: the dashboard could not be built. Double-click 1_SETUP_FIRST_TIME.bat first
echo  (it needs Node.js from https://nodejs.org and internet).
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
