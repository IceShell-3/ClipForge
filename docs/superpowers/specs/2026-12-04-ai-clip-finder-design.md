# AI clip finder

Suggestion-first analysis for ClipForge. A person picks a video and an editing profile, runs one local job, and gets up to eight ranked suggestions in a player-and-rail screen. Accept writes a draft clip and opens Project Studio. Export stays a separate Studio action.

This slice does not call Ollama or any cloud model. Media never leaves the machine. The only network use is downloading the Whisper small weights on first transcription, into the local data directory.

## Flow

1. The AI Analysis screen has a video picker, an editing profile picker, and Find clips. The profile starts as the editing profile on the newest project for that video, or `podcasts` when there is no such project. The Media Library "Find clips" action on a video switches to that screen with the video already selected. It does not start the job.
2. Find clips creates one analysis job. A second request waits in queue. The screen names the running stage.
3. When scoring finishes, the rail lists up to eight suggestions. The first is selected.
4. The player plays that range. The area under the player shows the signal score, a one-line reason, and a transcript excerpt.
5. Nudge in steps the start earlier, to the next word or scene boundary. Nudge out steps the end later, the same way. Each step rescores from cached signals. A step that would leave the profile's length band, or that has no further boundary, leaves the suggestion unchanged and shows the reason.
6. Accept creates a project when this video does not already have one with the same editing profile. It creates a draft clip with the suggestion's in and out, the profile's aspect ratio and reframe mode, `ai_score`, and `selection_rationale`. When the source has no caption track, the job was not started with "Video already has captions" ticked, and the suggestion has words, Accept also attaches TikTok-style captions. It does not enqueue a render. The app opens Project Studio on that project and clip.

Shrinking a suggestion is done in the Studio after Accept.

## Screen

The existing left nav stays. AI Analysis replaces the Phase 2 placeholder. The badge shows "running" while a job is active, otherwise the suggestion count for the latest job.

The screen is a player and a rail:

- Header: filename, duration, selected profile.
- Above Find clips: a "Video already has captions" checkbox, unchecked by default. Ticking it means the video has captions burned into the picture, so the job generates no TikTok captions. The app cannot detect burned-in captions automatically.
- Left: player locked to the selected range, excerpt, reason, signal score, Nudge in, Nudge out, Accept. When the suggestion has words and captions are generated for the job, the player draws TikTok-style captions over the frame: up to three words, centered, bold white, the current word yellow.
- Right: ranked rail. Each row shows score, start–end, duration, and a short reason. Selecting a row loads it in the player.

Running, failed, and no-speech states:

- Running shows the stage name, a progress percent, and Cancel. If Whisper is on CPU, the screen says "Transcribing on CPU."
- A queued job says another analysis is using the machine.
- Failure, cancel, and restart leave the rail empty and show the job's real message. Retry starts a new job and reuses cached signals.
- No detected words still returns energy and motion suggestions, with the banner "No speech detected. Scores use audio energy and motion only." The excerpt is empty.
- A video shorter than the profile's minimum length finishes completed, with an empty rail and "Video is shorter than this profile's clip length."

## Pipeline

Stages, in order, for one video:

1. Probe with the existing FFprobe wrapper.
2. Transcribe with faster-whisper, model `small`, word timestamps on, language auto. Weights download into `data/models/whisper`. The job tries CUDA float16 first and, if that load fails, retries on CPU int8. The job records which device it used.
3. Scene cuts from FFmpeg's scene score at threshold 0.27.
4. Audio energy: RMS in 0.5 second windows from a decoded mono 16 kHz stream.
5. Motion: FFmpeg samples 2 fps at 160 px wide. Each second stores the mean absolute frame difference. No separate OpenCV motion pass.
6. Score. Persist up to eight suggestions.

A stage that already has a fresh cache returns immediately. Progress is probe 5%, transcribe 70%, scenes 80%, audio 88%, motion 95%, score 100%.

Cache lives in `data/analysis/{asset_id}/` with `manifest.json` (`sha256`, `whisper_model`), `transcript-small.json`, `scenes.json`, `audio-energy.json`, and `motion.json`. If the asset's stored SHA-256 does not match the manifest, the directory is deleted and rebuilt. The source file is never modified or deleted.

## Suggestions and score

When the transcript has words, candidate windows snap to word edges. A window starts on a sentence start: the first word of the file, a word after `.`, `?`, or `!`, or a word after a pause of at least 0.35 seconds. If no sentence start fits the length band, any word start is used. When the transcript has none, windows of the same length slide across the file on the 0.5 second energy grid and snap to a scene cut when one falls within 0.4 seconds of an edge. Length comes from the profile `pacing` field:

- `fast`, `dynamic`, `timing_sensitive`: 8–20 seconds.
- `measured`, `clear`, `structured`: 15–45 seconds.

Sort windows by score, highest first. Drop a window when its overlap with an already kept window, measured as intersection divided by the shorter duration, is above 0.5. The rail keeps the top eight.

Five measurements, each clamped to 0–1:

| Profile weight | Measurement |
| --- | --- |
| `opening_hook` | Mean energy in the first 2 seconds of the window versus the mean energy of the rest of the window. 1 when the opening is at least twice as loud, scaled linearly below that, 0 when it is not louder. Speech fills most seconds, so word presence does not count |
| `entertainment_value` | Mean audio energy in the window versus the file median |
| `retention_potential` | Share of the window covered by words |
| `narrative_completeness` | 1 when the start is within 0.4 seconds of a scene cut or a word gap of at least 0.35 seconds, and the end is on a word edge. 0.5 when only one side matches. 0 otherwise |
| `visual_interest` | Mean motion in the window versus the file median |
| `campaign_relevance` | Dropped |

Remaining weights are divided by their sum so they still total 1. The signal score is the weighted sum times 100, rounded to the nearest integer.

The reason is one sentence of up to three clauses. Take the two measurements with the highest weighted contribution. Name a clause only when its measurement is at least 0.5. If the boundary measurement is 1 and is not already one of those two, add it. Clause text is fixed:

- hook: "hook in the opening"
- energy: "audio peak"
- speech: "speech through the clip"
- boundary: "in-point on a sentence"
- motion: "motion peak"

The score label in the UI is "Signal score". The UI does not say entertainment, narrative, viral, or campaign.

The excerpt is the first twelve words inside the range. It is empty when there are no words.

## TikTok captions

Generate captions only when all three are true: the source has no subtitle stream, no sidecar `.srt`, `.vtt`, `.ass`, or `.ssa` with the same filename stem, and the analysis job was not started with "Video already has captions" ticked. The suggestion must also have at least one word inside the clip. If any check fails, store no captions and burn nothing. Never invent caption text.

Cues are groups of at most 3 words, also breaking before a group would pass 18 characters. Times in the ASS file are relative to the clip start, because the export seeks to that start. Preview cues keep absolute source times.

The ASS style is named `TikTok`. PlayRes matches the export frame (1080×1920 for 9:16). Font is Arial bold. Size is `round(width * 0.072)`. Alignment is 5 (middle of the frame). Spoken fill is yellow `&H0000FFFF`, unspoken fill is white `&H00FFFFFF`, outline is black `&H00000000` at thickness 8. Each word uses a `{\kfN}` karaoke tag, with N in centiseconds and a minimum of 1.

Accept writes `caption_cues_json` on the clip and an `.ass` file under `data/captions/`. The Studio player uses the same overlay. Export appends a `subtitles` filter for that file. A source that already has captions is exported without this filter.

## Persistence and API

Alembic revision adds `analysis_jobs` and `analysis_suggestions`.

`analysis_jobs`: id, asset id, editing profile, status (`queued`, `running`, `completed`, `failed`, `cancelled`), stage, progress percent, error message, whisper model, device, timestamps.

`analysis_suggestions`: id, job id, asset id, rank, start, end, score, reason, excerpt, components JSON, accepted clip id nullable.

A single worker thread runs jobs, using the same restart rule as renders: a job still `running` when the process starts becomes `failed` with "Interrupted by restart." Queued jobs start after that.

Endpoints:

- `POST /api/analysis` with `media_asset_id`, `editing_profile`, and optional `source_has_captions` (default false). Video assets only. Unknown profile or missing asset is a 400 or 404.
- `GET /api/analysis/{job_id}` returns the job and its suggestions.
- `GET /api/analysis?media_asset_id=` returns the newest job for that video.
- `POST /api/analysis/{job_id}/cancel`
- `POST /api/analysis/{job_id}/retry` creates a new job for the same asset and profile.
- `POST /api/analysis/suggestions/{id}/nudge` with `edge` of `start` or `end`.
- `POST /api/analysis/suggestions/{id}/accept` returns `project_id` and `clip_id`.

Accept, in one transaction:

- Reuse the newest project whose source asset and editing profile match. Otherwise create a project named "{filename without extension} Clips", with that profile and `target_platform` `tiktok`.
- Aspect ratio and reframe mode come from the profile JSON.
- Clip title is the first six words of the excerpt, or "Suggestion {rank}" when the excerpt is empty.
- Set `ai_score` and `selection_rationale` from the suggestion. Status is `draft`.
- Store the new clip id on the suggestion.

Nudge chooses the nearer of the next word edge and the next scene cut in the requested direction, skipping a boundary already within 0.1 seconds. It then rescores and rewrites the reason, excerpt, and rank order for that job.

## Components

- `backend/app/services/analysis/captions.py` — existing-caption detection, TikTok cue groups, ASS text.
- `backend/app/services/analysis/score.py` — pure scoring, reason text, weight renormalization.
- `backend/app/services/analysis/candidates.py` — pure windows, snap, overlap removal, nudge step.
- `backend/app/services/analysis/transcribe.py` — faster-whisper, cache read and write.
- `backend/app/services/analysis/signals.py` — probe, scenes, audio energy, motion, cache.
- `backend/app/services/analysis/jobs.py` — queue, cancel, restart recovery, accept.
- `backend/app/api/analysis.py` — the routes above.
- `frontend/src/pages/AnalysisPage.tsx` — player and rail, replacing the analysis placeholder.
- Media Library gets a Find clips action for video assets only.

The Studio player draws the same caption overlay for a clip that has cues. The render queue burns the ASS file when one is attached.

## Failures

- Model download failure fails the job with the download error. The rail stays empty.
- Cancel of a queued job marks it `cancelled` without starting. Cancel of a running job stops the worker's current subprocess.
- CUDA missing is not a failure. The job records `cpu` and the screen says so.
- Accept failure stays on AI Analysis and shows the error.
- Suggestion times must fall inside the asset duration. Cache and model paths must stay under the configured data directory.

## Tests

- Pure tests, with fixed numbers and no model download, cover scoring, renormalization, windows, overlap removal, nudge, caption skipping, and TikTok ASS karaoke.
- The job runner is tested with a stand-in transcriber and a short FFmpeg video. Cases include no speech, cancel, and restart recovery.
- Accept creates a draft clip with the score and reason and does not create a render job.
- A Vitest test renders the running state, the error state, and a successful Accept call.
- A slow test may run faster-whisper `small` when that model is already on disk. It skips otherwise. `scripts/test.ps1` does not download the model.

## Out of scope

Ollama, OpenAI, Anthropic, speaker tracking, the timeline editor, campaigns, compliance, earnings, automatic rendering, and a full transcript editor. Caption styling beyond the single TikTok style above is out of scope.
