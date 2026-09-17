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

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $scriptDir) { $scriptDir = (Get-Location).Path }

# Free stale processes on ports 8000 and 3000
Write-Host "[*] Freeing any stale processes on ports 8000 and 3000..." -ForegroundColor Cyan
Get-NetTCPConnection -LocalPort 8000, 3000 -ErrorAction SilentlyContinue | ForEach-Object {
    try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } catch {}
}
Get-Process -Name python, node -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -match 'IBVAP' } | ForEach-Object {
    try { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue } catch {}
}
Start-Sleep -Milliseconds 800

# 1. Start FastAPI Backend
Write-Host "[*] Step 1: Starting IBVAP FastAPI Backend Server on port 8000..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k TITLE IBVAP Backend && cd /d `"$scriptDir`" && python -m uvicorn apps.backend.main:app --host 127.0.0.1 --port 8000"

# 2. Start Dashboard
Write-Host "[*] Step 2: Starting React 3D Command & Control Dashboard on port 3000..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k TITLE IBVAP Dashboard && cd /d `"$scriptDir\apps\dashboard`" && npm run dev"

# 3. Start Edge Pipeline
Write-Host "[*] Step 3: Starting IBVAP Real-Time Multi-Camera Edge AI Pipeline..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k TITLE IBVAP Edge AI Pipeline && cd /d `"$scriptDir`" && python scripts/run_pipeline.py"

Write-Host ""
Write-Host "=================================================================" -ForegroundColor Green
Write-Host "[!] All IBVAP Services are Live and Streaming!" -ForegroundColor Green
Write-Host "    - Dashboard:  http://localhost:3000/"
Write-Host "    - API Docs:   http://localhost:8000/docs"
Write-Host "    - Health:     http://localhost:8000/health"
Write-Host "    - WebSocket:  ws://localhost:8000/ws/events"
Write-Host "=================================================================" -ForegroundColor Green
Write-Host ""

Start-Sleep -Seconds 2
Start-Process "http://localhost:3000/"
