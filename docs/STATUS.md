# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 0 — Foundation and capability check (**implementation complete; awaiting your acceptance before Phase 1**).

## Completed

- Promoted plan to `docs/MASTER_PLAN.md`.
- Parallel layout beside legacy studio (`engine/`, `tools/`, `packages/contracts/`, `apps/desktop-placeholder/`).
- `tools/bootstrap.ps1`, `tools/doctor.ps1`.
- Engine CLI: `doctor`, `fixture`, `protocol-version`.
- Unit tests (path escape, missing ffmpeg, live doctor encode, synthetic fixture).
- Governance: `AGENTS.md`, `.cursor/rules/engineering.mdc`, `.cursorignore`, `docs/LICENSES.md`, `docs/ADR/0001-…`.
- Encoder probe uses 320×240 so NVENC accepts the frame (64×64 failed NVIDIA min dimension).

## Commands and evidence

```powershell
.\tools\bootstrap.ps1
# Engine venv ready (exit 0)

.\tools\doctor.ps1
# Overall: PASS
# ffmpeg/ffprobe: yes (WinGet Links)
# Usable encoders: h264_nvenc, h264_amf, libx264
# Tiny encode: PASS via h264_nvenc
# Warnings: RUST_MISSING, SPEECH_DEPS_MISSING
# Network required for doctor: no

Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# ......  6 passed in 0.61s
Set-Location ..
```

JSON report path: `engine/.cache/doctor/last-report.json` (gitignored).

## Acceptance (A1 baseline)

| Check | Result |
|---|---|
| Doctor detects missing tool | **PASS** — `test_doctor_reports_missing_ffmpeg` |
| Doctor detects installed tool + tiny encode | **PASS** — live doctor via `h264_nvenc`; test `test_doctor_detects_installed_ffmpeg_when_present` |
| CPU fallback path exists | **PASS** — `libx264` listed in usable encoders |
| Tests pass | **PASS** — 6/6 engine unit tests |
| Private data ignored by Git | **PASS** — `data/`, media globs, `engine/.cache/` |
| Doctor requires no network | **PASS** |
| Tauri / Rust desktop host | **NOT VERIFIED** — Rust/Cargo absent; placeholder HTML only |
| Speech models | **NOT VERIFIED** — deps missing; no auto-download (by design) |

## Changed files (this phase)

- `docs/MASTER_PLAN.md`, `docs/STATUS.md`, `docs/ADR/0001-parallel-legacy-studio.md`, `docs/LICENSES.md`
- `docs/superpowers/plans/2026-12-18-phase-0-foundation.md`
- `AGENTS.md`, `.cursor/rules/engineering.mdc`, `.cursorignore`, `.gitignore`, `README.md`
- `tools/bootstrap.ps1`, `tools/doctor.ps1`
- `engine/**` (package, doctor, ffmpeg helpers, fixtures, tests)
- `packages/contracts/**`
- `apps/desktop-placeholder/**`

Legacy `backend/`, `frontend/`, `desktop/`, `scripts/` were **not** modified.

## Blockers before Phase 1

None that block Phase 1 CLI media import/render work.

Deferred (not Phase 0 blockers):

1. Install Rust/MSVC toolchain before Phase 4 Tauri host.
2. Explicit speech model install path later (Phase 2); never auto-download in doctor.
3. License/distribution review of the specific FFmpeg “full” build before bundling (`docs/LICENSES.md`).
4. Future ADR if/when the legacy FastAPI studio is migrated or retired.

## Next smallest task

**Stop here.** After you accept Phase 0, Phase 1 is: SQLite migrations, FFprobe import, validated EDL v1, manual fixture cut render with atomic output — CLI only, no AI planner UI.
