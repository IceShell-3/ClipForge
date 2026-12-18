# ClipForge AI — Agent rules

Source of truth for product scope, security, and phase gates: [docs/MASTER_PLAN.md](docs/MASTER_PLAN.md).

## Architecture (target)

- Windows-first local editor: React UI, Tauri 2 host, private typed IPC to a Python worker, SQLite, FFprobe/FFmpeg, optional faster-whisper.
- Website is static marketing/download only — not a remote renderer.
- No required login, no watermark, no cloud processing, no arbitrary shell, no unsolicited network or model calls.

## Existing repository

- `backend/`, `frontend/`, `desktop/` are the **legacy studio** (FastAPI + Next). Preserve them. See [docs/ADR/0001-parallel-legacy-studio.md](docs/ADR/0001-parallel-legacy-studio.md).
- New master-plan work lives in `engine/`, `tools/`, `packages/`, `apps/`.

## Hard rules

- One phase at a time. Do not skip gates. Do not invent paid services.
- Real code and real tests only — no fake AI success or inert production controls.
- Subprocess calls use argument arrays (`shell=False`). Validate paths. Never mutate user source media.
- Private media, transcripts, paths, and secrets stay local by default. Do not commit them.
- Ask before destructive migrations, large downloads, architecture changes, or deleting user files.
- Record deliberate scope changes as ADRs under `docs/ADR/`.
- Update `docs/STATUS.md` with commands, results, and blockers after each verified milestone.
