# ClipForge AI — Phase 0 doctor wrapper
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RepoRoot "engine\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Engine venv missing. Run .\tools\bootstrap.ps1 first." -ForegroundColor Yellow
    exit 2
}

$ReportDir = Join-Path $RepoRoot "engine\.cache\doctor"
New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
$ReportPath = Join-Path $ReportDir "last-report.json"

& $VenvPython -m clipforge doctor --write $ReportPath @args
$code = $LASTEXITCODE
Write-Host ""
Write-Host "JSON report: $ReportPath" -ForegroundColor DarkGray
exit $code
