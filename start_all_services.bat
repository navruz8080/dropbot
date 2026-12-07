@echo off
setlocal
chcp 65001 >nul

REM === Absolute paths ===
set "DROPBOT_DIR=C:\Users\Administrator\Desktop\dropbot"
set "WORKERBOT_DIR=C:\Users\Administrator\Desktop\workerbot vol 1.1"
set "PYTHON_EXE=python"
set "UVICORN_EXE=python -m uvicorn"
set "HTTP_EXE=python -m http.server"

REM Refresh PATH (cloudflared ставится в Program Files или Program Files (x86))
set "PATH=%PATH%;C:\Program Files\cloudflared;C:\Program Files (x86)\cloudflared"

echo.
echo [1/7] Starting DropBot user bot...
start "DropBot - User Bot" cmd /k "cd /d "%DROPBOT_DIR%" && %PYTHON_EXE% bot.py"

echo [2/7] Starting DropBot Mini App API (127.0.0.1:8080)...
start "DropBot - MiniApp API" cmd /k "cd /d "%DROPBOT_DIR%" && %UVICORN_EXE% webapp.main:app --host 127.0.0.1 --port 8080"

echo [3/7] Starting DropBot Mini App frontend SPA (127.0.0.1:4173)...
start "DropBot - MiniApp Frontend" cmd /k "cd /d "%DROPBOT_DIR%" && %PYTHON_EXE% serve_frontend.py"

echo [4/7] Starting Drop public site (127.0.0.1:4174)...
start "DropBot - Public Site" cmd /k "cd /d "%DROPBOT_DIR%\site" && %PYTHON_EXE% serve_site.py"

echo [5/7] Starting WorkerBot...
start "WorkerBot - Staff Bot" cmd /k "cd /d "%WORKERBOT_DIR%" && %PYTHON_EXE% bot.py"

echo [6/7] Starting Worker web site (0.0.0.0:8000)...
start "WorkerBot - Staff Web" cmd /k "cd /d "%WORKERBOT_DIR%" && %PYTHON_EXE% run_web.py"

echo [7/7] Starting Cloudflare tunnel...
set "CLOUDFLARED_EXE=C:\Program Files (x86)\cloudflared\cloudflared.exe"
if not exist "%CLOUDFLARED_EXE%" set "CLOUDFLARED_EXE=C:\Program Files\cloudflared\cloudflared.exe"
start "Cloudflared - drop-miniapp" cmd /k ""%CLOUDFLARED_EXE%" tunnel run drop-miniapp"

echo.
echo All services were started in separate terminal windows.
echo Close this window if everything looks good.
echo.
pause

