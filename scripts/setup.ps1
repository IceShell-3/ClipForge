# ClipForge AI — Windows Local Setup Script
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== ClipForge AI Setup ===" -ForegroundColor Cyan

# 1. Locate Python 3.12
$pyExe = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $pyExe)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") {
        $pyExe = $cmd.Source
    } else {
        Write-Host "Installing Python 3.12 via winget..." -ForegroundColor Yellow
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-source-agreements --accept-package-agreements
    }
}
Write-Host "Using Python: $pyExe"

# 2. Backend virtual environment + dependencies + Alembic migration
$BackendDir = Join-Path $RepoRoot "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $pyExe -m venv (Join-Path $BackendDir ".venv")
}
& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt") --quiet

Push-Location $BackendDir
& (Join-Path $BackendDir ".venv\Scripts\alembic.exe") upgrade head
Pop-Location

# 3. Frontend & Desktop dependencies
Push-Location (Join-Path $RepoRoot "frontend")
npm install --no-audit --no-fund
npm run build
Pop-Location

Push-Location (Join-Path $RepoRoot "desktop")
npm install --no-audit --no-fund
npm run build
Pop-Location

if (-not (Test-Path (Join-Path $RepoRoot ".env"))) {
    Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $RepoRoot ".env")
    Write-Host "Created .env from .env.example" -ForegroundColor Green
}

Write-Host "Setup complete! Run .\scripts\dev.ps1 to launch ClipForge AI." -ForegroundColor Green
