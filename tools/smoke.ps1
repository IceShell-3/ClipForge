# Private-alpha smoke: doctor + worker reliability path + optional Phase 4 host smoke.
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

Write-Host "== doctor =="
& "$repo\tools\doctor.ps1"
if ($LASTEXITCODE -ne 0) { throw "doctor failed" }

Write-Host "== pytest (engine) =="
$py = Join-Path $repo "engine\.venv\Scripts\python.exe"
Push-Location (Join-Path $repo "engine")
try {
  & $py -m pytest -q tests
  if ($LASTEXITCODE -ne 0) { throw "pytest failed" }
} finally {
  Pop-Location
}

Write-Host "== phase4 host smoke =="
& "$repo\tools\phase4-host-smoke.ps1"
if ($LASTEXITCODE -ne 0) { throw "phase4 smoke failed" }

Write-Host "SMOKE_OK"
