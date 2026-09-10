# IBVAP Master 1-Click Launcher for PowerShell
Write-Host "=================================================================" -ForegroundColor Green
Write-Host "  IBVAP - INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM" -ForegroundColor Green
Write-Host "  SIH 2026 - Problem Statement PS 26187 | Team Infinite Horizons" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Green
Write-Host ""

# Check Python
try {
    $pyVer = python --version 2>&1
    Write-Host "[*] Python environment: $pyVer" -ForegroundColor Cyan
} catch {
    Write-Host "[!] Python not found in PATH." -ForegroundColor Red
    exit 1
}

# 1. Start FastAPI Backend
Write-Host "[*] Step 1: Starting IBVAP FastAPI Backend Server on port 8000..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList '/k "python -m uvicorn apps.backend.main:app --host 0.0.0.0 --port 8000 --reload"'

# 2. Start Dashboard
Write-Host "[*] Step 2: Starting React 3D Command & Control Dashboard on port 3000..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList '/k "npm --prefix apps/dashboard run dev"'

# 3. Start Edge Pipeline
Write-Host "[*] Step 3: Starting IBVAP Real-Time Multi-Camera Edge AI Pipeline..." -ForegroundColor Yellow
Start-Process cmd -ArgumentList '/k "python scripts/run_pipeline.py"'

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Green
Write-Host "[!] All IBVAP Services are Live and Streaming!" -ForegroundColor Green
Write-Host "    - Dashboard:  http://localhost:3000/"
Write-Host "    - API Docs:   http://localhost:8000/docs"
Write-Host "    - Health:     http://localhost:8000/health"
Write-Host "    - WebSocket:  ws://localhost:8000/ws/events"
Write-Host "=================================================================" -ForegroundColor Green
Write-Host ""

Start-Process "http://localhost:3000/"
