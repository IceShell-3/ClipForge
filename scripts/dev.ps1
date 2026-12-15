# ClipForge AI — Launch Windows Desktop Studio
param(
    [switch]$WebOnly
)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Backend virtual environment not found. Run .\scripts\setup.ps1 first."
}

if ($WebOnly) {
    Write-Host "Starting FastAPI backend (http://127.0.0.1:8765) and Next.js UI (http://127.0.0.1:3000)..." -ForegroundColor Cyan
    $apiProc = Start-Process -FilePath $VenvPython -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $BackendDir -PassThru
    try {
        Push-Location (Join-Path $RepoRoot "frontend")
        npm run dev
    } finally {
        Pop-Location
        if ($apiProc -and -not $apiProc.HasExited) { Stop-Process -Id $apiProc.Id -Force }
    }
} else {
    Write-Host "NOTE: Electron desktop packaging still expects the old Vite build output and is stale this slice." -ForegroundColor Yellow
    Write-Host "Prefer .\scripts\dev.ps1 -WebOnly for the Next.js web UI." -ForegroundColor Yellow
    Write-Host "Building frontend and launching ClipForge AI Electron Desktop App..." -ForegroundColor Cyan
    Push-Location (Join-Path $RepoRoot "frontend")
    npm run build
    Pop-Location

    Push-Location (Join-Path $RepoRoot "desktop")
    npm start
    Pop-Location
}
