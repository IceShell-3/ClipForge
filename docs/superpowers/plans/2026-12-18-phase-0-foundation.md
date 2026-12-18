# Phase 0 Foundation Implementation Plan

> **For agentic workers:** Implement the tasks below on branch `feat/phase-0-foundation`. Parallel layout only — do not move or delete `backend/`, `frontend/`, or `desktop/`.

**Goal:** Deliver master-plan Phase 0 beside the existing FastAPI/Next studio: docs, doctor/bootstrap, minimal engine CLI, contracts stub, desktop status placeholder.

**Architecture:** Existing studio remains the working product. New `engine/`, `tools/`, `packages/`, and `apps/desktop-placeholder/` follow `docs/MASTER_PLAN.md` without requiring Rust/Tauri yet.

**Tech stack:** Python 3.12 stdlib + pytest for engine; PowerShell tools; JSON Schema stub; static HTML placeholder.

---

### Task 1: Docs and governance

**Files:** `docs/MASTER_PLAN.md`, `docs/STATUS.md`, `docs/ADR/0001-parallel-legacy-studio.md`, `docs/LICENSES.md`, `AGENTS.md`, `.cursor/rules/engineering.mdc`, `.cursorignore`, `.gitignore`, `README.md`

- Promote master plan; ADR records parallel layout; STATUS tracks Phase 0 evidence.
- Cursor rules reference MASTER_PLAN; ignore private media/models/secrets.

### Task 2: Engine doctor + fixtures

**Files:** `engine/pyproject.toml`, `engine/src/clipforge/*`, `engine/tests/unit/*`

- Safe argv subprocess helpers; binary detection; tiny synthetic fixture; doctor report JSON.
- Tiny encode via available encoder (prefer NVENC, fallback libx264); no model download; no network required for doctor.
- Pytest for missing-binary detection, fixture generation, path safety.

### Task 3: Tools, contracts, desktop placeholder

**Files:** `tools/bootstrap.ps1`, `tools/doctor.ps1`, `packages/contracts/*`, `apps/desktop-placeholder/*`

- Idempotent bootstrap creates `engine/.venv` and installs engine editable.
- doctor.ps1 invokes `python -m clipforge doctor`.
- Contracts placeholder schema only.
- Desktop placeholder states setup status (Rust/Tauri not installed).

### Task 4: Verify and STATUS

Run doctor, pytest, update STATUS with PASS/FAIL/NOT VERIFIED for A1 baseline. Stop before Phase 1.
