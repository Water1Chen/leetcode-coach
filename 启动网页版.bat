@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_web.ps1"
echo.
echo The server has stopped or failed to start.
echo Read the message above, then press any key to close this window.
pause >nul
