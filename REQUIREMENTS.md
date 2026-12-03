# ClipForge AI — Requirements Specification

## 1. Functional Scope

ClipForge AI transforms long-form videos into platform-ready short-form clips across Instagram Reels, TikTok, YouTube Shorts, Facebook Reels, paid clipping campaigns, gaming, podcasts, interviews, education, tech reviews, entertainment, business ads, and sports commentary—without hardcoding campaign or category rules into source code.

## 2. Core Non-Negotiable Principles

1. **Functional over decorative**: Every visible control performs a real operation backed by persisted state.
2. **Never fabricate data**: No mock analytics, fake transcripts, simulated render progress, or synthetic compliance passes.
3. **Preserve original media**: Source videos, audio, and assets are never modified or deleted by default; derived files live in `CLIPFORGE_DATA_DIR`.
4. **Local-first & open-source**: Core workflows run locally on Windows without mandatory subscriptions or paid APIs.
5. **Configuration-driven rules**: Campaign rules and editing profiles live in validated JSON config files.
6. **Evidence-based verification**: No milestone is marked complete until relevant automated tests pass with verified output.

## 3. Target Stack & Compatibility

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, shadcn/ui
- **Desktop**: Electron (Windows, `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`)
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic
- **Database**: SQLite (local), PostgreSQL-compatible schema (future SaaS)
- **Media Engine**: FFmpeg, FFprobe (Phase 1+); OpenCV, PySceneDetect (Phase 2+)
- **AI**: Faster Whisper, Ollama (local, Phase 2+); optional OpenAI & Anthropic (explicit opt-in)
- **Testing**: Pytest (backend), Vitest (frontend), Playwright (E2E)

## 4. Phase 1 Acceptance Criteria

Phase 1 is complete only when all of the following are implemented and verified by automated tests:

- [x] **Repository & Governance**: Git repo initialized with `ARCHITECTURE.md`, `ROADMAP.md`, `PROGRESS.md`, `REQUIREMENTS.md`, `SECURITY.md`, `.env.example`, and structured config templates.
- [x] **Hardware & FFmpeg Detection**: Backend detects real CPU, RAM, GPU/VRAM, disk space, FFmpeg/FFprobe versions, and supported hardware encoders (`nvenc`, `amf`, `qsv`, `libx264` fallback).
- [x] **Database & Persistence**: SQLite database created via Alembic migration; projects, media assets, clips, render jobs, and activity logs persist across restarts.
- [x] **Media Import**: Users can import local media files with extension/MIME validation, SHA-256 duplicate detection, FFprobe metadata extraction, thumbnail generation, search/filtering, and original-file preservation.
- [x] **Video Trimming & Vertical Export**: Users can create a project, preview source video, define start/end trim timestamps, generate a versioned EDL JSON, and export a real `1080x1920` (`9:16`) MP4 clip via FFmpeg (GPU-accelerated where available with CPU fallback).
- [x] **Render Queue**: Real background job queue with progress updates, render logs, job cancellation, retry of failed jobs, and restart recovery.
- [x] **Studio UI & Electron Desktop App**: Dark-mode React/Vite/Tailwind/shadcn UI wrapped in a secure Electron Windows app managing the local FastAPI sidecar and native file picker IPC.
- [x] **Automated Verification**: Pytest, Vitest, TypeScript builds, and Playwright E2E test all pass against real FFmpeg media.

## 5. Host Baseline Verified at Initialization

- **OS**: Windows 10/11 (x64)
- **CPU**: AMD Ryzen 7 7700X (8 cores / 16 logical processors)
- **RAM**: 31.1 GB
- **GPU**: NVIDIA GeForce RTX 4070 Ti SUPER (16,376 MiB VRAM, driver 616.64) + AMD Radeon integrated graphics
- **Disk**: `C:` ~39.6 GB free, `D:` ~28.1 GB free (storage path configurable via `CLIPFORGE_DATA_DIR`)
- **Toolchain**: Git 2.55.0, Node.js v24.16.0, npm 11.13.0, Python 3.12.10, FFmpeg/FFprobe 9.0.1-full_build
