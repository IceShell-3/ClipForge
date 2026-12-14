# Prompted find

Second Opus-category slice for ClipForge. An optional prompt on AI Analysis steers which continuous clip suggestions survive and how they rank. Empty prompt keeps today’s auto behavior.

Local-first. Media never leaves the machine. Optional Ollama on localhost improves semantic match; keyword matching always works without it. Product language stays ClipForge — never third-party product names or “virality.”

## Goals

- Let someone type what they want (“dunks”, “funny bit”, “product demo”) and get a rail that prefers those moments.
- Keep one screen, one Find clips action, one ranked rail.
- Work offline with keywords; use Ollama when reachable without failing the job when it isn’t.

## Non-goals

- Multi-moment stitch cuts or transitions.
- Animated captions, emoji overlays, or speaker-centered tracking reframe.
- Requiring a prompt (auto mode remains).
- Dual rails or a second score badge.
- Cloud models or sending media off the machine.
- Changing Accept → Studio or auto-render.

## Differentiation

Category inspiration only. Implementation is original: Whisper transcript + local keyword math, optional localhost Ollama on excerpts, continuous ranges, Signal score, Accept creates a draft. Do not mirror third-party trademarks, UI, or marketing scores.

## Flow

1. AI Analysis keeps video picker, editing profile, “Video already has captions”, and Find clips.
2. Above Find clips: optional **Prompt** field. Placeholder: `e.g. dunks, funny bit, product demo`. Max length 200 after trim. Empty or whitespace-only means no prompt.
3. Find clips creates one analysis job with optional `prompt`.
4. When scoring finishes, the rail lists up to eight suggestions as today. Accept and nudge unchanged in UX.
5. If a prompt was set and every window fails the match filter, the job completes with an empty rail and error/banner text: `No clips matched that prompt.`

## Pipeline

After probe, transcribe, and signal collection (unchanged):

1. Build candidate windows as today (sentence/pause starts, pacing band).
2. If prompt is set:
   - Compute **keyword_match** for every window.
   - Scan the transcript for keyword hits; grow up to **3** extra windows from those starts into the profile pacing mid-length, snapping to a sentence start within 0.4s when possible. Skip a seed if overlap with an existing window (intersection/shorter) is above 0.5.
   - Local pre-score with keyword match included (see weights). Overlap-cull, then take up to **12** survivors.
   - If Ollama is reachable, score those survivors for **semantic** match (sequential or low concurrency). Cancel checks between calls, same spirit as opening pull.
   - Set `match` per blend rules. Drop windows with `match < 0.25`.
   - Re-rank, overlap-cull, keep top 8.
3. If prompt is empty: skip match, seeds, and filter; scoring is the stronger-hooks path only.

Opening-pull / hook scoring from the prior slice remains. Prompt match is an additional measurement when a prompt is present.

## Match scoring

### Keywords (always when prompt set)

- Tokenize the prompt on whitespace. Drop a small stopword list (`a`, `an`, `the`, `of`, `to`, `and`, `or`, `for`, `in`, `on`, `at`, `is`, `it`).
- For a window, `keyword_match` = (count of prompt tokens that appear at least once in the window’s words) / (count of prompt tokens), case-insensitive, punctuation stripped from word edges. Clamp 0–1. If no tokens remain after stopword drop, `keyword_match = 0`.
- Phrase bonus: if the normalized full prompt appears as a contiguous substring of the window’s joined transcript, `keyword_match = max(keyword_match, 0.85)`.

### Optional Ollama semantic

Settings reuse `CLIPFORGE_OLLAMA_BASE_URL`, `CLIPFORGE_OLLAMA_MODEL`, `CLIPFORGE_OLLAMA_HOOK_TIMEOUT_MS` (same timeout budget is fine for this slice; do not add a second timeout setting unless needed).

When reachable:

- For each of up to 12 survivors, send the user prompt, ~24-word excerpt, start/end seconds. Ask for a single float 0–1: how well does this clip answer the prompt?
- Invalid/timeout → `None` for that window.
- Never send the media file.

### Blend

- No semantic for that window: `match = keyword_match`
- With semantic: `match = 0.4 * keyword_match + 0.6 * semantic`

### Weights when prompt is set

- Reserve **0.35** of the Signal score for `match`.
- Take the existing renormalized measurement weights (hook, energy, speech, boundary, motion — and opening-pull blend already inside hook) and scale them to sum to **0.65**.
- Signal score = round((0.65 * non_match_weighted_sum + 0.35 * match) * 100).

When prompt is empty, do not include `match` in the sum.

### `match_source` on the job

- `none` — no prompt
- `ollama` — prompt set and at least one window got a semantic score
- `keywords` — prompt set and no semantic scores succeeded

## Hit-seeded windows

- Find indices where a prompt token matches a transcript word.
- From that word start, grow forward to approximately `(min_len + max_len) / 2` on word ends, clamped to the pacing band and file duration.
- Prefer starting at a sentence-start index within 0.4s of the hit when one exists.
- Cap **3** successful injections per job.

## Reasons

Existing clause rules (measurement ≥ 0.5 to name a clause) remain.

When prompt is set and `match ≥ 0.5`:

- Prefer `"matches your prompt"` as the match clause.
- If exactly one prompt token accounts for all keyword hits in the window, `"mentions <token>"` is allowed instead (token lowercased).
- Never viral / entertainment / third-party product terms.

## Nudge

- Recompute keyword_match for the new range; set `match = keyword_match`; clear semantic.
- Do not call Ollama on nudge.
- Re-apply weight blend if the job had a prompt; if `match` falls below 0.25 after nudge, keep the suggestion but the score will reflect the low match (do not delete the row on nudge).

## UI

- Prompt input above Find clips; included in `startAnalysis(mediaAssetId, editingProfile, sourceHasCaptions, prompt?)`.
- Running + Ollama match stage: `Matching prompt with Ollama.` (use stage `prompt_match` while semantic calls run, then finish as today).
- Completed this session with prompt and `match_source=keywords`: quiet `Prompt matched with keywords.` (session-only; same pattern as opening-pull signals note).
- Empty rail after prompted filter: `No clips matched that prompt.`
- Empty prompt: no new status chrome for match.

## Persistence and API

- `POST /api/analysis` body adds optional `prompt: string | null` (default null). Trim server-side; empty → null. Reject if longer than 200 characters after trim (400).
- `analysis_jobs.prompt`: nullable text.
- `analysis_jobs.match_source`: string, default `none`.
- Suggestion `components` may include `match`, `keyword_match`, `semantic` (null when absent).
- Migration + `ensure_runtime_schema` follow existing patterns.
- Job response includes `prompt` and `match_source`.

## Failures

- Ollama unreachable/slow/bad JSON: continue with keywords; job does not fail.
- Prompt too long: 400 on create, job not enqueued.
- Whisper/FFmpeg/probe failures: fail the job as today.
- No windows survive `match < 0.25`: completed with empty suggestions and the no-match message.

## Tests

- Pure: tokenization/stopwords, phrase bonus, blend, 0.25 filter, weight scale 0.65/0.35, hit-seed cap and overlap skip.
- Fake Ollama: success → `match_source=ollama`; failure → `keywords`.
- API: prompt persisted; overlong prompt 400; no-match completed banner path.
- Vitest: prompt sent on Find clips; Ollama match progress copy; session keywords note; no-match message.
- No live Ollama in CI.

## Components (expected touch points)

- `backend/app/services/analysis/score.py` or a small `prompt_match.py` — keyword + blend helpers
- `backend/app/services/analysis/ollama_hook.py` or sibling — semantic prompt call (keep media-free)
- `backend/app/services/analysis/candidates.py` / `jobs.py` — seeds, filter, weight blend, stage `prompt_match`
- Models, migration, API, frontend AnalysisPage + types + tests

## Out of scope (later)

Stitch highlight reels · animated captions / subject reframe · cloud consent gates · renaming Signal score.
