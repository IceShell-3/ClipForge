# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 6 — Reliability, distribution and private pilot (**complete for this session**). Stop before Phase 7.

- Phase 5 **accepted** 2026-12-18 · Phase 4–0 accepted

## Phase 6 deliverables

### Hardening

- Symlink / network-path rejection (`security/paths.py`)
- Diagnostic redaction (`security/redact.py`); worker errors redacted
- DB migrate backup (`.pre-migrate.bak`) before pending migrations
- `mark_interrupted_jobs` on worker/CLI DB open
- Tauri worker auto-respawn after unexpected exit
- Doctor reports explicit offline / no auto-download posture
- Reliability tests: cancel vs existing export, overwrite=false, interrupt recovery

### Packaging / pilot docs

- [SETUP.md](SETUP.md), [PILOT.md](PILOT.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md), [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)
- [metrics-template.csv](metrics-template.csv)
- `tools/smoke.ps1`, `tools/benchmark.ps1`
- Plan: `docs/superpowers/plans/2026-12-18-phase-6-reliability-pilot.md`

### Evidence

```powershell
Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# 38 passed, 1 skipped (symlink privilege)
Set-Location ..\apps\desktop
npm run typecheck
# cargo check (use-rust-toolchain + VS amd64) PASS
..\..\tools\benchmark.ps1
# synthetic_import_s ~0.16 render_s ~0.80; A10_LONG=NOT_VERIFIED
```

### Acceptance

| Gate | Result |
|---|---|
| A7 cancel / no overwrite / interrupt mark | **PASS** (tests) |
| A8 offline posture documented | **PASS** (doctor flags + docs); traffic capture **NOT VERIFIED** |
| A9 path/symlink/URL denial + redaction | **PASS** |
| A10 60/120‑min founder bench | **NOT VERIFIED** (short synthetic only) |
| Public distribution | **Not approved** — private alpha / unsigned |

## Next

Phase 7 — static marketing/download website. Do not start until Phase 6 is accepted and packaging/pilot gates you care about are waived or closed.
