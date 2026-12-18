# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 3 — Draft planner, revisions, captions (**implementation complete; awaiting acceptance before Phase 4**).

- Phase 2 accepted · Phase 1 accepted · Phase 0 accepted

## Phase 3 completed

- Deterministic window scoring + candidate aggregation + duration-budget planner (`editing/score.py`, `select.py`, `draft.py`)
- EDL ops: split / trim / remove / restore / reorder / lock; activate (undo/redo pointer); export JSON
- Caption source→timeline mapping + SRT writer (`editing/captions.py`) — matches MASTER_PLAN §5.2 example fixture
- CLI: `draft start`, `edl activate|export|split|trim|remove|restore|reorder|lock`, `captions srt`
- Burn-in captions deferred (sidecar SRT only this phase)
- Plan: `docs/superpowers/plans/2026-12-18-phase-3-draft-captions.md`

## Commands and evidence

```powershell
Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# 27 passed in 5.89s
Set-Location ..
```

## Acceptance

| Gate | Result |
|---|---|
| A3 deterministic planner / no invalid overlaps | **PASS** (unit + draft integration) |
| A6 caption mapping + SRT | **PASS** (exact §5.2 fixture) |
| Round-trip EDL export | **PASS** |
| Source unchanged by draft | **PASS** |
| Target shortfall warning path | **PASS** (planner returns warning string) |
| Optional caption burn-in | **NOT VERIFIED** / deferred |
| Three owned-gameplay draft notes | **NOT VERIFIED** |

## Blockers before Phase 4

**Rust/Cargo still missing** — Phase 4 Tauri host cannot build until the toolchain is installed.

## Next smallest task

After Phase 3 acceptance: Phase 4 — Tauri host + stdio worker protocol (requires Rust), or install Rust first then continue.
