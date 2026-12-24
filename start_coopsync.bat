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
python -c "import bcrypt, jwt, sqlalchemy, fastapi, cv2, sklearn, reportlab, qrcode, uvicorn, yt_dlp; from cv2 import face" >nul 2>&1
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
if errorlevel 1 (
    echo [ERROR] Backend pre-flight check failed! Please check Python dependencies.
    pause
    exit /b 1
)

:: ----------------------------------------------------------------------
:: The helper serializes launches, reuses healthy services, and checks the proxy.
%PY_CMD% -u "%~dp0launch_coopsync.py"
if errorlevel 1 (
    pause
    exit /b 1
)
echo.
echo    - Frontend Portal:    http://localhost:5173
echo    - Backend API Docs:   http://127.0.0.1:8000/docs
echo    - API Health Check:   http://127.0.0.1:8000/api/health
exit /b 0
