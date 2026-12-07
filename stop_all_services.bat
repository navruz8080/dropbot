@echo off
setlocal
chcp 65001 >nul

echo Stopping service windows by title...

for %%T in (
  "DropBot - User Bot"
  "DropBot - MiniApp API"
  "DropBot - MiniApp Frontend"
  "WorkerBot - Staff Bot"
  "WorkerBot - Staff Web"
  "Cloudflared - drop-miniapp"
) do (
  taskkill /FI "WINDOWTITLE eq %%~T" /T /F >nul 2>&1
)

echo.
echo Done. If anything is still running, close it manually.
echo.
pause

