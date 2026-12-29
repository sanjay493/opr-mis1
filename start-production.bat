@echo off
rem Starts the SAIL MIS application in production mode, reachable across the LAN.
rem Backend : FastAPI (uvicorn) on http://0.0.0.0:8082 (proxied via the frontend)
rem Frontend: Next.js production server on http://0.0.0.0:80, launched through
rem           frontend/server.js (a custom server — forwards each visitor's
rem           real IP to the backend as x-forwarded-for, since Next's own
rem           rewrite proxy doesn't). Port comes from the PORT env var below,
rem           not a CLI flag - server.js doesn't parse argv.
rem
rem Browsers only talk to port 80; the Next.js server proxies /api/* to the
rem backend locally, so no firewall rule for port 8082 is needed.
rem Rebuild the frontend after any code change with:  cd frontend && npm run build
rem
rem "start-production.bat hidden" starts both servers without windows, logging
rem to backend\uvicorn_out.log and frontend\frontend_out.log. The automatic
rem start at boot uses it - see install-autostart.ps1.

cd /d "%~dp0"

rem Enable the versioned git hooks (.githooks\pre-commit warns when a commit
rem touches files that control the PDF layout - see
rem backend\docs\PDF_LAYOUT_GUARDRAILS.md). Git doesn't copy this setting
rem between clones, so it's (re)applied here on every start; harmless if set.
git config core.hooksPath .githooks >nul 2>&1

rem Keep the hidden-mode logs from growing without bound: any log over 5 MB
rem is moved aside (one .old generation kept) before the servers reopen it.
for %%F in ("%~dp0backend\uvicorn_out.log" "%~dp0frontend\frontend_out.log") do (
  if exist "%%~F" if %%~zF GTR 5242880 move /y "%%~F" "%%~F.old" >nul 2>&1
)

echo Stopping any process already using ports 8082 and 80...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8082" ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":80 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000" ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1

echo Checking MySQL server...
tasklist /FI "IMAGENAME eq mysqld.exe" | findstr /I "mysqld.exe" >nul
if errorlevel 1 (
  echo MySQL not running - starting it...
  call "%~dp0backend\scripts\start_mysql.bat"
) else (
  echo MySQL already running.
)

rem Every venv tool runs as "venv\Scripts\python.exe -m <tool>", never through its
rem pip-generated launcher (uvicorn.exe, pip.exe, playwright.exe): those launchers
rem are unsigned and this machines Device Guard policy blocks them, while
rem python.exe itself is signed by the Python Software Foundation.
rem
rem Keeps this machine's venv/Chromium build in sync with whatever's
rem committed (backend\requirements.txt is pinned to exact versions) -
rem unpinned/drifted versions across machines is what used to cause the
rem same report to render with a different layout and take different
rem time to generate on different PCs. Cheap no-op when already in sync
rem (pip/playwright both skip anything already satisfied), so safe to run
rem on every startup rather than relying on remembering to do it by hand
rem after a `git pull`.
echo Syncing backend Python dependencies to the pinned versions...
call "%~dp0backend\venv\Scripts\python.exe" -m pip install -r "%~dp0backend\requirements.txt"
if errorlevel 1 (
  echo WARNING: pip install failed - continuing with whatever is already installed.
  echo   Run manually:  backend\venv\Scripts\python -m pip install -r backend\requirements.txt
)

echo Syncing Playwright's Chromium build to match...
call "%~dp0backend\venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 (
  echo WARNING: playwright install failed - continuing with whatever Chromium build is already cached.
  echo   Run manually:  backend\venv\Scripts\python -m playwright install chromium
)

if /i "%~1"=="hidden" goto hidden

echo Starting FastAPI backend on port 8082...
start "MIS Backend (8082)" cmd /k "cd /d %~dp0backend && venv\Scripts\python.exe main.py"

echo Starting Next.js production server on port 80...
start "MIS Frontend (80)" cmd /k "cd /d %~dp0frontend && set PORT=80 && npm start"

echo.
echo Both servers launching in separate windows.
echo Open the app at:  http://10.135.5.15
echo Close those windows (or Ctrl+C in them) to stop the servers.
exit /b 0

:hidden
rem Output goes to a file here, where Python would otherwise use the Windows
rem code page and fail on characters such as the rupee sign.
set PYTHONIOENCODING=utf-8
set PYTHONUNBUFFERED=1
cd /d "%~dp0backend"
start "" /b cmd /c "venv\Scripts\python.exe main.py > uvicorn_out.log 2>&1"
cd /d "%~dp0frontend"
set PORT=80
start "" /b cmd /c "npm start > frontend_out.log 2>&1"
exit /b 0
