# Gemini analysis with consent gate

Optional Gemini scoring for the two jobs Ollama already does: opening pull and prompted find. Local transcription, local signal scoring, and Ollama stay. Gemini never proposes new clip windows.

## Goals

- When external-AI consent and a Gemini API key are both set, score candidate windows with Gemini before Ollama.
- If a Gemini call returns no 0–1 score, score that window with Ollama when Ollama is reachable. If both miss, keep local signals (and keyword prompt match) for that window.
- A Gemini failure must not fail the analysis job.
- Send only the text Ollama already sends. No media files, frames, or filesystem paths leave the machine.

## Non-goals

- Gemini proposing clip ranges.
- Replacing Faster-Whisper, local scoring, or Ollama.
- An in-app consent toggle. Consent stays `CLIPFORGE_EXTERNAL_AI_CONSENT` (default false).
- Remotion, Electron, or a new cloud provider besides Gemini.
- Logging or returning the API key.

## Consent and config

- Call Gemini only when `external_ai_consent` is true and `gemini_api_key` is non-empty.
- Settings (prefix `CLIPFORGE_`):
  - `gemini_api_key` — default empty string. Env: `CLIPFORGE_GEMINI_API_KEY`.
  - `gemini_model` — default `gemini-2.5-flash`.
  - Reuse `ollama_hook_timeout_ms` as the Gemini HTTP timeout.
- Send the key in the `x-goog-api-key` header. Do not put it in the URL, logs, or API responses.
- `.env.example` may list an empty `CLIPFORGE_GEMINI_API_KEY` placeholder. Never commit a real key.

## What is sent

Same facts as the Ollama prompts today:

- Opening pull: opening words, clip length in seconds, opening RMS, rest-of-clip RMS. Reply must be a single number from 0 to 1.
- Prompt match: the user prompt, clip excerpt, clip span in seconds. Reply must be a single number from 0 to 1.

## Job behavior

For each pre-culled candidate window:

1. If Gemini is allowed, call Gemini for that window.
2. If Gemini is not allowed or returns nothing usable, call Ollama for that window when Ollama is reachable.
3. Otherwise leave that window’s pull or semantic match unset.

`hook_source` after the job:

- `gemini` if any opening-pull score came from Gemini
- else `ollama` if any opening-pull score came from Ollama
- else `signals`

`match_source` after the job, when a prompt was set:

- `gemini` if any prompt-match score came from Gemini
- else `ollama` if any prompt-match score came from Ollama
- else `keywords`

Both labels fit the existing `String(16)` columns. No migration.

Progress copy names the provider the stage is allowed to try first. Per-window fallback does not change the progress line mid-stage.

- Gemini allowed: `Scoring opening pull with Gemini.` and `Matching prompt with Gemini.`
- Gemini not allowed and Ollama in use: keep `Scoring opening pull with Ollama.` and `Matching prompt with Ollama.`

Completed copy:

- `hook_source == gemini`: `Opening pull from Gemini.`
- `match_source == gemini`: `Prompt matched with Gemini.`
- Existing signals and keyword lines stay as they are.

## Components

- `backend/app/services/analysis/gemini_hook.py` — reachability is “consent and key present”; `score_opening_pull` and `score_prompt_match` return `float | None`.
- `backend/app/services/analysis/jobs.py` — per-window Gemini-then-Ollama, then set `hook_source` / `match_source`.
- `backend/app/core/config.py` — the two Gemini settings.
- `frontend/views/AnalysisPage.tsx` — progress and completed lines above.
- Tests with a fake HTTP client. CI must not call Gemini or require a key.

## Failures

- Consent off or key missing: do not call Gemini.
- Timeout, non-2xx, or a reply that is not a number in `[0, 1]`: treat as no score and fall through.
- Job still completes on the local path when every remote call fails.

## Success criteria

- Consent off: analysis tests show no Gemini HTTP call; `hook_source` stays `signals` or `ollama` as today.
- Consent on with a fake Gemini 0–1 reply: `hook_source` or `match_source` is `gemini`.
- Fake Gemini error with Ollama available: that window still gets an Ollama score and the job completes.
- Frontend shows the Gemini progress and completed lines when those sources are set.

## Out of scope (later)

- In-app consent UI.
- Gemini clip proposals.
- Sending frames or audio to Gemini.
