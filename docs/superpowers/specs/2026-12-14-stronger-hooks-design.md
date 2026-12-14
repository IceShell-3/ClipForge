# Stronger hooks (Opus-category, ClipForge-original)

First slice of a longer roadmap to make ClipForge clipping feel competitive with cloud “long → shorts” tools, without copying any one product’s names, UI, scores, or models.

ClipForge stays local-first. This slice improves **opening pull** on existing continuous suggestions. Later slices (out of scope here): stitch reels, post polish (animated captions / subject reframe), prompted find.

## Goals

- Top suggestions more often open with a reason to keep watching in the first 1–2 seconds.
- Optional local LLM (Ollama) can score openings when installed; analysis always works without it.
- Product language stays ClipForge: “Signal score”, “opening pull”, editing profiles. Never “virality”, never third-party product names in the UI.

## Non-goals

- Multi-moment stitch cuts or transitions.
- Animated captions, emoji overlays, or speaker-centered tracking reframe.
- Natural-language prompt clipping.
- Cloud models or sending media off the machine.
- Changing Accept → Studio flow or auto-render.
- A second score badge or dual rail.

## Differentiation

This is category inspiration only. Implementation is original: local Whisper + FFmpeg signals, ClipForge reason clauses, optional Ollama on localhost, continuous time ranges, Accept creates a draft. Do not mirror third-party trademarks, marketing copy, score brands, or claim reverse engineering.

## Flow

Unchanged for the user: video + editing profile → Find clips → player and rail → nudge → Accept → Project Studio.

Under the hood, after candidate windows are built:

1. Build candidates as today (sentence/pause starts, pacing band, overlap ratio > 0.5 dropped, top 8).
2. For each window, compute **local opening features** from the first 2 seconds and the first spoken line.
3. If Ollama is reachable within settings, score that opening → 0–1 **pull**. On miss/timeout/bad response, skip pull.
4. Set measurement `opening_hook` from the blend rules below.
5. Score the rest of the measurements as today; Signal score remains the weighted sum × 100.
6. Persist `hook_source` on the job: `signals` or `ollama`.

## Local opening features

Always computed. Inputs: energy samples, words overlapping the window, file energy median.

| Feature | Definition | Range |
| --- | --- | --- |
| Loudness lift | Mean RMS in `[start, start+2)` versus mean RMS in `[start+2, end)`. Full credit when opening is at least twice the body (same scale as the current hook) | 0–1 |
| Question / punch | 1.0 if the first line in the opening ends with `?`; 0.5 if the first word matches a small fixed opener list (look, wait, stop, never, always, hey, wow); else 0 | 0 / 0.5 / 1 |
| Density | Share of the first 2 seconds covered by words, clamped 0–1 | 0–1 |
| Spike | Max RMS in the first 2 seconds versus `2 ×` file energy median, clamped 0–1 | 0–1 |

`local_hook` = `0.45 * loudness + 0.25 * question_punch + 0.15 * density + 0.15 * spike`.

## Optional Ollama pull

Settings (prefix `CLIPFORGE_`):

- `OLLAMA_BASE_URL` default `http://127.0.0.1:11434`
- `OLLAMA_MODEL` default a documented local tag (e.g. `llama3.2`); do not auto-download in CI
- `OLLAMA_HOOK_TIMEOUT_MS` default `5000`

When the base URL answers a cheap reachability check before scoring:

- For each candidate, send the first ~12 words in the window, the window length in seconds, and a one-line energy summary (opening mean vs body mean).
- Ask for a single float 0–1: would a cold viewer keep watching past the first two seconds? Reject non-numeric or out-of-range replies.
- Cap concurrency (e.g. sequential or max 2) so a job does not stampede the local machine.
- Any failure for a window leaves that window without `pull`.

If no window gets a pull (Ollama down or all failures), `hook_source` is `signals`. If at least one window got a pull, `hook_source` is `ollama` and windows without pull use `local_hook` only for `opening_hook`.

## Blend

- No pull for that window: `opening_hook = local_hook`
- With pull: `opening_hook = 0.4 * local_hook + 0.6 * pull`

`opening_hook` remains the profile weight formerly mapped from `opening_hook` in editing profiles. Other measurements (energy, speech, boundary, motion) and weight renormalization are unchanged. Campaign relevance stays dropped.

## Reasons

A clause is named only when its measurement is ≥ 0.5 (existing rule). Hook-related clauses (ClipForge voice):

- Prefer specific text when the matching local feature or pull is strong: “strong opening pull”, “question up front”, “loud cold open”
- Fallback: “strong opening pull” when `opening_hook ≥ 0.5` and no more specific clause applies
- Remove the old generic “hook in the opening” string
- Never use viral, entertainment, narrative, campaign, or third-party product terms

Boundary / energy / speech / motion clauses stay as today.

## Nudge

Nudge still snaps to word/scene edges and rescores. On nudge:

- Recompute local opening features for the new range.
- Do **not** call Ollama again. Drop any previous `pull` for that suggestion; `opening_hook = local_hook` after nudge.
- Keeps nudge snappy and avoids hammering Ollama while scrubbing.

## UI

- Progress: when the scoring stage uses Ollama, show “Scoring opening pull with Ollama.”
- After completion: if `hook_source` is `signals`, optional quiet note is allowed once (“Opening pull from local signals.”); do not nag every visit.
- Rail and player still show Signal score + one-line reason + excerpt.
- No second score, no dual rail, no badge rename.

## Persistence and API

- `analysis_jobs.hook_source`: string, `signals` or `ollama`, set when scoring finishes.
- `analysis_jobs.ollama_model`: nullable string, model id used when `hook_source` is `ollama`.
- Suggestion `components` JSON may include `local_hook` and `pull` (nullable) for rescoring/debug; UI does not display them in this slice.
- Migration or runtime schema guard consistent with existing Alembic + `ensure_runtime_schema` pattern.
- Existing analysis endpoints unchanged in shape except job payloads include the new fields.

## Failures

- Ollama unreachable, slow, or invalid JSON: continue with signals; analysis job does not fail.
- Whisper / FFmpeg / probe failures: fail the job as today.
- Media never leaves the machine. Ollama calls are localhost HTTP with transcript snippets and numeric summaries only — not the media file.

## Tests

- Pure tests: loudness / question / density / spike → `local_hook`; blend with and without pull; reason clause selection; nudge clears pull.
- Fake Ollama client: success path sets `hook_source=ollama`; timeout/error path sets `signals` and still returns suggestions.
- No live Ollama or model download in default CI.

## Components (expected touch points)

- `backend/app/services/analysis/score.py` — local features, blend, reasons
- New small client module for Ollama hook calls (e.g. `backend/app/services/analysis/ollama_hook.py`)
- `backend/app/services/analysis/jobs.py` / candidates scoring path — call hook layer, set `hook_source`
- `backend/app/core/config.py` — Ollama settings
- Models + migration / runtime schema for job fields
- `frontend/src/pages/AnalysisPage.tsx` + types — progress / quiet status line
- Spec sibling: this file; roadmap later for stitch / polish / prompts

## Out of scope (later roadmap)

B stitch highlight reels · C animated captions + subject reframe · D prompt-based find · cloud consent gates · renaming Signal score.
