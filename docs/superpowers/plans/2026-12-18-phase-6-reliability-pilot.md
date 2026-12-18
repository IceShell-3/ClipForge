# Phase 6 — Reliability, distribution and pilot

**Goal:** Harden the existing MVP for private alpha. No new product features. Produce safety tests, lifecycle recovery, packaging/pilot docs. Do not approve public distribution.

## File map

| Area | Files |
|---|---|
| Paths / symlinks | `engine/src/clipforge/security/paths.py`, `tests/unit/test_paths.py` |
| Log redaction | `engine/src/clipforge/security/redact.py`, unit tests |
| Migration backup | `engine/src/clipforge/db.py`, `tests/unit/test_db.py` |
| Interrupted jobs | `engine/src/clipforge/projects.py`, worker session start |
| Host worker restart | `apps/desktop/src-tauri/src/worker.rs` |
| Fault / A7 tests | `engine/tests/integration/test_reliability.py` |
| Scripts | `tools/smoke.ps1`, `tools/benchmark.ps1` |
| Docs | `docs/SETUP.md`, `docs/PILOT.md`, `docs/RELEASE_CHECKLIST.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/metrics-template.csv` |

## Tasks

1. Path/symlink rejection + redaction helpers + tests  
2. DB migrate backup; mark interrupted jobs on worker start  
3. Tauri worker auto-respawn on death  
4. Reliability integration tests (cancel, no overwrite, source hash)  
5. Smoke + benchmark scripts (label long runs NOT VERIFIED if skipped)  
6. Pilot/setup/release docs; STATUS; stop before Phase 7

## Out of scope

Website (Phase 7), new editor features, auto model download, paid services, claiming A10 60‑min without measurement.
