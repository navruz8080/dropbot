@echo off
setlocal
chcp 65001 >nul

set "SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Dropbot Services.lnk"

if exist "%SHORTCUT%" (
  del /f /q "%SHORTCUT%"
  echo Autostart shortcut removed.
) else (
  echo Autostart shortcut not found.
)

echo.
pause

