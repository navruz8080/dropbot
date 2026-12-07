@echo off
setlocal

set "START_BAT=C:\Users\Administrator\Desktop\dropbot\start_all_services.bat"
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT=%STARTUP_DIR%\Dropbot Services.lnk"

if not exist "%START_BAT%" (
  echo ERROR: %START_BAT% not found.
  pause
  exit /b 1
)

echo Creating Startup shortcut...
set "PS_EXE=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS_EXE%" set "PS_EXE=pwsh"

"%PS_EXE%" -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$s = $ws.CreateShortcut('%SHORTCUT%'); " ^
  "$s.TargetPath = '%START_BAT%'; " ^
  "$s.WorkingDirectory = 'C:\Users\Administrator\Desktop\dropbot'; " ^
  "$s.IconLocation = '%SystemRoot%\System32\shell32.dll,220'; " ^
  "$s.Save();"

if exist "%SHORTCUT%" (
  echo.
  echo SUCCESS: Autostart installed.
  echo Shortcut: %SHORTCUT%
) else (
  echo.
  echo ERROR: Failed to create shortcut.
)

echo.
pause

