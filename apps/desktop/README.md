# ClipForge desktop (Tauri 2)

Phase 4 host: React UI + narrow Tauri commands + private Python worker over stdin/stdout.

## Prerequisites

1. `.\tools\bootstrap.ps1` (engine venv)
2. Rust stable + MSVC linker
3. Allow `%USERPROFILE%\.cargo\bin` if Windows Defender blocks `rustc`/`cargo` (false positive observed 2026-12-18)

## Dev

```powershell
cd apps\desktop
npm install
# After Rust is runnable:
npm run tauri -- dev
```

Until Rust executes, the UI can still be previewed with `npm run dev` but host commands will show the setup error.
