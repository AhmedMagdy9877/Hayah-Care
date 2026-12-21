@echo off
chcp 65001 >nul
title Aman Care - Home Nursing & Patient Care Platform
cd /d "%~dp0"

echo ========================================================
echo   Aman Care (أمان كير) - Starting Server
echo ========================================================

REM 1. Pick Python (prefer local .venv)
set "PY=python"
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
) else (
    echo [1/4] Creating Python virtual environment (.venv)...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python is not installed or not in PATH.
        echo Please install Python 3.11+ from https://www.python.org/downloads/
        pause
        exit /b 1
    )
    set "PY=.venv\Scripts\python.exe"
    echo [2/4] Installing required packages...
    "%PY%" -m pip install --upgrade pip
    "%PY%" -m pip install -r requirements.txt
)

REM 2. Ensure .env exists
if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
        echo.
        echo NOTICE: Created .env from .env.example.
        echo Please configure DATABASE_URL, REDIS_URL, and SECRET_KEY inside .env then run start.bat again.
        pause
        exit /b 1
    )
)

REM 3. Start local Docker containers if Docker is installed and containers exist
where docker >nul 2>&1
if not errorlevel 1 (
    docker start hayah-phase1-pg hayah-phase1-redis >nul 2>&1
)

REM 4. Apply latest database migrations
echo [3/4] Running database migrations...
"%PY%" -m alembic upgrade head
if errorlevel 1 (
    echo.
    echo WARNING: Database migration failed. Check that PostgreSQL is running and DATABASE_URL in .env is correct.
    pause
    exit /b 1
)

REM 5. Open browser after short delay and start FastAPI (Backend + Frontend on ONE port)
echo [4/4] Starting Aman Care server on http://127.0.0.1:8000 ...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000/"
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
