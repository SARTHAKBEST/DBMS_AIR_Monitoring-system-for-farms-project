@echo off
setlocal
title Farm Air Monitor - allow ESP32 through the firewall
net session >nul 2>&1
if errorlevel 1 goto ELEVATE
echo.
echo ==== Allowing the ESP32 to reach this laptop (Windows Firewall) ====
netsh advfirewall firewall delete rule name="Farm Air Monitor dashboard (TCP 8000)" >nul 2>&1
netsh advfirewall firewall delete rule name="Farm Air Monitor ESP32 discovery (UDP 47800)" >nul 2>&1
netsh advfirewall firewall add rule name="Farm Air Monitor dashboard (TCP 8000)" dir=in action=allow protocol=TCP localport=8000 profile=any
netsh advfirewall firewall add rule name="Farm Air Monitor ESP32 discovery (UDP 47800)" dir=in action=allow protocol=UDP localport=47800 profile=any
netsh advfirewall firewall show rule name="Farm Air Monitor dashboard (TCP 8000)" >nul 2>&1
if errorlevel 1 goto FAILED
echo.
echo  DONE. The ESP32 can now reach this laptop (TCP 8000 + UDP 47800, Private and Public Wi-Fi).
goto END

:ELEVATE
echo.
echo  Windows will ask "Do you want to allow this app to make changes?" - click YES.
set "FARM_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:FARM_BAT -Verb RunAs"
if errorlevel 1 goto NO_ADMIN
echo  A new window opened with administrator rights. You can close this one.
goto END

:NO_ADMIN
echo.
echo  PROBLEM: administrator permission was not given.
echo  FIX: right-click 8_ALLOW_FIREWALL.bat and choose "Run as administrator".
goto END

:FAILED
echo.
echo  PROBLEM: the firewall rules could not be added.
echo  FIX: right-click 8_ALLOW_FIREWALL.bat and choose "Run as administrator".
goto END

:END
echo.
pause
endlocal
exit /b
