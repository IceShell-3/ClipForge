# Dependency and license inventory

**Reviewer:** Phase 0 bootstrap · **Date:** 2026-12-18  
**Status:** Incomplete — expand before public distribution.

This inventory starts the master-plan release gate. It is not legal advice. FFmpeg build flags and codec patent exposure must be reviewed before shipping an installer.

| Component | Location | Version (as of Phase 0) | License / notes | Distribution |
|---|---|---|---|---|
| ClipForge source | this repository | 0.1.0 | Project-owned | Source |
| Python | system / `engine/.venv` | 3.12.x | PSF | Runtime prerequisite |
| FFmpeg / FFprobe | user-installed PATH | 9.0.1-full_build (gyan.dev on founder PC) | Build-specific (often GPL components in “full” builds) | **Do not bundle** until configuration and notices are reviewed |
| Next.js / React studio | `frontend/` | see package-lock | MIT (verify each dep) | Legacy studio |
| FastAPI / SQLAlchemy | `backend/` | see requirements.txt | MIT / BSD-like | Legacy studio |
| Electron | `desktop/` | see package-lock | MIT | Legacy shell |
| faster-whisper / models | not installed by Phase 0 | — | Check upstream + model cards before download | Opt-in later |
| Tauri / Rust | not installed | — | Apache-2.0 / MIT | Deferred until Rust present |

## Phase 0 policy

- Doctor and bootstrap never auto-download model weights.
- Runtime doctor does not require network.
- Private alpha may rely on user-installed FFmpeg; advertising LGPL compliance without checking the exact build is forbidden.
