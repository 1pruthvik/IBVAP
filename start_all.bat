@echo off
TITLE IBVAP - Intelligent Border Video Analytics Platform
COLOR 0A

echo =================================================================
echo   IBVAP - INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM
echo   SIH 2026 - Problem Statement PS 26187 ^| Team Infinite Horizons
echo =================================================================
echo.
echo [*] Checking Python environment...
python --version
if errorlevel 1 (
    echo [!] Python is not found in PATH. Please install Python 3.10+.
    pause
    exit /b 1
)

echo.
echo [*] Step 1: Starting IBVAP FastAPI Backend Server on port 8000...
start "IBVAP Backend" cmd /k "uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000 --reload"

echo [*] Step 2: Starting IBVAP Edge Video & Threat Pipeline...
start "IBVAP Edge Pipeline" cmd /k "python scripts/run_pipeline.py"

echo.
echo =================================================================
echo [!] IBVAP Services are launching!
echo     - API Docs: http://localhost:8000/docs
echo     - Health:   http://localhost:8000/health
echo     - WebSocket: ws://localhost:8000/ws/events
echo =================================================================
echo.
echo Press any key to exit this launcher window (services keep running)...
pause > nul
