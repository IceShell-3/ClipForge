# Phase 4 — Desktop host and worker protocol

**Goal:** Private NDJSON host↔worker protocol over stdio; narrow Tauri commands; project library / doctor / analysis UI. No localhost HTTP bridge.

**Constraint this session:** `rustc`/`cargo` installed under `%USERPROFILE%\.cargo\bin` but Windows Defender blocks execution (PUA false positive). Implement and test the Python worker + protocol fully; scaffold `apps/desktop` Tauri sources; mark Tauri binary build NOT VERIFIED until the user allows those binaries to run.

## Deliverables

1. `engine` `worker` command — framed JSON requests/events on stdin/stdout
2. Protocol validators + unit tests (invalid method, payload cap, denied path)
3. `apps/desktop` Tauri 2 scaffold with capabilities/CSP and typed commands wrapping the worker
4. Minimal React UI: doctor status, project list/create, import grant path, analysis start/progress
