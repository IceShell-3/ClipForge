# ClipForge AI

Windows-first local AI video editor. Product scope and phase gates live in **[docs/MASTER_PLAN.md](docs/MASTER_PLAN.md)**.

This repository currently contains two parallel tracks ([docs/ADR/0001-parallel-legacy-studio.md](docs/ADR/0001-parallel-legacy-studio.md)):

| Track | Location | Role |
|---|---|---|
| **Master-plan engine (Phase 0+)** | `engine/`, `tools/`, `packages/`, `apps/desktop-placeholder/` | Doctor, fixtures, future Tauri worker |
| **Legacy studio** | `backend/`, `frontend/`, `desktop/`, `scripts/` | Working Next.js + FastAPI clipping studio |

## Key Principles

- **Local-first**: Core editing stays on this machine; no required login or watermark.
- **Real functionality only**: No fake AI success or inert production controls.
- **Original media preserved**: Source files are read-only inputs.
- **Zero incremental paid spend for MVP**: No cloud render or commercial model APIs.

## Phase 0 quick start (master plan)

```powershell
.\tools\bootstrap.ps1
.\tools\doctor.ps1
.\engine\.venv\Scripts\python.exe -m pytest
```

Doctor checks FFmpeg/FFprobe, disk, a tiny H.264 encode (NVENC if usable, else CPU), speech dependency presence, and Rust availability. It does **not** download models and does **not** need the network.

Desktop UI for the master-plan host is a status placeholder until Rust/Cargo are installed: open `apps/desktop-placeholder/index.html`.

## Legacy studio quick start

```powershell
.\scripts\setup.ps1
.\scripts\dev.ps1 -WebOnly
# UI: http://127.0.0.1:3000  API: http://127.0.0.1:8765
.\scripts\test.ps1
```

## Documentation

- [docs/MASTER_PLAN.md](docs/MASTER_PLAN.md) — Source of truth (2027 plan)
- [docs/STATUS.md](docs/STATUS.md) — Master-plan phase evidence and blockers
- [docs/ADR/](docs/ADR/) — Architecture decisions
- [docs/LICENSES.md](docs/LICENSES.md) — Dependency / distribution notes
- [ARCHITECTURE.md](ARCHITECTURE.md) — Legacy studio design (FastAPI path)
- [ROADMAP.md](ROADMAP.md) / [PROGRESS.md](PROGRESS.md) — Legacy studio milestones
- [SECURITY.md](SECURITY.md) — Legacy threat notes (see also master plan §9)
