# Prefer rustup toolchain binaries over %USERPROFILE%\.cargo\bin stubs.
# Windows Defender often blocks the stub proxies (rustc.exe/cargo.exe) as PUA.
$ErrorActionPreference = "Stop"
$tc = Join-Path $env:USERPROFILE ".rustup\toolchains\stable-x86_64-pc-windows-msvc\bin"
if (-not (Test-Path (Join-Path $tc "rustc.exe"))) {
  throw "Rust toolchain not found at $tc. Install with rustup-init first."
}
$env:Path = "$tc;" + $env:Path
$env:CARGO = Join-Path $tc "cargo.exe"
$env:RUSTC = Join-Path $tc "rustc.exe"
Write-Host "Using toolchain: $(& $env:RUSTC --version)"
Write-Host "Using cargo:     $(& $env:CARGO --version)"
