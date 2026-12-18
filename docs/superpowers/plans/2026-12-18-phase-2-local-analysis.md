# Phase 2 — Local analysis engine

> Implement on `feat/phase-0-foundation`. Do not modify legacy studio. No LLM. No automatic model download.

**Goal:** Bounded local feature extraction: audio RMS/peak, optional speech (explicit model only), motion/scene sampling, 2s feature windows, immutable analysis runs with cache reuse.

**Architecture:** Stages under `engine/src/clipforge/analysis/`. Jobs type `analyze`. Cache key = asset fingerprint + audio stream + config hash + model manifest. Missing speech deps still complete non-speech features.

**Tech Stack:** Python stdlib + existing ffmpeg helpers; optional `faster-whisper` if already installed (never pip-installed by doctor/bootstrap without user action in this phase — speech stage skips cleanly).

## Global Constraints

- No network required after setup; `model install` only registers a local directory the user already has.
- Source read-only; cancel supported; stale fingerprint fails.
- Window size 2000ms; visual sample ~1 fps at 320x180.
- Do not claim game-event understanding.

## Tasks

1. Migration `002_analysis.sql` + analysis services  
2. `analysis/audio.py` streaming mono 16 kHz RMS/peak  
3. `analysis/vision.py` frame diff / histogram / scene flags  
4. `analysis/speech.py` optional faster-whisper adapter  
5. `analysis/pipeline.py` + CLI `analysis start|get` + `model register`  
6. Tests: silence, motion change, missing speech, cache hit, fingerprint change  
