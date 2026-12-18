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
:: 1. Detect Python 3.11 Environment (Core API + Biometrics + ML deps)
:: ----------------------------------------------------------------------
set "PY_CMD="

py -3.11 -c "import sys, bcrypt, jwt, sqlalchemy, fastapi, cv2, sklearn, reportlab, qrcode; sys.exit(0)" >nul 2>nul
if %errorlevel% equ 0 (
    set "PY_CMD=py -3.11"
    goto :PYTHON_FOUND
)

py -3 -c "import sys, bcrypt, jwt, sqlalchemy, fastapi, cv2, sklearn, reportlab, qrcode; sys.exit(0)" >nul 2>nul
if %errorlevel% equ 0 (
    set "PY_CMD=py -3"
    goto :PYTHON_FOUND
)

python -c "import sys, bcrypt, jwt, sqlalchemy, fastapi, cv2, sklearn, reportlab, qrcode; sys.exit(0)" >nul 2>nul
if %errorlevel% equ 0 (
    set "PY_CMD=python"
    goto :PYTHON_FOUND
)

where py >nul 2>nul
if %errorlevel% equ 0 (
    set "PY_CMD=py -3.11"
) else (
    set "PY_CMD=python"
)

:PYTHON_FOUND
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
start "CoopSync Backend (FastAPI)" cmd /k "cd /d ""%~dp0CoopSyncAI\backend"" && set APP_ENV=%APP_ENV% && %PY_CMD% -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

echo [*] Waiting for Backend /api/health to become ready...
%PY_CMD% -c "import time, urllib.request; [time.sleep(1) if i else None for i in range(15) if not (lambda: (urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status == 200))()]" 2>nul
ping 127.0.0.1 -n 3 >nul

:: ----------------------------------------------------------------------
:: 4. Start React Vite Frontend (Port 5173)
:: ----------------------------------------------------------------------
echo.
echo [2/3] Starting React 19 + Vite Frontend on http://localhost:5173 ...
if not exist "CoopSyncAI\frontend\node_modules" (
    echo [*] Installing frontend npm packages first...
    cmd /c "npm --prefix CoopSyncAI\frontend install"
)
start "CoopSync Frontend (React Vite)" cmd /k "cd /d ""%~dp0CoopSyncAI\frontend"" && npm run dev"

ping 127.0.0.1 -n 4 >nul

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
