# ClipForge AI

A local-first, modular AI video clipping studio for Windows built with **Next.js (App Router)** for the web UI, FastAPI, SQLAlchemy/SQLite, and FFmpeg (with NVIDIA/AMD/Intel GPU acceleration and CPU fallback). The Electron desktop path still exists but is temporarily stale until it is repackaged for Next.

## Key Principles

- **Local-first & open-source**: Core functionality runs locally on Windows with no mandatory subscriptions.
- **Real functionality only**: Every metric, media probe, render job, and export reflects actual persisted data.
- **Original media preserved**: Source files are never mutated or deleted when managing your library.
- **Configuration-driven**: Editing profiles (`config/editing_profiles/`) and campaign rules (`config/campaign_schema.json`) live in structured JSON, never hardcoded.

## Quick Start (Windows PowerShell)

```powershell
# 1. Install backend, frontend, and desktop dependencies
.\scripts\setup.ps1

# 2. Launch backend + Next.js web UI (recommended)
.\scripts\dev.ps1 -WebOnly
# UI: http://127.0.0.1:3000  API: http://127.0.0.1:8765

# Optional: Electron desktop (expects legacy Vite build — stale this slice)
# .\scripts\dev.ps1

# 3. Run all automated verification tests
.\scripts\test.ps1
```

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — System design, database schema, EDL format, and SaaS migration path
- [ROADMAP.md](ROADMAP.md) — Six-phase delivery roadmap
- [PROGRESS.md](PROGRESS.md) — Verified milestone progress and test evidence
- [REQUIREMENTS.md](REQUIREMENTS.md) — Functional requirements and Phase 1 acceptance criteria
- [SECURITY.md](SECURITY.md) — Threat model, IPC hardening, and privacy safeguards
