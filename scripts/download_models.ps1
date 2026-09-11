# IBVAP Production Model Downloader PowerShell Launcher
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  IBVAP - Production Model Downloader & Verification Script" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

python scripts/download_models.py $args
