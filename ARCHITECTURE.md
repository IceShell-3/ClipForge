# ClipForge AI — Architecture

## 1. System Overview

ClipForge AI is a modular, local-first AI video clipping studio built for Windows with an architecture designed to evolve into a multi-tenant commercial SaaS platform without rewriting core domain logic.

### Core Architectural Layers

1. **Windows Desktop Shell (`desktop/`)**
   - Built with Electron and TypeScript.
   - Enforces strict process isolation (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`).
   - Exposes a minimal, typed IPC bridge via `preload.ts` (`selectMediaFiles`, `revealInExplorer`, `getBackendUrl`, `getAppVersion`).
   - Manages lifecycle of the local FastAPI sidecar process (health checks, clean shutdown, port binding on `127.0.0.1`).

2. **Studio Frontend (`frontend/`)**
   - Built with React, TypeScript, Vite, Tailwind CSS, and shadcn/ui primitives.
   - Dark-mode professional editing/analytics shell with real data binding—never fabricated placeholders or mock metrics.
   - Communicates exclusively with the local backend over REST JSON APIs and HTTP Range media streaming (with optional Electron IPC enhancements when running inside the desktop app).

3. **Backend API & Domain Services (`backend/`)**
   - Built with Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, and Alembic.
   - Layered separation:
     - `app/api/`: HTTP route handlers and request/response schemas.
     - `app/services/`: Media library, hardware/FFmpeg probe, EDL builder, render queue worker, and future AI/campaign/earnings engines.
     - `app/db/`: PostgreSQL-compatible SQLAlchemy ORM models and Alembic migrations.
     - `app/core/`: Typed settings, security/path validation, and logging.

4. **Media Processing Engine (`backend/app/services/ffmpeg.py`, `render.py`)**
   - Invokes `ffmpeg` and `ffprobe` strictly via argument arrays (`subprocess` with `shell=False`)—never shell string interpolation.
   - Detects available hardware encoders dynamically (`h264_nvenc`, `hevc_nvenc`, `av1_nvenc`, `h264_amf`, `h264_qsv`) and automatically falls back to `libx264` CPU encoding when GPU acceleration is unavailable or fails.
   - Preserves original user media files untouched; all derived artifacts (thumbnails, EDLs, exports, logs) live inside `CLIPFORGE_DATA_DIR`.

5. **Configuration-Driven Rules (`config/`)**
   - Editing profiles (`config/editing_profiles/*.json`) and campaign rule schemas (`config/campaign_schema.json`) are stored as structured JSON rather than hardcoded in source code.

## 2. Database Design (SQLite Local, PostgreSQL-Ready)

All tables use UUID string primary keys (`CHAR(36)`), timezone-aware UTC timestamps, standard `JSON` columns, and nullable `workspace_id` / `owner_id` columns so the exact schema migrates cleanly to PostgreSQL with row-level tenant isolation in Phase 6.

### Phase 1 Core Tables

- `projects`: Studio workspace containers linking source media, clips, and optional campaign association.
- `media_assets`: Imported local media references with SHA-256 hash (duplicate detection), validated asset type (`video`, `audio`, `image`, `logo`, `subtitle`, `reference`), FFprobe metadata JSON, duration, dimensions, codec info, and generated thumbnail path. Original files remain immutable on disk.
- `clips`: Persisted clip definitions referencing a project and source `media_asset`, storing `start_time`, `end_time`, `aspect_ratio`, `reframe_mode`, `status` (`draft`, `rendered`, `approved`, `rejected`), optional AI score/rationale fields (null until Phase 2 analysis runs), and editable `edl_json`.
- `render_jobs`: Durable queue entries tracking `status` (`queued`, `running`, `completed`, `failed`, `cancelled`), `progress_pct`, `eta_seconds`, `encoder_requested`, `encoder_used`, `edl_version`, `edl_snapshot`, `output_path`, `log_path`, `error_message`, and timestamps. Interrupted `running` jobs are automatically marked `failed` (retryable) on backend restart for safe recovery.
- `campaigns`: Structured campaign configuration container (populated and governed by the compliance engine in Phase 4).
- `activity_logs`: Immutable audit log of real workspace events displayed on the Dashboard.

## 3. Edit Decision List (EDL v1)

Before every render, ClipForge generates a versioned, reproducible JSON EDL (`schema_version: "1.0"`) capturing:
- `source_asset_id` and verified `source_path`
- `source_start`, `source_end`, `output_duration`
- `video_transforms` (`aspect_ratio`, `target_width`, `target_height`, `reframe_mode`, `fps`)
- `audio_transforms` (Phase 1 pass-through/AAC; Phase 3 loudness/ducking)
- `captions`, `overlays`, `branding`, `transitions` (structured extension slots for Phase 3–4)
- `export_settings` (`encoder`, `crf_or_cq`, `preset`, `audio_bitrate`)
- `editing_rationale`

In Phase 3, EDL export will additionally support OpenTimelineIO (`.otio`) interchange.

## 4. Local-First & Future SaaS Migration Path

- **Local Phase (Phases 1–5)**: SQLite database in `CLIPFORGE_DATA_DIR`, local disk storage, local FFmpeg/NVENC rendering, local Faster Whisper & Ollama AI, zero mandatory subscriptions.
- **SaaS Phase (Phase 6+)**:
  - Swap `CLIPFORGE_DATABASE_URL` to PostgreSQL and enable tenant-scoped queries via `workspace_id`.
  - Introduce `StorageBackend` adapter (LocalFS vs S3-compatible object storage).
  - Replace local background worker thread pool with distributed queue (Redis/Celery or Temporal) for cloud rendering workers.
  - Add OAuth/JWT authentication, RBAC, usage metering, and Stripe billing cleanly in front of existing service boundaries.
