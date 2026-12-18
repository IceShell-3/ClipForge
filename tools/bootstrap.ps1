# ClipForge AI — Phase 0 bootstrap (idempotent)
# Does not change system execution policy, install unapproved packages via winget,
# auto-download models, or write secrets.
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$EngineDir = Join-Path $RepoRoot "engine"

Write-Host "=== ClipForge Phase 0 bootstrap ===" -ForegroundColor Cyan

$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd -or $pyCmd.Source -like "*WindowsApps*") {
    $py312 = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path $py312) {
        $pyExe = $py312
    } else {
        Write-Error "Python 3.11+ required. Install Python 3.12 for the current user, then re-run."
    }
} else {
    $pyExe = $pyCmd.Source
}

Write-Host "Using Python: $pyExe"

$VenvDir = Join-Path $EngineDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $pyExe -m venv $VenvDir
}

& $VenvPython -m pip install --upgrade pip --quiet
& $VenvPython -m pip install -e "$EngineDir[dev]" --quiet

Write-Host "Engine venv ready: $VenvPython" -ForegroundColor Green
Write-Host "Next: .\tools\doctor.ps1" -ForegroundColor Cyan
Write-Host "Legacy studio setup (unchanged): .\scripts\setup.ps1" -ForegroundColor DarkGray
