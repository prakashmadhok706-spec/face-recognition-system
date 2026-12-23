@echo off
title CoopSync AI - SIH 2026 Enterprise ERP Launcher
color 0A

echo ======================================================================
echo    CoopSync AI - Cooperative ERP, Biometrics ^& Employment Ecosystem
echo    Smart India Hackathon 2026 - Problem Statement: SIH26087
echo ======================================================================
echo.

cd /d "%~dp0"

if not defined APP_ENV set "APP_ENV=development"

:: ----------------------------------------------------------------------
:: Prefer the project environment. Child processes inherit PATH and APP_ENV.
setlocal
if exist "%~dp0.venv\Scripts\python.exe" set "PATH=%~dp0.venv\Scripts;%PATH%"
set "PY_CMD=python"
python -c "import bcrypt, jwt, sqlalchemy, fastapi, cv2, sklearn, reportlab, qrcode, uvicorn; from cv2 import face" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Install backend dependencies with the following commands:
    echo python -m venv .venv
    echo .venv\Scripts\python -m pip install -r CoopSyncAI\backend\requirements.txt
    pause
    exit /b 1
)
echo [OK] Selected Python Environment: %PY_CMD% (APP_ENV=%APP_ENV%)

:: ----------------------------------------------------------------------
:: 2. Pre-flight Environment, Database ^& Modular App Check
:: ----------------------------------------------------------------------
if not exist "CoopSyncAI\backend\.env" (
    if exist "CoopSyncAI\backend\.env.example" (
        echo [!] Notice: CoopSyncAI\backend\.env not found. Using development defaults.
        echo     Copy CoopSyncAI\backend\.env.example to .env to configure API keys.
    )
)

echo [*] Verifying database schema and modular FastAPI app...
%PY_CMD% -c "import sys; sys.path.insert(0, r'CoopSyncAI\backend'); import database; database.init_db(); from main import app; print('[OK] Database and FastAPI app verified.')"
if %errorlevel% neq 0 (
    echo [ERROR] Backend pre-flight check failed! Please check Python dependencies.
    pause
    exit /b 1
)

:: ----------------------------------------------------------------------
:: 3. Start FastAPI Backend Server (Port 8000)
:: ----------------------------------------------------------------------
echo.
echo [1/3] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "CoopSync Backend (FastAPI)" cmd /k "cd /d ""%~dp0CoopSyncAI\backend"" && %PY_CMD% -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

echo [*] Waiting for Backend /api/health to become ready...
call :wait_ready http://127.0.0.1:8000/api/health
if errorlevel 1 exit /b 1

:: ----------------------------------------------------------------------
:: 4. Start React Vite Frontend (Port 5173)
:: ----------------------------------------------------------------------
echo.
echo [2/3] Starting React 19 + Vite Frontend on http://localhost:5173 ...
if not exist "CoopSyncAI\frontend\node_modules" (
    echo [*] Installing frontend npm packages first...
    cmd /c "npm --prefix CoopSyncAI\frontend install"
)
start "CoopSync Frontend (React Vite)" cmd /k "cd /d ""%~dp0CoopSyncAI\frontend"" && npm run dev -- --strictPort"

call :wait_ready http://localhost:5173
if errorlevel 1 exit /b 1

:: ----------------------------------------------------------------------
:: 5. Launch Browser
:: ----------------------------------------------------------------------
echo.
echo [3/3] Launching web application in browser...
start http://localhost:5173

echo.
echo ======================================================================
echo    CoopSync AI Ecosystem is now active!
echo.
echo    - Frontend Portal:    http://localhost:5173
echo    - Backend API Docs:   http://127.0.0.1:8000/docs
echo    - API Health Check:   http://127.0.0.1:8000/api/health
echo    - Architecture Guide: CoopSyncAI\ARCHITECTURE.md
echo ======================================================================
echo.
pause
exit /b 0

:wait_ready
for /l %%i in (1,1,45) do (
    curl.exe --silent --fail --max-time 2 "%~1" >nul && exit /b 0
    timeout /t 1 /nobreak >nul
)
echo [ERROR] %~1 did not respond. Check the server window.
pause
exit /b 1
