# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 4 — Desktop host and worker integration (**partial: protocol + scaffold complete; Tauri binary NOT VERIFIED**).

- Phase 3 **accepted** 2026-12-18
- Phase 2 accepted · Phase 1 accepted · Phase 0 accepted

## Phase 4 progress

### Done

- Rustup **installed**: stable `1.100.1` under `%USERPROFILE%\.cargo\bin` (rustup-init `-y`)
- Engine `clipforge worker` NDJSON protocol (stdio): doctor, projects, grants, import, analysis, draft, jobs, render
- Payload size limit, unknown-method rejection, network-path denial
- `packages/contracts/schemas/protocol.v1.json`
- `apps/desktop` Tauri 2 + React scaffold: narrow commands, CSP, dialog import, no localhost HTTP bridge
- Plan: `docs/superpowers/plans/2026-12-18-phase-4-desktop-worker.md`

### Blocked

Windows Defender reports `rustc.exe` / `cargo.exe` / `rustup.exe` as unwanted software and prevents execution. Agent cannot change Defender exclusions without your approval.

**Your unblock (recommended):** Windows Security → Virus & threat protection → Manage settings → Exclusions → add folder:

`C:\Users\jubra\.cargo\bin`

Then in a new PowerShell:

```powershell
$env:Path = "$env:USERPROFILE\.cargo\bin;" + $env:Path
rustc --version
cargo --version
cd apps\desktop
npm install
npm run tauri -- dev
```

Also ensure VS 2022 C++ build tools / MSVC linker are available for `x86_64-pc-windows-msvc`.

## Commands and evidence

```powershell
Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# 30 passed in 7.67s
Set-Location ..
```

## Acceptance

| Gate | Result |
|---|---|
| Worker protocol + denied path / invalid method | **PASS** |
| Import → analysis via worker | **PASS** (pytest) |
| No localhost HTTP bridge | **PASS** (stdio only) |
| Tauri host binary / native UI E2E | **NOT VERIFIED** (Defender blocks cargo) |
| A7/A9 partial (protocol) | **PASS** for worker; host crash recovery **NOT VERIFIED** |

## Next smallest task

1. Allow `.cargo\bin` in Defender (or otherwise make `rustc`/`cargo` runnable).  
2. Finish Phase 4 verification: `npm run tauri -- dev`, smoke doctor/import/analysis in the window.  
3. Then Phase 5 timeline/export UX.
