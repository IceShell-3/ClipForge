# ClipForge AI — Setup (private alpha)

Windows-first local editor. No account. No cloud processing. No automatic model downloads.

## Prerequisites

- Windows 10/11 x64
- Git, Node.js LTS, Python 3.11+
- FFmpeg + FFprobe on PATH (or set `CLIPFORGE_FFMPEG_PATH` / `CLIPFORGE_FFPROBE_PATH`)
- Visual Studio 2022 C++ tools (MSVC) for Tauri
- Rust stable via rustup — if Defender blocks `%USERPROFILE%\.cargo\bin` stubs, run `.\tools\use-rust-toolchain.ps1`
- WebView2 runtime (usually preinstalled)

## Bootstrap

```powershell
.\tools\bootstrap.ps1
.\tools\doctor.ps1
```

Doctor must report ffmpeg/ffprobe available and a usable H.264 encoder (NVENC or libx264).

## Desktop (developer)

```powershell
.\tools\use-rust-toolchain.ps1
# Load VS 2022 x64 developer environment, then:
Set-Location apps\desktop
npm install
npm run tauri -- dev
```

Engine venv must exist at `engine\.venv` (created by bootstrap). Workspace defaults to `engine\.cache\workspace` unless `CLIPFORGE_WORKSPACE` is set.

## Speech models (optional)

Not required for Phase 6 alpha. If used later: download manually from a reviewed allowlisted source, verify integrity, register with `python -m clipforge model register`. Never auto-download.

## Uninstall / cleanup

Delete the repo clone and any `CLIPFORGE_WORKSPACE` / cache folders you created. Source media and exports you saved outside the workspace are never deleted by the app.
