@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -I "%~dp0reset_coopsync.py"
set "RESULT=%errorlevel%"
echo.
pause
exit /b %RESULT%
