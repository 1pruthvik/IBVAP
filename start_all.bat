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
start "IBVAP Backend" cmd /k "python -m uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000 --reload"

echo [*] Step 2: Starting React 3D Command & Control Dashboard on port 3000...
start "IBVAP Dashboard" cmd /k "npm --prefix apps/dashboard run dev"

echo [*] Step 3: Starting IBVAP Real-Time Multi-Camera Edge AI Pipeline...
start "IBVAP Edge AI Pipeline" cmd /k "python scripts/run_pipeline.py"

echo.
echo =================================================================
echo [!] All IBVAP Services are Live and Streaming!
echo     - Dashboard:  http://localhost:3000/
echo     - API Docs:   http://localhost:8000/docs
echo     - Health:     http://localhost:8000/health
echo     - WebSocket:  ws://localhost:8000/ws/events
echo =================================================================
echo.
echo Opening browser to http://localhost:3000/ ...
start http://localhost:3000/
echo.
echo Press any key to close this launcher window (services keep running)...
pause > nul
