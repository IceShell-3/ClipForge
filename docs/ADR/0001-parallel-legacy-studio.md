# ADR-0001: Parallel legacy studio beside master-plan engine

**Date:** 2026-12-18  
**Status:** Accepted  
**Deciders:** Jubran Alawdi

## Context

`docs/MASTER_PLAN.md` specifies a Tauri 2 + stdio Python worker architecture with no required FastAPI listener. The existing ClipForge repository already ships a working Next.js + FastAPI + Electron-adjacent studio (`backend/`, `frontend/`, `desktop/`) with verified FFmpeg capability probing, media import, EDL export, and analysis features.

Blindly replacing that tree would destroy verified work. Scaffolding a second product on top without a recorded decision would create silent scope conflict with root `ROADMAP.md` / `ARCHITECTURE.md`.

## Decision

1. Keep `backend/`, `frontend/`, `desktop/`, `scripts/`, and root governance docs as the **legacy studio**. They remain runnable and must not be deleted or rewritten for Phase 0.
2. Add master-plan Phase 0 artifacts in parallel: `engine/`, `tools/`, `packages/contracts/`, `apps/desktop-placeholder/`, and `docs/{MASTER_PLAN,STATUS,ADR,LICENSES}.md`.
3. Reuse proven ideas (safe argv subprocesses, encoder probing, synthetic fixtures) by re-implementing them inside `engine/` without importing FastAPI modules, so the new worker stays free of an HTTP dependency.
4. Defer Tauri 2 host scaffolding until Rust/Cargo are installed and Phase 4 begins. Phase 0 ships a static desktop placeholder that reports setup status honestly.
5. Treat URL-import and other feature branches as separate work; Phase 0 lands on `feat/phase-0-foundation` from `main`.

## Consequences

- Two product shapes coexist until later ADRs migrate or retire the legacy studio.
- Root `ROADMAP.md` / `PROGRESS.md` describe the legacy path; `docs/STATUS.md` tracks master-plan phases.
- Developers must not assume FastAPI is the long-term host IPC.
- No paid services, model auto-downloads, or analysis/timeline work in Phase 0.
