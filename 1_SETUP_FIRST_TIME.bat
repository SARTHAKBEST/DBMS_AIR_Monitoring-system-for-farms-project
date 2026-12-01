@echo off
REM ===== Farm Air Monitor - run this ONCE (double-click) =====
cd /d "%~dp0"
echo.
echo === Farm Air Monitor: first-time setup ===
where py >nul 2>nul && (set PY=py) || (set PY=python)
%PY% --version
if errorlevel 1 (
  echo Python is not installed. Install it from python.org and tick "Add python.exe to PATH".
  pause & exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
  echo Node.js is not installed. Install the LTS version from nodejs.org, then run this file again.
  pause & exit /b 1
)
echo.
echo [1/3] Installing the React dashboard packages (about 1 minute)...
cd frontend
call npm install
if errorlevel 1 ( pause & exit /b 1 )
echo.
echo [2/3] Building the React dashboard...
call npm run build
if errorlevel 1 ( pause & exit /b 1 )
cd ..\backend
echo.
echo [3/3] Creating backend\.env (your secret settings) and the database...
%PY% -c "import config, database; database.init_db(); print('DEVICE_KEY for the ESP32 =', config.DEVICE_KEY)"
echo.
echo ============================================================
echo  Setup done!
echo  Notepad opens backend\.env now: paste your OpenAI key after
echo  OPENAI_API_KEY=   then SAVE and close Notepad.
echo  (If the key is already there, just close Notepad.)
echo ============================================================
notepad .env
pause
