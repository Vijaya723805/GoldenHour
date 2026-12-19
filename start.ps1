<#
.SYNOPSIS
    Single-command launcher for GoldenHour (Backend FastAPI + Frontend Next.js) using existing environments.
.EXAMPLE
    .\start.ps1
#>
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir "venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Error "Backend virtual environment not found at $VenvPython. Run python -m venv backend/venv and pip install -r backend/requirements.txt first."
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[GoldenHour] Installing frontend dependencies..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm install
    Pop-Location
}

Write-Host "[GoldenHour] Checking Supabase migration status..." -ForegroundColor Cyan
Push-Location $BackendDir
& $VenvPython scripts\migrate_supabase.py status
Pop-Location

Write-Host "[GoldenHour] Starting FastAPI backend on http://127.0.0.1:8001 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001", "--reload", "--reload-dir", "app" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "[GoldenHour] Starting Next.js frontend on http://127.0.0.1:3000 ..." -ForegroundColor Green
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "-H", "127.0.0.1" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host ""
Write-Host "GoldenHour is starting:" -ForegroundColor White
Write-Host "  Frontend : http://127.0.0.1:3000"
Write-Host "  Backend  : http://127.0.0.1:8001/api/v1/health"
Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Yellow

try {
    while ($true) {
        if ($BackendProc.HasExited -or $FrontendProc.HasExited) {
            break
        }
        Start-Sleep -Seconds 1
    }
}
finally {
    if (-not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if (-not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue }
    Write-Host "[GoldenHour] Stopped backend and frontend." -ForegroundColor Cyan
}
