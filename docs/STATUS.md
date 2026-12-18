# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 2 — Local analysis engine (**implementation complete; awaiting acceptance before Phase 3**).

- Phase 1 — Media import/export (**accepted** 2026-12-18)
- Phase 0 — Foundation (**accepted** 2026-12-18)

## Phase 2 completed

- Migration `002_analysis`: `analysis_runs`, `transcript_segments`, `feature_windows`, `registered_models`
- Stages: audio RMS/peak (16 kHz mono pipe), vision (~1 fps gray 320×180), optional speech via registered local faster-whisper only
- 2s feature windows with robust audio norms + missing flags
- Cache reuse on identical fingerprint + config hash; speech flag changes config
- CLI: `analysis start|get`, `model register --path` (no download)
- Plan: `docs/superpowers/plans/2026-12-18-phase-2-local-analysis.md`

## Commands and evidence

```powershell
Set-Location engine
.\.venv\Scripts\python.exe -m pytest
# 20 passed in 5.52s
Set-Location ..
```

## Acceptance

| Gate | Result |
|---|---|
| Non-speech features without model | **PASS** |
| Silent source → missing_audio, vision present | **PASS** |
| Tone fixture → audio energy | **PASS** |
| Cache hit on repeat analysis | **PASS** |
| Speech requested without model still completes | **PASS** (`missing_speech`) |
| No auto model download | **PASS** (register local dir only) |
| A10 60-minute founder benchmark | **NOT VERIFIED** (no owned long recording run) |
| Real faster-whisper transcription | **NOT VERIFIED** (package/model not installed on this host) |

## Blockers before Phase 3

None for draft planner work.

Deferred: install/register a local whisper model when you want speech timestamps; run a 60-minute owned file for A10 numbers.

## Next smallest task

After Phase 2 acceptance: Phase 3 — deterministic draft planner, revisions/edit ops, caption mapping/SRT.
