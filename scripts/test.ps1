# ClipForge AI — Full Automated Verification Suite
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== 1. Backend Pytest Suite ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "backend")
& ".\.venv\Scripts\python.exe" -m pytest tests\ -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Pop-Location

Write-Host "=== 2. Frontend Vitest + Typecheck + Build ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "frontend")
npm test
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm run typecheck
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Pop-Location

Write-Host "=== 3. Electron Desktop Typecheck + Build ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "desktop")
npm run typecheck
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Pop-Location

Write-Host "=== 4. Playwright E2E Suite ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "e2e")
npm test
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Pop-Location

Write-Host "ALL VERIFICATION SUITES PASSED!" -ForegroundColor Green
