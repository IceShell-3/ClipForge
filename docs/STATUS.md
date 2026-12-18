# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 1 — Media import and deterministic export (**implementation complete; awaiting acceptance before Phase 2**).

Phase 0 — Foundation (**accepted** 2026-12-18).

## Phase 1 completed

- SQLite workspace (`projects`, `assets`, `jobs`, `edl_revisions`, `exports`) with migration `001_phase1`.
- Local `.mp4`/`.mkv` import via FFprobe; fingerprint; source never copied/mutated.
- EDL v1 validation (no overlaps, in-range, schemaVersion 1) + revision commit.
- Render: per-clip encode → concat copy → duration check → atomic `.partial.mp4` replace; cancel; disk preflight; output collision refused unless `--overwrite`.
- CLI: `workspace init`, `project create`, `asset import`, `edl commit`, `render`, `job get|cancel`.
- Contracts: `packages/contracts/schemas/edl.v1.json`.
- Plan: `docs/superpowers/plans/2026-12-18-phase-1-media-import-export.md`.

## Commands and evidence

```powershell
.\tools\bootstrap.ps1   # already done for Phase 0

Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# 17 passed in 4.81s
Set-Location ..

# CLI smoke (synthetic): workspace init → import → two-cut EDL → render
# job status=succeeded, output file exists, expected duration ~1100ms (got 1121ms)
```

## Acceptance

| Gate | Check | Result |
|---|---|---|
| A1 | Doctor / tiny encode | **PASS** (Phase 0) |
| A2 | Supported MP4 import; unsupported/URL rejected; source hash unchanged | **PASS** (integration tests) |
| A5 | Render valid MP4; no watermark; duration tolerance | **PASS** (synthetic two-cut + CLI smoke; NVENC/libx264 path) |
| CPU fallback | libx264 usable | **PASS** (doctor lists it; encode prefers NVENC when available) |
| Cancel | No final output on cancel | **PASS** |
| Output collision | Fails without overwrite | **PASS** |
| Unicode path import | **PASS** |
| Silent (no-audio) source | **PASS** (video-only export) |
| VFR dedicated sync fixture | **NOT VERIFIED** |
| Owned gameplay cut | **NOT VERIFIED** (no owned recording exercised this session) |
| Legacy studio untouched | **PASS** |

## Codec gaps

See `engine/README.md`: Phase 1 accepts local MP4/MKV only; HEVC/VP9/HDR not claimed; captions not rendered; VFR not specially fixture-tested.

## Blockers before Phase 2

None for starting local analysis work.

Deferred: Rust/Tauri (Phase 4); speech models (Phase 2); FFmpeg redistribute review; owned-gameplay benchmark when you provide a path.

## Next smallest task

After you accept Phase 1: Phase 2 — bounded local feature extraction (audio RMS, optional faster-whisper with explicit install, motion/scene), immutable analysis runs. No LLM.
