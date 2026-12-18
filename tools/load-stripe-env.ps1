# Load docs/stripe-test.env.example-style KEY=VAL file into the current process.
# Prefer a local gitignored engine/.env; never commit secrets.
param(
  [string]$EnvFile = ""
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
if (-not $EnvFile) {
  $candidate = Join-Path $repo "engine\.env"
  if (Test-Path $candidate) { $EnvFile = $candidate }
  else { $EnvFile = Join-Path $repo "docs\stripe-test.env.example" }
}
if (-not (Test-Path $EnvFile)) { throw "Env file not found: $EnvFile" }

$loaded = 0
Get-Content $EnvFile | ForEach-Object {
  $line = $_.Trim()
  if (-not $line -or $line.StartsWith("#")) { return }
  $i = $line.IndexOf("=")
  if ($i -lt 1) { return }
  $key = $line.Substring(0, $i).Trim()
  $val = $line.Substring($i + 1).Trim().Trim('"').Trim("'")
  if ($key -eq "STRIPE_SECRET_KEY" -and $val.StartsWith("sk_live_")) {
    throw "Refusing to load sk_live_ key. Use sk_test_ only."
  }
  Set-Item -Path "Env:$key" -Value $val
  $loaded++
}
Write-Host "Loaded $loaded entries from $EnvFile"
if ($env:STRIPE_SECRET_KEY -and $env:STRIPE_SECRET_KEY.StartsWith("sk_test_")) {
  Write-Host "STRIPE_SECRET_KEY=sk_test_*** (test mode)"
} else {
  Write-Host "STRIPE_SECRET_KEY not set or not sk_test_ — checkout will stay NOT_CONFIGURED"
}
