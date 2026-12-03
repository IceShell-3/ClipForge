# ClipForge AI — Development Roadmap

This roadmap tracks ClipForge AI across six structured delivery phases. Each phase is decomposed into small, testable milestones verified with automated tests and Git checkpoints before advancing.

## Phase 1 — Foundation (Current)
- **M1.0**: Workspace bootstrap, Git initialization, Python 3.12 + `.venv`, governance docs (`ARCHITECTURE.md`, `ROADMAP.md`, `PROGRESS.md`, `REQUIREMENTS.md`, `SECURITY.md`), `.env.example`, starter JSON config schemas.
- **M1.1**: FastAPI backend core, Pydantic v2 settings, SQLAlchemy 2.0 + SQLite + Alembic migrations, safe FFmpeg/FFprobe wrapper (argv arrays only), real hardware & GPU encoder capability probe (`GET /api/system/capabilities`), Pytest baseline.
- **M1.2**: Media library import with file/MIME validation, SHA-256 duplicate detection, original-file preservation, FFprobe metadata extraction, FFmpeg thumbnail generation, search/filter, HTTP Range streaming, Pytest integration suite using synthetic FFmpeg media.
- **M1.3**: Project CRUD & persistence, clip trim definitions, EDL v1 JSON generation, vertical `9:16` (`1080x1920`) export (`center_crop` & `blur_pad`), NVENC/AMF/QSV hardware acceleration with `libx264` CPU fallback, durable render queue (progress, ETA, logs, cancel, retry, restart recovery), Dashboard real metrics endpoint, Pytest verification.
- **M1.4**: Dark-mode studio frontend (React, TypeScript, Vite, Tailwind CSS, shadcn/ui) with functional Dashboard, Media Library, Project Studio (video preview + trim controls + vertical export), Render Queue, and honest empty-state views for future phases; Vitest tests.
- **M1.5**: Secure Electron Windows desktop shell (`contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, narrow IPC bridge, FastAPI sidecar lifecycle), PowerShell setup/dev/test scripts, full Pytest + Vitest + Playwright E2E verification, Git checkpoint.

## Phase 2 — AI Analysis
- Local Faster Whisper transcription (CUDA GPU acceleration on RTX 4070 Ti SUPER with CPU fallback) + cached word-level transcripts and low-confidence flagging.
- PySceneDetect scene boundary detection, audio energy/silence analysis, OpenCV motion intensity analysis.
- Local Ollama LLM integration (plus opt-in OpenAI/Anthropic with explicit consent gate) for semantic dialogue & narrative analysis.
- Configurable weighted highlight scoring engine (0–100 AI-generated estimates: Opening Hook 25%, Entertainment 20%, Retention 20%, Narrative Completeness 15%, Visual Interest 10%, Campaign Relevance 10%).
- Interactive AI Analysis Workspace UI with clickable transcript, scene markers, highlight cards, and manual boundary overrides.

## Phase 3 — Automatic Editing & Timeline Studio
- Automatic captions (word highlighting, styles, fonts, colors, line wrapping, platform safe-zone detection, SRT/ASS export, manual edits).
- Dynamic reframing, OpenCV/MediaPipe speaker & object tracking, picture-in-picture, split-screen, smooth zooms, jump cuts, silence removal.
- Full reusable & custom Editing Profiles (`config/editing_profiles/*.json`).
- Functional multi-track Timeline Video Editor (video, audio, text, branding tracks; trim, split, rearrange, volume/fade, crop/zoom, transitions, overlays, end cards, undo/redo).
- Full EDL v2 with OpenTimelineIO (`.otio`) interchange.
- Audio engineering pipeline (LUFS loudness normalization, dialogue enhancement, peak limiting, noise reduction, music ducking, clipping detection).
- Automatic thumbnail/cover generator using approved video frames.
- Batch rendering queue with configurable CPU/GPU concurrency limits.

## Phase 4 — Campaign Intelligence, Compliance & QA
- Campaign Manager (import descriptions, PDFs, screenshots, branding assets, example videos; rates, min/max payouts, remaining budget, deadlines, permissions, archiving).
- AI-assisted campaign rule extraction with mandatory human review/confirmation and ambiguity/contradiction flagging.
- Structured Campaign Compliance Engine (Passed / Failed / Manual Review Required / Not Applicable—never promising guaranteed approval).
- Optional configurable Ethical & Halal Content Filter (user-controlled category exclusions, music-disable toggle, uncertainty flagged for manual review without religious rulings).
- Automated Clip QA Engine (resolution, aspect ratio, fps, A/V sync, caption sync, black/corrupted frames, clipping, safe zones, required disclosures/branding, duplicate check) producing human-readable QA reports and approval workflow.

## Phase 5 — Business Features (Analytics & Earnings)
- Earnings Engine supporting configurable CPM, min/max payouts, payout cap scope, campaign budget & remaining budget, eligible views, payment status, production costs, platform fees, profit, and strict separation of Estimated vs Approved vs Received payouts.
- Real Analytics tracker (authorized API integrations where configured + structured manual entry; zero fabricated metrics).
- Performance feedback loop correlating real clip metrics against editing profiles.
- Exportable CSV/JSON/PDF business & campaign reports.

## Phase 6 — Commercial Preparation & SaaS Readiness
- Comprehensive security audit & dependency/license inventory.
- Performance optimization (proxy video generation, incremental render caching, VRAM/disk guardrails).
- Windows installer packaging (`electron-builder` NSIS/MSIX) and signed update strategy.
- PostgreSQL migration verification & SaaS deployment guide (auth, multi-tenant workspaces, object storage, cloud render workers, Stripe billing).
- Full end-to-end automated regression suite.
