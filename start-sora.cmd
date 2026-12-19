@echo off
setlocal
title Velldot ERP

set "PROJECT=%~dp0"
set "PYTHON=%PROJECT%..\.venv\Scripts\python.exe"
set "PYTHONPATH=%PROJECT%"

if not exist "%PYTHON%" (
    echo Python virtual environment not found at "%PYTHON%".
    echo Create it with:
    echo     py -m venv ..\.venv
    echo     ..\.venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

cd /d "%PROJECT%"
"%PYTHON%" scripts\validate_deployment.py --local-start
if errorlevel 1 (
    echo.
    echo Startup validation failed. Review docs\WINDOWS_SERVER_DEPLOYMENT.md.
    pause
    exit /b 1
)

netstat -ano | findstr "127.0.0.1:8000" | findstr "LISTENING" >nul
if not errorlevel 1 (
    echo Velldot ERP is already listening on http://127.0.0.1:8000
    echo Starting a duplicate server has been prevented.
    start "" "http://127.0.0.1:8000/login"
    exit /b 0
)

echo.
echo Velldot ERP is starting at http://127.0.0.1:8000
echo Press Ctrl+C to stop the server.
echo.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8000/login'"
"%PYTHON%" -m waitress --listen=127.0.0.1:8000 --threads=8 --channel-timeout=120 config.wsgi:application

pause
