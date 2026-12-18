# Build an UNSIGNED private-alpha desktop binary + SHA-256 manifest.
# Not for public distribution. Does not create an installer or claim A12 public gates.
param(
  [string]$OutDir = ""
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

if (-not $OutDir) {
  $OutDir = Join-Path $repo "dist\private-alpha"
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

Write-Host "== toolchain =="
& "$repo\tools\use-rust-toolchain.ps1"

$vcvars = "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
  throw "VS 2022 vcvars64.bat not found. Install C++ build tools."
}
cmd /c "`"$vcvars`" >nul && set" | ForEach-Object {
  if ($_ -match '^(.*?)=(.*)$') {
    [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
  }
}
$tc = Join-Path $env:USERPROFILE ".rustup\toolchains\stable-x86_64-pc-windows-msvc\bin"
$env:Path = "$tc;" + $env:Path
$env:CARGO = Join-Path $tc "cargo.exe"
$env:RUSTC = Join-Path $tc "rustc.exe"

Write-Host "== frontend =="
Set-Location "$repo\apps\desktop"
if (-not (Test-Path "node_modules")) { npm install }
npm run build
if ($LASTEXITCODE -ne 0) { throw "desktop frontend build failed" }

Write-Host "== tauri/cargo release =="
Set-Location "$repo\apps\desktop\src-tauri"
& $env:CARGO build --release
if ($LASTEXITCODE -ne 0) { throw "cargo release build failed" }

$candidates = @(
  (Join-Path $env:CARGO_TARGET_DIR "release\clipforge-desktop.exe"),
  (Join-Path $repo "apps\desktop\src-tauri\target\release\clipforge-desktop.exe")
)
$exe = $null
foreach ($c in $candidates) {
  if ($c -and (Test-Path $c)) { $exe = $c; break }
}
if (-not $exe) {
  $hit = Get-ChildItem -Path "$env:LOCALAPPDATA\Temp\cursor-sandbox-cache" -Recurse -Filter "clipforge-desktop.exe" -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\release\\' } |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if ($hit) { $exe = $hit.FullName }
}
if (-not $exe) { throw "release clipforge-desktop.exe not found" }

$destExe = Join-Path $OutDir "clipforge-desktop.exe"
Copy-Item -Force $exe $destExe
Copy-Item -Force "$repo\docs\KNOWN_LIMITATIONS.md" (Join-Path $OutDir "KNOWN_LIMITATIONS.md")
Copy-Item -Force "$repo\docs\SETUP.md" (Join-Path $OutDir "SETUP.md")

$hash = (Get-FileHash -Algorithm SHA256 $destExe).Hash.ToLowerInvariant()
$version = "private-alpha"
$commit = (git -C $repo rev-parse --short HEAD).Trim()
$manifest = @{
  distribution = "private-alpha-unsigned"
  publicDownloadApproved = $false
  versionLabel = $version
  gitCommit = $commit
  builtAtUtc = (Get-Date).ToUniversalTime().ToString("o")
  files = @(
    @{
      file = "clipforge-desktop.exe"
      sha256 = $hash
      note = "Requires local engine venv + ffmpeg on the same machine layout as developer setup unless you bundle further."
    }
  )
  warnings = @(
    "UNSIGNED — SmartScreen/Defender may warn",
    "Not an installer; not approved for public CDN",
    "Worker still expects repo-relative engine\\.venv in current host resolution"
  )
} | ConvertTo-Json -Depth 6

$manifestPath = Join-Path $OutDir "private-alpha-manifest.json"
Set-Content -Path $manifestPath -Value $manifest -Encoding utf8
$sumPath = Join-Path $OutDir "SHA256SUMS.txt"
Set-Content -Path $sumPath -Value "$hash  clipforge-desktop.exe" -Encoding ascii

# Optional copy for website content sync (still labeled not published until you edit content.ts)
$webChecksums = Join-Path $OutDir "web-checksums.snippet.json"
@(
  @{
    file = "clipforge-desktop.exe"
    version = "$version+$commit"
    sha256 = $hash
  }
) | ConvertTo-Json | Set-Content -Path $webChecksums -Encoding utf8

Write-Host "PRIVATE_ALPHA_PACKAGE_OK"
Write-Host "out=$OutDir"
Write-Host "sha256=$hash"
Write-Host "Do not publish publicly without RELEASE_CHECKLIST gates."
