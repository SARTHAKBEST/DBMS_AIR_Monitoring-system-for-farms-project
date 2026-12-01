@echo off
REM ===== Lets the ESP32 reach the dashboard through the Windows Firewall (run once) =====
REM Asks for administrator permission (click "Yes"). Works on Private AND Public Wi-Fi profiles
REM (Windows often marks phone hotspots as "Public", which blocks the ESP32).
net session >nul 2>&1
if errorlevel 1 (
  echo Asking for administrator permission...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
netsh advfirewall firewall delete rule name="Farm Air Monitor dashboard (TCP 8000)" >nul 2>&1
netsh advfirewall firewall delete rule name="Farm Air Monitor ESP32 discovery (UDP 47800)" >nul 2>&1
netsh advfirewall firewall add rule name="Farm Air Monitor dashboard (TCP 8000)" dir=in action=allow protocol=TCP localport=8000 profile=any
netsh advfirewall firewall add rule name="Farm Air Monitor ESP32 discovery (UDP 47800)" dir=in action=allow protocol=UDP localport=47800 profile=any
echo.
echo Done. The ESP32 can now reach this laptop (TCP 8000 + UDP 47800).
pause
