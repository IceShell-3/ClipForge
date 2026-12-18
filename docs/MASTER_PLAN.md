# ClipForge AI — 2027 Master Development Plan

**Version:** 1.0 · 2026-12-16 · Founder: Jubran Alawdi  
**Status:** Proposed engineering specification, not an implemented or benchmarked application.  
**Working name:** ClipForge AI (trademark/domain not checked).  
**Mission:** Make high-quality automated video editing accessible to smaller creators.  
**MVP promise:** Turn a long gaming recording into a coherent, editable, publishable YouTube rough cut, locally, without a subscription or watermark.

## 0. Start here: how to use this with Cursor

1. Create an empty private Git repository named `clipforge-ai`, or open your existing project. Save this document as `docs/MASTER_PLAN.md`. If you already have code, Cursor must inspect and inventory it before making changes; do not blindly scaffold over it.
2. Read the master execution prompt in §16 and paste it into Cursor Agent. Ask it to create a work plan for **Phase 0 only**. Review the plan and changes.
3. Follow the numbered phase prompts in §17, one at a time. Each phase has a test gate. Do not tell Cursor to implement the entire file in a single pass.
4. Keep `docs/STATUS.md` current with completed work, exact commands, known failures, benchmark results, next task and decisions. Save a small Git commit after each verified milestone.
5. Use the same synthetic fixtures and owned gameplay recordings throughout. Never upload footage or transcripts to external AI tools without deliberate consent. Use Cursor's repository indexing/exclusions to keep private media and secrets out of context.
6. Keep this document as a source of truth. Document any deliberate scope changes in an ADR, not by silently expanding requirements.

### Decision summary

| Item | Decision |
|---|---|
| Customer | Small gaming YouTubers and streamers editing recordings into horizontal videos |
| Initial platform | Windows 11 x64; validate Windows 10 separately only if demanded |
| Founder machine | Ryzen 7 7700X, RTX 4070 Ti SUPER 16 GB VRAM, 32 GB RAM, NVMe SSD (free space unknown) |
| Time | 20–30 hours/week; plan on 25 |
| Initial budget | $0 incremental external spend; existing PC, internet, power and development tools are assumed, not actually free |
| Product | Desktop editor + website; website is a landing/download/optional account surface, not remote render infrastructure |
| Free tier | Local import, basic AI rough cut, review/edit, captions, project save and watermark-free 1080p export; no login required |
| Paid later | Advanced presets, batch workflows, optional account benefits; separately costed cloud jobs only after validation |
| First milestone | A command-line engine generates a watchable video from the founder's own recording |
| Release condition | Real Windows tests, license/distribution review, repeat customer use and reliable exports |

**Not a guarantee:** The feature quality, processing times, business milestones and future free hosting limits are hypotheses to test. Nothing in this plan establishes an actual benchmark or revenue result.

## 1. Product requirements and deliberate limits

### 1.1 Core user story

As a gaming creator, I want to reduce a 60–120 minute recording into a 10–25 minute YouTube video so I can spend less time reviewing dead footage while keeping control of what appears in the final video.

Typical session: import a video → choose target length and preset → analyze → generate edit → preview and adjust timeline → export → optionally save reusable project.

A user who declines AI model downloads can still use the manual editor and basic non-speech analysis. A user without a compatible GPU must have a slower CPU path. The application must clearly describe limitations before work starts.

### 1.2 Functional requirements (P0 = launch blocker)

| ID | Priority | Requirement |
|---|---|---|
| F01 | P0 | Import one local MP4 or MKV recording, H.264 video and common AAC/PCM audio; detect metadata, stream layout, missing audio, and unsupported formats explicitly |
| F02 | P0 | Original files remain read-only; project refers to them by asset ID; relink if moved |
| F03 | P0 | Scan local hardware, media tools, model availability, storage; select GPU or CPU; permit explicit model download |
| F04 | P0 | Analyze audio energy, speech, motion/activity and scene boundaries with persisted timestamps and progress |
| F05 | P0 | Generate a deterministic chronological rough cut with explanations and confidence indicators, using the selected target range |
| F06 | P0 | Edit keep regions: split, trim, remove, restore, reorder, undo, redo; duration updates immediately |
| F07 | P0 | Preview proxies/source segments; seek and navigate kept/removed footage; display waveform and speech transcript where available |
| F08 | P0 | Export 16:9 720p/1080p MP4; keep source frame aspect by letterboxing; 30 or 60 fps capped at requested/source rate; no branded watermark |
| F09 | P0 | Save projects locally, reopen offline, recover an interrupted session, cancel analysis/export, retry failures |
| F10 | P0 | Optional captions generated from transcription; English for initial quality validation; SRT sidecar and optional burned captions |
| F11 | P0 | Website explains/downloads desktop product and offers feedback; no media upload or browser-native editor at launch |
| F12 | P1 | Audio gain/normalization, optional approved zoom presets, lightweight comedy pacing presets; no external memes |
| F13 | P1 | Additional input codecs (HEVC/VP9), complex multiple voice/game audio tracks and extended durations after test evidence |
| F14 | Later | Paid entitlements/account linking, advanced presets, multi-file sessions and batch jobs |
| F15 | Later | Vertical short clips, thumbnail studio, SEO analytics, publishing, cloud rendering |

### 1.3 Scope guardrails

Do not implement a full professional NLE, multicam, arbitrary layers/animations, AI voice cloning, music generation, full automatic game-event recognition, custom neural network training, collaborative editing, mobile, browser renderer, scheduled publishing, live streaming, or user-to-user marketplace for the MVP. Do not scrape YouTube/Twitch or download third-party memes or music. Use owned/authorized footage. No exact recreation of proprietary editor interfaces.

Support one video asset per project at P0, with one selected audio stream mixed into the output. Preserve/inspect all audio streams in metadata so selection is possible. Support silent video by synthesizing silence if needed. Game genre is a preset hint, not a claim of understanding every gameplay event.

### 1.4 Quality and measurable user outcomes

- Output coherence: clip boundaries preserve context; don't turn a session into a random sequence of high-volume moments.
- Accuracy: cuts mapped to source timestamps; no fabricated dialogue or model-generated factual game events presented as observed.
- User control: every edit is reversible and no automatic upload or publishing.
- Goal: save at least 50% median active editing time relative to each pilot tester's usual comparable rough-cut workflow; measure manually.
- Proposed pilot: 10 creators, 20 owned/authorized recordings across at least 3 games, 30/60/120-minute lengths, voice and no-voice; record retained highlight recall, unwanted cuts, time to acceptable rough cut, render failures and repeat use.
- Gate for launch: median tester rates rough cut >= 3.5/5; >= 8/10 pilot users complete export without developer intervention; zero known P0 data-loss or security defects. Small pilot results are directional, not market proof.

## 2. Architecture and stack

### 2.1 Master architecture

```mermaid
flowchart TD
  Web[Public React website: docs & downloads] -. Optional future sign-in .-> Accounts[Hosted account & entitlements API - later]
  UI[Bundled React desktop UI] -->|Typed Tauri IPC| Rust[Tauri Rust host: validation, lifecycle, file access]
  Rust -->|Private framed JSON over child stdin/stdout| Engine[Local Python media engine]
  Engine --> DB[(Local SQLite)]
  Engine --> Media[User-approved source files: read only]
  Engine --> Cache[Proxies & features in project cache]
  Engine --> Models[Local speech & optional text models]
  Engine --> FF[FFprobe / FFmpeg subprocesses]
  FF --> Output[User-approved export path]
  Rust -->|Events: progress & job status| UI
```

**Trust boundaries:** Bundled desktop UI is not the public website. Do not load remote web pages inside a privileged WebView. Website cannot invoke local file operations. There is no required localhost HTTP listener in MVP. Tauri host launches and owns a single worker, sends framed messages, exposes narrow typed commands, and validates file chooser grants. The worker is a trusted installed binary, but its inputs, metadata and model responses are untrusted. It runs with the current user's permissions, not administrator. Job operations are isolated by directories and resource limits, not equivalent to an OS sandbox.

**Design choice vs initial idea:** Skip FastAPI in MVP: a private host-to-worker stdio contract has fewer exposed endpoints and authentication concerns. If a developer-only REST adapter is ever added, bind loopback, add random per-launch authentication, no permissive CORS, disable in release; it must not become a website bridge by accident.

| Layer | Selected approach | Why |
|---|---|---|
| UI | TypeScript strict, React, Vite, Tailwind or CSS modules, accessible component primitives | Reuse between website and desktop |
| Native host | Tauri 2, Rust, Windows WebView2 | Desktop shell, scoped IPC and managed worker |
| Engine | Python 3.11 or compatible pinned version, Pydantic, sqlite3, NumPy | Practical video & AI tooling; validate package matrix |
| Media | FFprobe JSON, FFmpeg controlled CLI subprocess, optional OpenCV | Reliable metadata, decode, render |
| Speech | faster-whisper / CTranslate2; small model initially; CPU int8 option | Local speech timestamps |
| Vision | Sampled low-resolution frame motion, scene changes (PySceneDetect or OpenCV after profiling) | Avoid heavy model costs |
| Reasoning | Deterministic scoring first; optional local model adapter (Ollama compatible) only after baseline | Reproducibility and resource control |
| Storage | SQLite, local project directories, JSON EDL interchange | Offline, inspectable |
| Tests | pytest, Vitest, React Testing Library; Rust cargo test; Windows smoke scripts | Independent contracts and regression coverage |
| Build | pnpm or npm workspaces (choose one), uv/venv with locked Python deps, Cargo.lock | Reproducibility |
| Web | static React/Vite deploy on a verified free tier, e.g. Cloudflare Pages | No server-side video costs |
| Optional future cloud | Supabase or comparable auth/Postgres; Stripe Checkout & webhook | Not needed for offline MVP |

No dependency version is promised by this spec. At Phase 0 pin tested Node LTS, package manager, Python, Rust and native libraries; record the exact FFmpeg build flags, model IDs/revisions/licenses and driver prerequisites. Use a checked Windows compatibility matrix. Do not install CUDA/cuDNN blindly; validate CTranslate2's requirements against the pinned version. For inference, start with GPU FP16 if supported, otherwise CPU int8; no parallel GPU jobs until measured.

### 2.2 Runtime storage and execution

Use a Windows per-user app-data location (resolve using platform API, not hardcoded username). Store project assets/metadata in a user-selected writable workspace; default under the app-data directory if the user agrees. Never copy a large source recording by default. Use one app/worker instance or explicit exclusive DB lock; one heavy active job, queued extra jobs. Analysis and rendering run off UI thread. Avoid putting media/cache in synchronized folders unless user chooses. Preflight disk for source, proxy, chunks and final temp output; show estimate and safety margin, fail before writing if insufficient, never delete source.

```text
%LOCALAPPDATA%/ClipForgeAI/
  settings.json
  models/<id>/<revision>/
  logs/ (rotated, redacted)
  projects.db
  projects/<project_uuid>/
    cache/<asset_fingerprint>/<analysis_config_hash>/
      probe.json
      proxy.mp4
      waveform.json
      features.jsonl
    temp/<job_uuid>/
    backups/
```

Use local SQLite as source of truth. External file references are immutable read-only inputs; output destination is selected through native save dialog. Export and interchange are copies, not the authoritative edit state.

### 2.3 Repository layout

```text
clipforge-ai/
  AGENTS.md                    # concise project rules; no secrets
  .cursor/rules/engineering.mdc
  README.md
  .gitignore
  .cursorignore
  package.json
  pnpm-workspace.yaml          # or npm workspaces, not both
  apps/
    desktop/
      src/{components,features,lib,state,styles}/
      src-tauri/
        src/{main.rs,commands.rs,worker.rs,paths.rs}
        capabilities/
        tauri.conf.json
        Cargo.toml
    web/
      src/{pages,components,styles}/
  packages/
    contracts/                 # versioned JSON Schema, generated TS
    ui/                        # only genuinely shared components
  engine/
    pyproject.toml
    src/clipforge/
      __main__.py
      protocol.py
      config.py
      db.py
      migrations/
      jobs.py
      media/{probe.py,proxy.py,render.py,ffmpeg.py}
      analysis/{audio.py,speech.py,vision.py,features.py}
      editing/{score.py,select.py,edl.py,captions.py}
      security/{paths.py,validation.py}
    tests/{unit,integration,fixtures}/
  tools/{bootstrap.ps1,doctor.ps1,smoke.ps1,benchmark.ps1}
  tests/{contracts,e2e}/
  docs/{MASTER_PLAN.md,STATUS.md,ARCHITECTURE.md,THREAT_MODEL.md,ADR/,LICENSES.md}
  .github/workflows/ci.yml
```

Ignore videos, model weights, cache, exports, DB/WAL, secrets, virtual envs, logs and private test clips in Git **and** Cursor indexing. Synthetic fixtures may be generated at test time; don't commit huge assets. Commit lockfiles, migrations, JSON schemas and reproducible fixture generation scripts.

## 3. Data model, migrations and lifecycle

### 3.1 SQLite baseline schema

Use integer milliseconds relative to normalized source media start (see §5 for precision). Primary IDs UUID text, ISO UTC timestamps, strict input validators. Use parameterized SQL and transactional writes. Enable foreign keys for each connection, WAL for local disk, busy timeout, single writer. Do not persist private tokens in SQLite. Store paths only locally.

```sql
CREATE TABLE projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  active_revision INTEGER,
  settings_json TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE assets (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
  source_path TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0),
  mtime_ns INTEGER NOT NULL,
  duration_ms INTEGER NOT NULL CHECK(duration_ms > 0),
  probe_json TEXT NOT NULL,
  audio_stream_index INTEGER,
  created_at TEXT NOT NULL
);
CREATE TABLE jobs (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK(type IN ('proxy','analyze','draft','render')),
  status TEXT NOT NULL CHECK(status IN ('queued','running','cancel_requested','cancelled','succeeded','failed','interrupted')),
  phase TEXT,
  progress REAL NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 1),
  input_json TEXT NOT NULL,
  result_json TEXT,
  error_code TEXT,
  error_message TEXT,
  created_at TEXT NOT NULL,
  started_at TEXT,
  ended_at TEXT
);
CREATE INDEX jobs_status_idx ON jobs(status, created_at);
CREATE TABLE analysis_runs (
  id TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
  job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id),
  source_fingerprint TEXT NOT NULL,
  config_hash TEXT NOT NULL,
  model_manifest_json TEXT NOT NULL,
  feature_schema_version INTEGER NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('running','complete','failed')),
  UNIQUE(asset_id,config_hash,source_fingerprint,job_id)
);
CREATE TABLE transcript_segments (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
  end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
  text TEXT NOT NULL,
  words_json TEXT,
  confidence REAL CHECK(confidence BETWEEN 0 AND 1)
);
CREATE INDEX transcript_time_idx ON transcript_segments(run_id,start_ms);
CREATE TABLE feature_windows (
  run_id TEXT NOT NULL REFERENCES analysis_runs(id) ON DELETE CASCADE,
  start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
  end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
  signals_json TEXT NOT NULL,
  PRIMARY KEY(run_id,start_ms)
);
CREATE TABLE edl_revisions (
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  revision INTEGER NOT NULL CHECK(revision > 0),
  parent_revision INTEGER,
  schema_version INTEGER NOT NULL,
  edl_json TEXT NOT NULL,
  reason TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(project_id,revision),
  FOREIGN KEY(project_id,parent_revision) REFERENCES edl_revisions(project_id,revision)
);
CREATE TABLE exports (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  job_id TEXT NOT NULL UNIQUE REFERENCES jobs(id),
  destination_path TEXT NOT NULL,
  preset_json TEXT NOT NULL,
  output_probe_json TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(project_id,revision) REFERENCES edl_revisions(project_id,revision)
);
```

Use `PRAGMA user_version` or a migration table, sequential migrations tested on clean DB and previous versions; backup before migration, fail without destructive reset. Treat `active_revision` as application-maintained pointer, validate same project + existing revision in the same transaction; never expose raw SQL. Store EDL snapshots, not multiple conflicting clip tables. The revisions API is optimistic-concurrency controlled. Undo/redo switches active pointer within a linear history; a new edit after undo creates a new branch and clears redo in UI, retaining old revisions for recovery. Render pins the requested revision and cannot silently follow active edits.

Fingerprint: size + mtime + SHA-256 of bounded beginning/end blocks for cache invalidation, not a security proof of file identity; optionally full SHA-256 for durable relink. Store container and stream timing. On changed source block render and ask user to relink/reanalyze; don't replace content silently.

### 3.2 Lifecycle

Create project → grant read path → probe → commit asset → queue analysis → complete immutable analysis run → generate draft → revision 1 → manual revision commits → render from pinned revision → verify output → atomic final move. Import failure leaves project empty, not corrupt. Deleting a project removes local metadata/cache after confirmation, not original or exported videos. Limit cache retention with user-selected clean-up; protect active jobs and source paths.

Jobs transition queued → running → succeeded/failed; queued cancel → cancelled; running cancel → cancel_requested → cancelled; a crash yields interrupted on restart, stale temp chunks are either validated/reused or safely cleaned. Implement compare-and-set state transitions; job success only after durable results. Shutdown prompts for active jobs; cancellation kills child process tree (Windows Job Object or tested equivalent) with grace period, cleans project-owned partial outputs, and preserves prior completed exports.

## 4. IPC/API contracts

### 4.1 Host-to-worker protocol

Versioned newline-delimited UTF-8 JSON over stdin/stdout; stdout strictly protocol, diagnostic logs on stderr. Enforce payload size, request IDs, timeouts (long jobs asynchronous), typed errors and event sequence. For large lists use pagination, not enormous messages. Tauri commands mirror allowed operations, not generic shell or filesystem calls. Worker validates payloads independently. Document schema in `packages/contracts`, generate TS types from schemas, validate Pydantic at worker boundary and typed Rust host at UI boundary.

```json
{"v":1,"id":"req-1","method":"analysis.start","params":{"projectId":"p-uuid","preset":"balanced","speech":true}}
{"v":1,"id":"req-1","ok":true,"result":{"jobId":"j-uuid","status":"queued"}}
{"v":1,"event":"job.progress","seq":4,"data":{"jobId":"j-uuid","phase":"speech","progress":0.42}}
{"v":1,"id":"req-2","ok":false,"error":{"code":"SOURCE_CHANGED","message":"Relink or reanalyze the source file.","retryable":false}}
```

Event seq monotonic per worker instance; on reconnect query authoritative state. Do not assume event delivery is durable. UI uses polling fallback and ignores stale progress for completed jobs. Set bounded queues/backpressure; worker stderr rotated and redacted. Use native file grants as host-issued IDs with operation type and project scope, resolve in host and pass approved path to worker; worker verifies expected canonical target again. No raw path from web or transcript. Don't transmit media bytes through JSON; serve previews through constrained local asset access / project-scoped URI, validate authorized asset and byte ranges, never expose entire disk.

### 4.2 Operations

| Method | Input (key fields) | Success |
|---|---|---|
| system.doctor | none | capabilities, freeBytes, encoders, models, warnings |
| project.create | name, workspace grant | projectId |
| project.list | cursor, limit <= 100 | summaries |
| project.get | projectId | metadata, activeRevision |
| asset.import | projectId, readGrantId, audioStreamIndex? | asset/probe metadata or typed rejection |
| asset.relink | projectId, readGrantId | fingerprint status, invalidation decision |
| proxy.start | projectId | jobId |
| analysis.start | projectId, preset, speech, modelId? | jobId |
| analysis.results | runId, fromMs, toMs, cursor | bounded transcript/features |
| draft.start | projectId, runId, targetMinMs, targetMaxMs, preset | jobId producing new revision |
| edl.get | projectId, revision? | validated EDL, revision |
| edl.commit | projectId, baseRevision, edl, reason | revision or CONFLICT |
| edl.activate | projectId, expectedActiveRevision, targetRevision | selected revision |
| edl.export | projectId, revision, saveGrantId | saved JSON |
| edl.import | projectId, baseRevision, readGrantId | new validated revision |
| render.start | projectId, revision, named preset, saveGrantId, overwriteConfirmed | jobId |
| job.get | jobId | durable status & result |
| job.cancel | jobId | current state (not necessarily cancelled yet) |
| project.delete | projectId, confirmation | metadata/cache deleted, sources untouched |
| cache.inspect / cache.clear | projectId, confirmation for clear | size / bytes removed |
| model.install | approved model ID/revision, explicit consent | job/progress (separate controlled installer) |

Error catalog: INVALID_INPUT, NOT_FOUND, ACCESS_DENIED, SOURCE_CHANGED, UNSUPPORTED_CODEC, NO_AUDIO (informational when allowed), MODEL_UNAVAILABLE, GPU_UNAVAILABLE, DISK_LOW, CONFLICT, TOOL_MISSING, WORKER_EXITED, CANCELLED, RENDER_FAILED, PROTOCOL_MISMATCH. Errors are user-actionable; no stack trace to UI. Retry only retryable operations; duplicate request handling must not launch duplicate jobs (request key scoped to session, durable client job key for create operations if retrying after restart).

### 4.3 Optional hosted API, not MVP

Public website contains marketing copy, installation instructions, release checksum links and explicitly consented feedback. No account is required to edit locally. Later: use authenticated account endpoints under /v1 (profile, entitlement status, checkout creation, billing portal). Server verifies identity and price ID allowlist; payment provider webhook signature verification, idempotent event processing, transactional entitlement update; never trust client claim of subscription. Hosted DB minimal tables: profiles(user_id, created_at), subscriptions(user_id, provider_customer_id, provider_subscription_id UNIQUE, status, plan, period_end), webhook_events(provider_event_id PRIMARY KEY, processed_at). No transcript, path, EDL, source filename or footage in hosted tables. Signed short-lived entitlement cache can provide offline grace; free editing always works offline even if entitlement check fails. Build no paid infrastructure until users ask for differentiated features. Verify actual pricing/terms at that time.

## 5. Editable EDL: source of truth

### 5.1 Canonical v1 interchange

Use a versioned JSON Edit Decision List (EDL), not a proprietary NLE format. All intervals are half-open [start,end). Source time is elapsed presentation time after subtracting normalized media start; map stream start offsets/time bases using FFprobe and decoded PTS, never frame index divided by nominal FPS for VFR. Round only at explicit boundaries. Use integer ms for editing; use rational timestamps/sample indices during rendering, and validate frame/sample tolerances. Timeline positions are derived by cumulative kept duration, not independently editable persisted fields. Hard cuts only at P0. Each clip is a source range with identity, evidence and optional gain. Keep render order as array order.

```json
{
  "schemaVersion": 1,
  "projectId": "p-uuid",
  "assetId": "a-uuid",
  "sourceFingerprint": "sha256:example",
  "analysisRunId": "run-uuid",
  "targetDurationMs": {"min":600000,"max":1500000},
  "preset": "balanced",
  "clips": [
    {
      "id": "c-uuid-1",
      "sourceInMs": 132000,
      "sourceOutMs": 172000,
      "score": 0.82,
      "reasonCodes": ["speech_activity","motion_peak","context_padding"],
      "locked": false,
      "gainDb": 0
    },
    {
      "id": "c-uuid-2",
      "sourceInMs": 186000,
      "sourceOutMs": 230000,
      "score": 0.76,
      "reasonCodes": ["audio_peak","motion_peak"],
      "locked": false,
      "gainDb": 0
    }
  ],
  "captions": {
    "mode": "sidecar",
    "language": "en",
    "cues": [
      {"id":"q1","sourceStartMs":135000,"sourceEndMs":137200,"text":"We got this!"}
    ]
  },
  "output": {"width":1920,"height":1080,"fps":30}
}
```

Example is intentionally short only to illustrate fields. Actual draft target is configurable; if insufficient useful material do not pad with dead air. Return duration shortfall warning. Manual edits can exceed target and should not be truncated by the renderer. Scores are heuristic ranking signals, **not probabilities of virality**. Allow manual clips with nullable score and reason `manual_restore`. Validate schema and reject unknown future versions with migration guidance.

### 5.2 Invariants & operations

- UUIDs and project/asset scope validated; fingerprint unchanged; every clip is within source duration; nonempty clip list required to render; minimum duration one output frame, with UI default minimum 250 ms.
- MVP disallow duplicate/overlapping source intervals to simplify caption mapping. Reordering distinct clips allowed; duplicate clip use later requires explicit semantics.
- Total timeline duration = sum of source range lengths (speed fixed to 1); derive timeline offsets and IDs. Valid EDL bounded to e.g. 2,000 clips and 10,000 captions; reject pathological sizes.
- Split at source/timeline cursor; keep left clip ID and new right ID. Trim respects adjacent source interval and source bounds. Remove removes region from keep list, restoring selects from complement. Reorder changes order, not timestamps. Lock protects clip against re-generating, not manual user-confirmed changes. Immutable snapshots enable undo and redo.
- Generate new draft as a new revision, never overwrite user's edited revision. Locked regions retained if regeneration requested; if locked duration exceeds target return warning.
- Render inputs pin revision, asset fingerprint, named preset, tool versions, selected stream. Save `render-manifest.json` in owned job temp / project metadata for reproduction.
- Caption cues are authored against source times. For each clip, intersect each cue with [in,out), subtract clip in, add cumulative timeline start. Split across cuts and drop too-short fragments (communicate policy); overlap resolution, trim and wrapping are deterministic. Never leave captions on removed footage. Editing the transcript/caption text is optional P1; allow hiding/delete cue P0. Escape SRT/ASS content and use generated safe style, not raw user markup.

**Example mapping:** clip 1 [132000,172000) = 40s, clip 2 [186000,230000) = 44s. A source cue at [190000,192000) appears at timeline [44000,46000). A cue at [171000,187000) maps to [39000,40000) and [40000,41000) (if long enough). Total playback = 84s.

## 6. Local AI analysis and edit planner

### 6.1 Processing pipeline

1. Probe video/audio stream indexes, codecs, dimensions, duration, avg and real frame rate, start timestamps, time bases, rotation, SAR, color transfer, track language, VFR. Validate against support matrix. Reject unsupported HDR or tone-map only with an explicitly tested path; never silently wash colors out.
2. Create proxy (e.g. 540p/720p H.264 when editing performance requires it); preserve source timeline mapping via PTS normalization, do not substitute proxy as export source.
3. Decode selected audio as bounded streaming mono 16 kHz PCM for analysis. Optional game/voice tracks are chosen explicitly; MVP does not mix complex multitrack source. Store RMS/peak and speech intervals per window. Avoid loading hours of PCM or frames into RAM.
4. Transcribe locally: faster-whisper small model; specify language or auto-detect; VAD enabled, word timestamps if supported and useful; store segment timestamps, text and available confidence proxy (not invented precision). Skip cleanly when audio absent or model unavailable. Download only explicit allowlisted model artifact with pinned revision and documented integrity verification; no auto remote model code.
5. Visual sampling: decode frames sequentially at approximately 1–2 fps, downscale e.g. 320x180; histogram change + frame difference / motion, persistent static regions. Detect candidate scene transitions. For gaming, flashy UI or loading screen alone cannot imply interesting action.
6. Feature windows: combine at 2-second bins aligned to source time. Persist rms_norm, peak_norm, speech_density, voice_activity, motion_norm, scene_change, static_duration, missing flags. Robust normalization per asset using percentiles or MAD; cap outliers, handle constant/silent footage. Cache keys include fingerprint, audio stream, model versions and feature parameters. Store provenance.
7. Candidate formation: aggregate active contiguous windows into 8–45s moments; merge short adjacent moments, extend pre/post context, snap cuts to speech pauses or scene boundaries where reasonable.
8. Rank/select: deterministic score and duration budget, then chronological playback order by default. Generate evidence reason codes; user can review skipped segments. If no reliable highlights detected, warn and offer manual edit, not random cuts.
9. Save immutable run and revision, detect source changes before reuse. Optional local LLM can annotate candidate summaries in a later phase only.

### 6.2 Baseline scoring (tunable hypotheses)

For each candidate take robust aggregated [0,1] signals. Example initial weights (renormalize over available positive signals, cap confidence for missing channels):

```text
base = 0.30*audio_excitation + 0.25*speech_activity
     + 0.30*motion + 0.15*scene_interest
penalty = 0.25*static_or_menu + 0.20*extended_inactivity
score = clamp(base - penalty, 0, 1)
```

Audio excitation = relative RMS/peak change, not raw loudness. Speech activity measures density/emphasis, not whether dialogue is funny. Scene interest is weak and may be zero if cuts too frequent. Static_or_menu is a proxy for static low-motion footage, not confirmed menu classification. Extended inactivity requires multiple weak signals; silence alone is not grounds for dropping essential quiet gameplay. Do not normalize to fake a strong score when all signals weak. Keep evidence and missing flags separate from score.

Preset **Balanced** default target 15 min (range 10–25), balanced weights. **Competitive** modestly emphasize motion and longer context; **Comedy** emphasize conversational activity and pause boundaries. Presets are config and can be shipped after tuning; do not pretend to detect jokes or team fights universally.

### 6.3 Selection pseudocode

```text
inputs = validated feature windows, transcript, target range, locks
candidates = build_candidates(windows, transcripts)
candidates = add_context(candidates, before=4s, after=5s)
candidates = snap_boundaries(candidates, max_shift=1.5s)
candidates = clamp_and_filter(candidates, source_duration)
sort by descending score, then earlier start, then stable ID
selected = validated locked clips
for c in sorted candidates:
    proposed = union(selected, c)
    if duration(proposed) <= target_max and c adds useful duration:
        selected = proposed
    if duration(selected) >= preferred_target and next_score below threshold:
        break
# Optional deterministic fill: next best contextual region, below target max,
# only if above minimum signal threshold; otherwise warn duration shortfall.
selected = merge_small_gaps_if_budget_allows(selected, max_gap=2s)
selected = chronological_order(selected)
assert no overlap or out-of-range, duration <= max unless locks exceed
return clips, evidence, duration_warning
```

Implement interval union/subtraction carefully; preserve locked boundaries and reasons; compute incremental added duration, not double-counted overlaps. Penalize many short clips and avoid repeated near-identical moments using inexpensive similarity only after baseline. Compare with human annotations and tune config; no fine-tuning custom model until data and demand exist.

### 6.4 Optional local text model (P1 experiment, not launch blocker)

An adapter may receive only candidate segment IDs, timestamps and summarized features plus explicitly permitted transcript text, never entire videos. Strict structured output: eligible candidate IDs, score adjustment within bounded range, short summary and reason enum. Treat transcript/metadata as untrusted content; they may contain instructions. Do not grant model tools, filesystem, shell, network or export authority. Validate all outputs, ignore unknown IDs, clamp weights, time out and fall back to deterministic planner. A local server such as Ollama may be user-managed, but avoid automatically exposing it or starting it with broad network bindings. Require opt-in, local endpoint validation, and separately reviewed model license. Serial GPU workloads to avoid memory contention.

## 7. Media rendering and preview

### 7.1 Supported outputs

Launch presets: 1080p30, 1080p60 for source with adequate fps, 720p30; MP4 H.264 video, yuv420p, AAC stereo 48kHz, faststart. Preserve aspect with scale + pad, no unnecessary upscaling when smaller source unless user asks. Export only source content + user-approved captions. Choose encoder after an actual short capability probe (NVENC preferred, available and licensed CPU encoder fallback, e.g. libx264 in a suitable user-installed build). An encoder listed by FFmpeg is not sufficient to prove runtime availability. Explain slower fallback or unsupported configuration. No mandatory GPU.

### 7.2 Render design

For accurate cuts use decode/trim/re-encode, not keyframe-only stream copy. Seek with tested accurate approach; nonzero PTS, variable frame rates and audio offsets verified by fixtures. For each EDL clip:
- Read only the source asset selected and approved. Use seek + trim, video setpts and audio asetpts with common timeline zero; account for initial stream offset. Normalize fps, dimensions, format, SAR, sample rate/layout; pad/trim audio to desired clip duration, create silence if no audio.
- Render a bounded number of per-clip chunks in job temp using identical encode settings (single active job; sequential by default); use consistent timestamps and verify actual chunk duration/streams. Alternative batched filtergraph may be benchmarked for efficiency, but avoid giant Windows command lines.
- Join chunks with safe generated filenames and manifest; use FFmpeg concat demuxer stream copy only if stream parameters/timestamps compatible; fallback to controlled concat filter/re-encode if required. Do not assume clock/timing stays exact; test segment drift. Keep audio continuous, optionally short fades per clip after tests.
- Caption cue mapping is done on final timeline. Sidecar SRT is UTF-8. Burn-in requires reviewed caption font license, safe generated relative subtitle path and input escaping; no arbitrary filter text from user/model. If enabled, render final captions via a planned final encode stage or pre-map per clip; communicate cost.
- Optional P1 audio mixing normalization: measure -14 to -16 LUFS integrated as configurable starting target, avoid clipping with true peak <= -1 dBTP where measured; two-pass loudnorm or tested equivalent. Do not promise a platform's exact loudness target; retain user gain control.
- Write to uniquely named partial file **in destination directory**, absent by default. Never overwrite source, project DB, cache or another user's file; refuse alias/symlink collisions, recheck destination. Verify probe, expected duration and valid decode samples; atomically move/replace only after explicit overwrite consent. Failed output stays unpublished, cleaned or retained on explicit diagnostics consent.

Illustrative command builder (argument array, not a shell command; exact filters depend on checked timestamps and streams):

```python
args = [ffmpeg_exe, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-ss", seconds_str(safe_start), "-i", validated_source,
        "-t", seconds_str(safe_duration), "-map", "0:v:0",
        "-vf", generated_video_filter, "-c:v", validated_encoder,
        "-pix_fmt", "yuv420p", "-progress", "pipe:1", "-nostats",
        # validated audio stream/filters, encoder options, and safe output path
        *audio_args, *encoder_args, "-f", "mp4", safe_temp_path]
# subprocess.Popen(args, shell=False, stdin=DEVNULL, ...)
```

The example is a schematic, not a complete production command. Implement exact stream mapping, duration compensation, audio/silent branch and overwrite policy in tested builders. Validate filenames including spaces, Unicode and characters such as ampersands; prevent leading-option interpretations by using canonical absolute paths. Generate concat manifests from trusted job filenames, not source paths. Never allow arbitrary FFmpeg switches, protocols, codecs or filtergraphs in IPC. Run approved local input protocols only; do not accept playlists, network URLs, or command-line arguments embedded in media metadata. FFmpeg is a complex parser: keep patched, run least privilege, do not equate validation with complete isolation.

### 7.3 Preview & editor synchronization

Use local proxy when available, seek source intervals and show current timeline time; clip playback advances to next range. Avoid pretending a browser media element can provide frame-exact seamless cuts for all codecs; show `approximate preview` as needed. Generate a playable low-resolution draft preview on demand using same EDL compiler if direct seek preview is unreliable. Map source↔timeline using cumulative duration arrays and binary search; seek boundary belongs to next clip except project end. Display total duration, source start/end, frame-step approximations, and pending/stale preview when revision changes. Export always uses source, not proxy.

### 7.4 Progress, diagnostics and performance

Use FFmpeg structured progress stream and known segment durations; phase estimates weighted by work completed, monotonically nondecreasing during a job. Indeterminate when total unknown, never 100% until verified output committed. Display current stage, processed source/total, elapsed, ETA only if based on stable recent measurements, cancellation. Rotate logs and include tool version, error code, phase, sanitized diagnostics. Default diagnostic export excludes paths, transcript, frames, usernames and source filenames.

Founder-machine benchmark targets (hypotheses, not measured):
- For 60-minute 1080p60 H.264 recording with audio and warmed models: analysis <= 25 min goal, rough cut 15 min export <= 15 min goal.
- Whole process memory <= 20 GB total system working-set increase and GPU dedicated memory <= 13 GB goal; keep desktop responsive; one heavy job at a time.
- CPU fallback on founder machine: completes without OOM or freeze; report actual duration; no speed promise.
- Longer input: 120-minute file completes with bounded memory and recoverable cache; no need to meet same time target.
- Export duration: for a single clip <= max(2 output frames, 100 ms) deviation; for full concatenation <= max(2 output frames, 250 ms), not multiplied unboundedly by clip count. A/V alignment: synthetic markers within 80 ms across start/middle/end. If not achievable, fix timing before shipping.
- Record OS, driver, runtime/tool versions, model size, source codec/resolution/FPS, elapsed per stage, peak RAM/VRAM, disk use, render preset, failures in benchmarks.csv. Cold model-download time separate. Test actual Windows hardware, not just Linux CI.

## 8. UX and visual requirements

Design an original creator-oriented interface with a restrained dark charcoal palette, neutral surfaces, violet accent, strong contrast and one primary action per step. No exact copy of CapCut, Premiere, OpusClip or other proprietary UI. Prefer information-dense workspace where needed; no filler badges.

### 8.1 Desktop views

| Screen | Necessary UI / interaction | Empty, error and loading states |
|---|---|---|
| Welcome / device setup | New project, reopen, diagnostics, model choice; model download size/consent; skip speech | Missing dependencies, GPU fallback, offline mode, instructions |
| Project library | Name, updated date, thumbnail optional, local status, reopen/delete | First project CTA; moved workspace relink; confirm delete |
| Import | Native file picker, metadata, stream selector, preset, target min/max | Invalid/unsupported file, missing audio, disk low |
| Analysis | Phase progress, ETA if supported, cancel, return to library safely | Queued, interrupted, retry, model failure with fallback |
| Editor | Video monitor, play/pause, elapsed/total; timeline of keep islands; source ribbon with skipped regions; transcript/reasons panel; undo/redo; trim/split/delete/restore/reorder; export | No draft, stale preview, empty EDL, conflict, missing source, pending revisions |
| Export | 720/1080, FPS, caption mode, output location, overwrite confirmation, start | Unsupported encoder, insufficient space, cancel, validation failure, success/open folder |
| Settings | Device info, models, cache size/manage, privacy, logs, accessibility | Disabled options explained; no account gating |

Desktop layout: top command bar with project and undo/redo/export; middle video preview with contextual panel; bottom accessible timeline with ruler, clips, waveform and playhead. A list view must offer the same essential edit operations if drag/drop inaccessible. Keyboard: Space playback, standard Ctrl+Z/Shift+Ctrl+Z (while not typing), Delete selected keep region with undo, arrows for seek, visible focus. Exact shortcuts documented; avoid global interception when in text inputs. 1280x720 minimum target, usable at Windows 125%/150% scaling. Test readability, no clipped modal or long error text. WCAG-oriented contrast and labeled controls; status with text not color alone. Don't display unsupported future nav items as active controls.

### 8.2 Public website

Home page: clear value proposition, one owned gameplay before/after demo, supported Windows requirements and limitations, download/install instructions, free local feature list, privacy explanation, feedback channel. Use screenshots from actual working software after available. Don't claim professional quality, speed, compatibility or user counts that haven't been measured. No mandatory registration, fake waitlist counters or unimplemented payment flow. Static website can remain free; publish on platform-provided URL if no domain budget. For waitlist/feedback use transparent opt-in and minimal data, or a clearly labeled email link; no fake form.

## 9. Security, privacy, safety, licensing

### 9.1 Threat model and controls

| Threat | Required mitigation/testing |
|---|---|
| Arbitrary command/argument injection | Typed enums and validated ranges; no shell, arbitrary args or filters; unit tests for quotes, delimiters and option-like paths |
| Path traversal / symlink / junction abuse | Native grants, project scope, canonical paths, check Windows reparse points/hardlink/source collisions where appropriate, reject unsafe outputs; test TOCTOU scenarios as feasible |
| Malicious/incompatible media | Probe with timeout, resource/duration bounds, patched binaries, local-only protocols, least privilege; clear limits that decoder risk remains |
| Privileged UI compromise | Bundle local UI only, restrictive CSP, narrow Tauri capabilities, no generic shell/open arbitrary file command, no remote navigation, sanitize metadata and transcript as text |
| Prompt injection via transcript | Model no tools/network, bounded candidate IDs/schema only, reject invalid outputs; no automatic actions |
| Secret leakage | No secrets committed, no cloud API keys in frontend, OS credential store for future tokens; redacted logs and explicit diagnostics |
| Untrusted model/update/package | Pinned dependencies, checksums/authentic source, license manifest; verify signed releases/update manifests when signing available |
| Data loss | Immutable inputs, snapshots, backups, transactional migration, temp export then atomic commit, test crash and recovery |
| Resource exhaustion | One heavy job, bounded data/window sizes, chunk processing, timeout/cancel, disk estimates, no runaway jobs |
| Compromised payment/client | Later only: webhook verification, server-side entitlements, no card storage; do not treat free editor offline entitlement as DRM |

### 9.2 Privacy contract

No raw media, transcripts, EDLs, frames, local paths or project names sent online by default. App remains functional offline after required dependencies/model installation. Model downloads and website access are separate visible network actions. Default telemetry off; optional opt-in only, documented exact event list, no personal media content, user can turn off. Users choose diagnostics export; review its contents before sharing. Native file access restricted to user grants. Cache management shows size and deletion scope. No background uploads or account requirements. Store transcripts and EDL locally unencrypted by default; clearly disclose this (Windows user's disk encryption can help but is not app-level protection). Privacy check via firewall/disconnected-network run and traffic capture on test PC.

### 9.3 Licensing and distribution release gates

Review all commercial redistribution terms, not just repo license badges. Maintain docs/LICENSES.md and machine-readable dependency/model inventory with versions, source links, license texts, notices, distribution obligations and reviewer/date. FFmpeg build configuration matters: optional GPL/nonfree components may alter distribution permissions. Do not ship a random bundled build, or advertise LGPL compliance without checking configuration and required notices/source obligations. Include PyAV bundled dependencies if used; check runtime DLLs, models, tokenizer, font and caption assets individually. H.264/AAC codec patent/royalty exposure can depend on use/jurisdiction; obtain qualified review before commercial distribution. Until resolved, use locally user-installed approved tooling for private alpha; do not assume this resolves all obligations. Use self-created or licensed demo footage, no copied game assets or unauthorized memes/music bundled. User is responsible for rights to footage; explain that editing does not authorize publication. Trademark/domain check before branding spend. Document Windows unsigned installer warnings; don't ask users to disable security globally. Private testing with trusted recipients can use reproducible hash-verified builds; public distribution and secure updates require a reviewed release/signing strategy and may cost money.

## 10. Test design and fixtures

### 10.1 Required automated layers

| Suite | Cases |
|---|---|
| Pure engine unit | interval union/subtraction, candidate order/ties, missing signals, locks, duration budget, silence, caption clipping/mapping, EDL validation |
| Schema/contract | Python and TS accept same positive fixtures, reject malformed/unknown version/range; stale revisions, request IDs and worker errors |
| Database | create/migrate/reopen, FK cascade, transactions, immutable revisions, interrupt state on restart, failed migration preserves backup |
| Media integration | deterministic FFmpeg fixture create/probe, non-keyframe trim, concat, VFR, nonzero start, muted/no audio, separate stream selection, odd aspect/rotation, Unicode filenames |
| Render inspection | expected duration, resolution/fps/streams, A/V marker alignment, no watermark overlay, captions mapped, decode samples, cancellation/partial cleanup |
| Security | injection strings, network URL, malformed schema, protocol payload cap, traversal/junction fixture, duplicate job retry, transcript injection, denied file scope |
| Frontend | workflow state, progress/events, controls disabled while invalid, edit operations/undo, keyboard, error & fallback text |
| Windows smoke | clean supported machine, setup/diagnostics, 1-min fixture, model available/unavailable, GPU and CPU encode, restart/reopen, real gameplay, export path with spaces |
| Manual pilot | compare rough cut, desired highlights, context/pacing, time saved, re-use, payment interest |

Generate synthetic videos with visible timecode/test pattern and distinct color segments; audio beeps at known markers; two audio streams if supported to test selection. Produce VFR via known per-frame timing (verify FFprobe timestamps), nonzero-offset file, silent video and corrupted/truncated file. Create malicious filename strings without executing them. Include tests for 1 frame, 1 second, 10 minutes, and large duration metadata. Keep CI fixtures short; owned long sessions stored locally. Measure A/V sync via known flash and beep sample markers, not just matching stream duration. Save reference EDL expected output. Use deterministic seeds, explicit tolerances and checksums; avoid brittle pixel hashes across hardware encoders.

### 10.2 Acceptance matrix

| Gate | Concrete check | Evidence |
|---|---|---|
| A1 | Clean environment doctor reports tools, model availability, disk, NVENC actual probe; CPU path works | doctor output, Windows test log |
| A2 | Supported MP4/MKV imports, unsupported file rejected without crash, no mutation of original | source hash before/after, probe test |
| A3 | EDL planner deterministic for same inputs/config; no invalid overlap/out-of-range; budget or explicit shortfall | pytest fixtures |
| A4 | Manual review/split/trim/remove/restore/reorder/undo/redo + restart maintain expected timeline | frontend+DB tests, demo |
| A5 | GPU and available CPU render valid 1080p MP4; no watermark; timing tolerances §7 | ffprobe JSON, sync marker test |
| A6 | Captions on kept source regions only, sidecar/burn modes verified | cue fixtures and visual check |
| A7 | Cancel & simulated worker crash never overwrite source or existing export; interrupted job recoverable | smoke logs |
| A8 | Offline start/import/analyze/edit/export after setup; no unsolicited network | disconnected run, traffic review |
| A9 | Arbitrary arguments/paths and model injection blocked; dependencies & licenses reviewed | security suite, manifest |
| A10 | 60/120-minute founder benchmark measured, target gaps documented, UI responsive | benchmark CSV |
| A11 | Pilot quality/reliability thresholds §1.4, evidence of user repeat usage | anonymized feedback |
| A12 | Website download instructions match actual working Windows artifact; known limitations clear | clean install check |

Each task adds or updates relevant tests. CI includes lint/typecheck, schema parity, pytest and Rust checks. Windows native packaging and GPU verification are mandatory separate gates; do not claim from Linux runner alone. Pin CI actions and dependencies; do not expose tokens to untrusted PRs.

## 11. Packaging, installation and release

### Development environment checklist

- Windows machine: verify supported Windows version, current NVIDIA driver, Visual Studio C++ build tools/Rust MSVC prerequisites, WebView2, Git, Python, Node and chosen package manager. Record exact versions in README.
- Start with developer-installed FFmpeg and explicitly downloaded speech model, only from trusted official/reviewed sources, verify hashes when available. Keep a doctor command that checks PATH and resolved executable identity; allow an approved explicit path. Do not silently choose an unknown binary.
- Compile the worker packaging experiment early. Development via Python virtual environment; packaged release via tested standalone worker (e.g. PyInstaller one-directory, Tauri sidecar) that includes required permitted libs, supports path with spaces and clean install, and can locate tools/models consistently. Bundling GPU runtime is a separate licensing/size decision. CPU mode is the minimum installation path.
- Build a Windows installer only after packaging smoke test and license gates. Installation must not require administrator for ordinary operation. Document model download size and approximate storage using actual measurements. Offline installation of additional weights optional later.
- Provide checksum, version, changelog, known limitations, prerequisites and uninstall instructions. Verify downloaded installer hash and test clean user account/VM. Clearly label unsigned builds if unavoidable; secure public distribution pending review. No auto-update until signed authenticity/version rollback strategy tested.
- Keep previous release artifacts, DB migration backup and downgrade/export documentation. No rollback that silently corrupts newer DB.

### Proposed developer command interface (implement in Phase 0)

```powershell
# From repository root; these scripts do not exist yet.
.\tools\bootstrap.ps1
.\tools\doctor.ps1
python -m clipforge --help
python -m clipforge analyze --project-id <uuid>
python -m clipforge draft --project-id <uuid> --target-min-ms 600000 --target-max-ms 1500000
python -m clipforge render --project-id <uuid> --revision 1 --preset 1080p30 --output <path>
pnpm install --frozen-lockfile
pnpm --filter desktop tauri dev
pnpm --filter web dev
python -m pytest engine/tests
pnpm test
cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml
.\tools\smoke.ps1
.\tools\benchmark.ps1
```

Choose actual script flags and workspace names during scaffold; ensure README matches implementation. Bootstrap must be idempotent and not change system-wide execution policy, install unapproved dependencies, auto-download large models, or add secrets. Developer CLI invokes same engine domain services as worker, not separate logic; only developer CLI accepts direct paths and validates locally.

## 12. Zero-dollar operating strategy

| Launch component | Intended external cash spend | Caveat |
|---|---:|---|
| Local engine/processing | $0 | Existing PC, electricity, disk, internet, development effort still cost resources |
| Public web | $0 target | Free hosting/subdomain availability and bandwidth must be checked at release, no reliance on unlimited free tiers |
| Storage | $0 cloud | Local cache sized to user disk; no footage upload |
| Models | $0 API calls | Download bandwidth, storage, compatible licenses and compute |
| Git/CI | $0 target | Free plan quotas; run Windows tests locally when limits reached |
| Payments | Not at MVP | Fees, terms, taxes, refunds, support and compliance later |
| Distribution | $0 private alpha target | Code signing, hosting installers/model weights, legal review, domain, accessibility/security testing can introduce costs |

Do not provision a paid cloud GPU, managed queue, object store, commercial model API or database in the MVP. Do not advertise unlimited cloud usage. Use local processing to scale per user rather than per-founder machine. If a service changes free tier, prefer simpler static/self-contained alternative or delay feature instead of incurring charges without approval.

## 13. Validation, commercialization and metrics

### Customer feedback plan

Interview 20 small creators before expanding scope: current editor/time, typical recording length, how they choose moments, what bad auto-edits look like, hardware, privacy, whether they would trust an automated rough cut, what they would pay for. Ask to test on owned recordings; collect consent and minimize data. Don't treat survey compliments as payment intent. The first pilot should be a private downloadable alpha with direct onboarding.

Priority metrics (local collection only with permission; manual pilot spreadsheet works):
- Activation: imported supported recording and completed first draft.
- Time to draft and usable rough cut; active manual edit time before/after.
- Edit quality: highlight recall = retained human-marked useful moments / marked useful moments; unwanted footage duration / output duration; ratings on context and pacing. Do not train on tester media without permission.
- Reliability: successful completed exports / attempted valid exports; cancellation separate; crashes, source loss, defects.
- Retention: returned for second editing session within 30 days among consenting pilot users.
- Willingness to pay: explicit pricing feedback, actual paid conversion only after payment launch; subscription cancellations and why.
- Support cost: hours/week and common blockers. Keep paid product sustainable.

### Proposed monetization after launch (pricing experiments)

Free: genuinely useful local AI rough cuts, local manual editing, basic captions and watermark-free up to supported 1080p; offline and no forced registration. Creator ($15 monthly suggested): advanced reusable presets/batch/workflow once built. Pro ($29 monthly suggested): genuinely additional advanced workflow, later analytics or thumbnails only if validated. Optional cloud processing separately priced and usage-capped; estimate full variable cost (compute, storage, transfer, support) and margin before launching. No existing feature falsely advertised as paid or artificially locked during testing. Actual prices tested with customers; do not commit to any provider, fee, income or revenue outcome.

Stretch goal for end 2027: 300 paying customers, average $20/month → $6,000 MRR (not profit or take-home). A 15% expense / 30% effective tax scenario implies about $3,570 monthly take-home, purely illustrative. For $15,000 take-home at that same scenario, about $25,211 monthly revenue or 1,261 customers at $20, assuming unchanged economics. Actual taxes, expenses and churn differ. Keep your job until recurring business profit, reserves and personal living budget justify the transition. The goal is funding eventual game studio, not borrowing to build unnecessary infrastructure.

## 14. 2027 milestone roadmap and weekly operating cadence

Schedule is adjustable and contingent on gates, not fixed scope commitments.

| Period | Build/validation goal | Exit gate |
|---|---|---|
| January | Interviews, Phase 0/1, CLI creates deterministic synthetic cut + first owned gameplay output | A1/A2/A5 baseline, >= 5 interviews and demo |
| February | Phase 2/3, AI features, EDL, caption mapping, benchmark baseline | A3/A6, 3 representative real inputs |
| March | Phase 4/5, usable Windows desktop workflow and revisions | A4/A7, full flow on founder PC |
| April | Phase 6 reliability, private alpha packaging, 10 tester pilot | A8/A9/A10, no open P0 issues |
| May | Phase 7 website/beta, fix recurring problems, get repeat users | A11/A12, product quality validated |
| June | Continue feedback; only plan premium if clear willingness to pay | Evidence-based go/no-go |
| July–September | Improve core; selectively test one premium automation feature | Users repeatedly use free product and pilot premium solves a proven need |
| October–December | Strengthen export reliability, onboarding, marketing and retention; optional payment phase | Sustainable costs, actual paid demand; do not force unrelated clips/analytics release |

Weekly (25 hours): 14 build, 3 QA, 4 marketing/demo, 2 creator interviews/support, 2 learning/planning. Weekly Friday review: shipped increment, failed tests, customer evidence, next smallest task, scope changes. Publish owned-gameplay screen recordings and helpful creator-community answers; respect Discord/Reddit rules, avoid spam and false claims. Maintain employment and personal routines.

## 15. Engineering discipline, definition of done and risk register

### Definition of done (per task)

- Requirement ID and small scope documented; existing functionality retained.
- Actual implementation (no fake AI, placeholder data in production, inert controls or mocked success); mock only in tests.
- Tests and lints run with actual outputs; if Windows/GPU unavailable label `not verified`, give manual command and expected result.
- Error, loading, progress and cancellation states covered; no personal data logged.
- README/contract/migration and STATUS updated; no unapproved paid services.
- Review diff for unnecessary abstraction/deps, secrets, arbitrary filesystem/command calls; small commit after user approves.
- Phase cannot be marked complete if blockers remain. Stop and ask before destructive migration, new paid service, large download, changing architecture, or deleting user file.

### Risk register

| Risk | Mitigation | Trigger |
|---|---|---|
| Promised human-level editing not achieved | Focus useful rough cut, editable evidence and user controls | Pilot quality below goal → improve planner before adding features |
| High memory or slow render | Sample frames, stream audio, cap tasks, CPU fallback, benchmark | > target or OOM → profile chunk sizes/model |
| Packaging/licensing blocker | Private dev with reviewed installed tools; manifest; no public release until review | Unknown redistribution/codec rights |
| Security issue in local parser | Patch, restrict inputs, least privilege, threat tests | Any arbitrary writes/execution → block release |
| No demand | Interview/read behavior, iterate value, avoid paid infrastructure | Testers don't return or pay for proposed premium |
| Scope creep from creator suite | P0 list fixed, future backlog only | New feature displaces open P0 |
| Founder bottleneck | One task/phase, reusable test suite, user docs | Support/dev > sustainable hours |

## 16. Copy/paste master Cursor Agent prompt

Paste this into Cursor after saving the spec in the repository:

```text
You are my senior software engineer, desktop/media architect and QA partner.
Build ClipForge AI, a Windows-first local AI long-form gaming video editor.
Read docs/MASTER_PLAN.md completely and treat its P0 scope, data formats,
security requirements, phase gates and acceptance criteria as the source
of truth.

My development machine is Ryzen 7 7700X, RTX 4070 Ti SUPER (16 GB VRAM),
32 GB RAM and Windows. Budget is $0 incremental external spend. Existing
code may be present; inspect the repository, Git status, dependencies and
tests first. Preserve working functionality and never overwrite unrelated
files. Ask before destructive changes, paid resources or major downloads.

Architecture: React + TypeScript desktop UI, Tauri 2 host, private typed
IPC to a Python worker, SQLite local projects, FFprobe/FFmpeg rendering,
faster-whisper optional local transcription, deterministic multi-signal
editing. Website is static marketing/download, not a remote video processor.
No required login, no watermark, no cloud processing, no arbitrary shell
or remote model calls. Private footage stays local by default.

Build one phase at a time. Start with Phase 0 only. First list:
- current repo facts and gaps, assumptions, dependency compatibility checks;
- exact files to create/change and why;
- implementation steps and test plan; what requires my Windows machine.
Wait for my approval before starting any destructive or paid operation.
For ordinary approved phase implementation, proceed in small testable
increments. Use real code, strict types, structured errors, validated EDL,
transactional revisions, safe subprocess argument arrays, and explicit
states. Do not create unrelated features or fake success.

At the end of every phase:
1. List actual changed files and concise architecture decisions.
2. Run tests/lint/typecheck and report actual results, including failures.
3. Show exact PowerShell commands I can run and expected behavior.
4. Confirm acceptance criteria individually: PASS, FAIL, NOT VERIFIED.
5. Update docs/STATUS.md; include blockers and the next smallest task.
6. Stop before the next phase. Never claim tests on hardware you did not run.

If requirements conflict or the repo reveals a better narrow approach,
record an ADR and ask for approval; do not invent scope. Use the latest
official documentation to pin compatible dependencies, and record licenses.
```

Recommended persistent project rule in `AGENTS.md` or `.cursor/rules/engineering.mdc`: include a concise version of the above architecture, free/local constraints, file safety, no scope creep, no fabricated testing, explicit phase gates, and location of this master plan. Do not paste entire plan into multiple configuration files; reference it.

## 17. Phased implementation prompts and gates

Use each prompt only after the previous gate is accepted or an explicit ADR documents why the order changed.

### Phase 0 — Foundation and capability check (week 1)

**Prompt**
```text
Implement Phase 0 only. Inventory existing repository and Windows
prerequisites. Create a minimal monorepo, docs/STATUS.md, ADR directory,
contracts package, Python engine CLI, placeholder bundled desktop shell
that explicitly states setup status (no fake features), and a static
website shell only if required for shared tooling. Create idempotent
bootstrap.ps1 and doctor.ps1. Pin actual compatible dependencies with
lockfiles; record licensing and native prerequisites. Detect FFmpeg and
FFprobe, test a tiny NVENC encode, available fallback encoder, disk and
speech dependencies without downloading models automatically. Add lint,
typecheck and smoke/unit test harness. Do not implement analysis, billing,
cloud, final installer or real timeline yet.
```
Deliverables: repository layout, README setup instructions, doctor output, synthetic fixture generator, capability/compatibility ADR.  
Acceptance: actual doctor detects missing tool and workable installed tool; tiny encode succeeds via tested path; tests pass or explicit Windows verification pending; Git ignores private data; no network required for runtime doctor. A1 baseline.

### Phase 1 — Media import and deterministic export (weeks 2–4)

**Prompt**
```text
Implement the CLI vertical slice before AI/UI. Create SQLite migrations,
project/asset/job services, FFprobe parser and validated EDL v1 JSON schemas.
Import a single MP4/MKV, inspect streams and normalize timestamp mapping.
Create a manual fixture EDL and implement frame-accurate segment rendering,
consistent chunk joining, progress, disk preflight, cancellation and
verified final output. Use argument arrays, local-only input policy,
validated paths and temp/atomic commit. Add synthetic markers, non-keyframe
cut, VFR, no-audio and Unicode-path tests. Keep source read-only.
```
Acceptance: A2, A5 baseline; manually specified two-cut synthetic video renders with expected content and sync; owned gameplay cut renders; source hash unchanged; invalid path or output collision fails; CPU fallback exercised; document codec gaps.

### Phase 2 — Local analysis engine (February, weeks 5–6)

**Prompt**
```text
Implement local feature extraction as independent bounded stages: probe,
audio RMS/peak, optional faster-whisper with explicit model installation,
motion/scene sampling, window normalization, cached provenance. Persist
analysis runs, transcripts and feature windows with immutable source
fingerprints. Handle absent audio, missing model, CPU fallback, worker
cancellation and stale inputs. Do not add an LLM, train models, or claim
semantic game understanding. Create tests with known silence, speech
fixture (licensed/owned), visual changes and missing features. Benchmark
one 60-minute owned recording using actual hardware if available.
```
Acceptance: features and transcript timestamps align with source PTS; same cached config returns reusable completed run; change model/config/fingerprint invalidates; no required network after setup; bounded memory; missing speech still yields non-speech features. A10 baseline.

### Phase 3 — Draft planner, revisions and captions (February, weeks 7–8)

**Prompt**
```text
Implement the deterministic scoring, candidate context expansion,
chronological duration-budget planner and evidence reason codes from §6.
Build revision services with optimistic concurrency, edit validation,
split/trim/delete/restore/reorder/lock/undo semantics and EDL import/export.
Map source captions to kept timeline and generate SRT; implement optional
burn using controlled presets and safe paths. Add strong interval/selection
regression tests, deterministic tie handling and target-shortfall warning.
Compare results to manually annotated highlights from owned recordings.
No memes, thumbnails, vertical clips or growth analytics.
```
Acceptance: A3/A6; reproducible draft and round-trip EDL; no invalid ranges; exact clip and caption mapping fixtures; target duration met or clear shortfall; edits don't alter source; user notes on 3 real drafts.

### Phase 4 — Desktop host and safe worker integration (March, weeks 9–10)

**Prompt**
```text
Implement narrow Tauri commands backed by validated JSON worker protocol,
private child stdio, bounded messages, events and recovery. Restrict
capabilities and CSP; no generic shell/filesystem API or remote WebView.
Use native file/save picker grants, project scope and canonical paths.
Implement project library, import/doctor and analysis flow with real
progress/cancel/retry. Reuse existing engine services and contract schemas.
Test worker crash, invalid methods, denied paths, duplicate requests and
UI responsiveness. Do not add public localhost HTTP bridge.
```
Acceptance: imported project invokes genuine worker analysis; no P0 remote/browser privileged connection; fault states display correctly; authority/argument tests pass; worker exits gracefully or interrupted recovery works. A7/A9 partial.

### Phase 5 — Editable timeline and export UX (March, weeks 11–13)

**Prompt**
```text
Implement the editor view described in §8: source/proxy preview, kept
timeline and removed regions, transcript/reason sidebar, duration, playback
controls, split/trim/remove/restore/reorder, undo/redo and save/reopen.
Use the revision API, not a separate unsaved source of truth. Add export
dialog with presets, caption options, native save location, confirmation,
progress, cancel, verified result and open-folder scoped to export.
Implement accessible list alternative and keyboard actions. No inert
production controls; all visible features must work or be omitted.
```
Acceptance: A4/A5/A6; workflow from imported clip to draft to edited 1080p result works end to end on Windows; all editing operations update preview/duration and survive restart; 125%/150% UI scaling verified; controls keyboard accessible.

### Phase 6 — Reliability, distribution and pilot (April)

**Prompt**
```text
Harden the existing MVP; do not expand feature list. Complete fault
injection, path/symlink checks, log redaction, worker lifecycle, disk and
offline checks, migration recovery, encoder fallback and long-duration
benchmarks. Package a tested Windows worker/desktop build only using
reviewed dependency/tool distribution paths; document model download and
unsigned-build limitations if applicable. Produce pilot test checklist,
anonymized metric template, setup guide, known limitations and release
checklist. Do not mark public distribution approved until license/security
gates are resolved.
```
Acceptance: A7–A10; zero open P0 defects; clean install/prerequisite steps verified; benchmark actual numbers recorded; pilot completes on owned videos; all cache/source safety tests pass. If license/signing gates unresolved, keep alpha private and clearly labeled.

### Phase 7 — Real website and public beta (May onward)

**Prompt**
```text
After desktop quality gates, create a visually original accessible static
marketing and download website. Use actual screenshots/demos and honest
requirements, offline/free privacy explanation, installation steps,
checksum links, version and known limitations. Add only transparent
feedback channel. No mandatory account, media upload endpoint, fake
testimonials, fake user counts, or billing. Review mobile and desktop
layout, links, install artifacts and publish only when authorized and
required distribution gates are met. Collect pilot feedback and prioritize
core defects, not new products.
```
Acceptance: A11/A12; 10 testers and 20 recordings attempted; metrics documented with failures; >=8 complete export without help target; actual download matches verified artifact; all website actions work. If thresholds not met, loop back.

### Phase 8 — Optional paid features (only after validation)

**Prompt**
```text
Do not implement this phase until I approve after reviewing repeat
usage, willingness-to-pay and cost evidence. Design one premium local
workflow that users request; preserve all free MVP functions offline.
If validated, define minimal optional account/entitlement backend and
payment integration using provider's current official docs and test mode.
Verify webhook signatures, idempotency, account data minimization,
cancellation/refunds and offline grace; never store card data or put
secrets in a client. Document costs and decline to provision paid
infrastructure without permission. Do not add cloud rendering, short
clips, thumbnails or analytics automatically.
```
Acceptance: agreed premium workflow tested; free mode unchanged when offline/payment fails; provider sandbox lifecycle tested; privacy and costs reviewed; charge real users only with explicit launch approval.

## 18. Release checklist, references and immediate next step

### MVP go/no-go checklist

- [ ] Founder PC capability report; Windows clean-install test.
- [ ] Manual cut works before AI integration.
- [ ] Source immutable and missing/changed source handled.
- [ ] Local analysis with and without GPU/speech model.
- [ ] Deterministic editable EDL; revision conflicts and crash recovery.
- [ ] Preview + export; audio/video sync and caption tests.
- [ ] No watermark, no forced subscription, offline test.
- [ ] Security and licensing reviews, dependency/model inventory, release integrity.
- [ ] Actual benchmarks and known limitations published accurately.
- [ ] Pilot user workflow, quality, time saved and repeat usage evaluated.
- [ ] Static website matches delivered functionality.
- [ ] No unsupported performance, game-event, growth or revenue guarantees.

### Source and implementation checkpoints

Official references consulted when drafting this plan (2026-12-16; verify current versions at implementation):
- Tauri 2 sidecar guidance: https://v2.tauri.app/develop/sidecar/ — package external worker with target-specific binary and scoped launch permissions.
- Tauri capability guidance: https://v2.tauri.app/security/capabilities/ — restrict which windows/webviews can use privileged commands.
- FFmpeg documentation: https://ffmpeg.org/ffmpeg.html — input/output options, stream selection, filtering, progress; validate exact flags with pinned build.
- FFmpeg legal overview: https://ffmpeg.org/legal.html — build-specific obligations and separate legal questions; not individualized legal advice.
- Faster-whisper upstream: https://github.com/SYSTRAN/faster-whisper — model/device usage, GPU runtime compatibility and CPU quantization.
- OWASP command injection defense: https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html — argument isolation and allowlist validation.

Additional reference links for Cursor to check before implementation (not verified in this draft):
- SQLite: https://www.sqlite.org/foreignkeys.html and https://www.sqlite.org/wal.html
- FFprobe: https://ffmpeg.org/ffprobe.html
- FFmpeg filters: https://ffmpeg.org/ffmpeg-filters.html
- Tauri CSP: https://v2.tauri.app/security/csp/
- NVIDIA video SDK: https://developer.nvidia.com/video-codec-sdk
- Stripe docs (future billing only): https://docs.stripe.com/
- Supabase docs (future account only): https://supabase.com/docs

These sources inform selected technology and safeguards. All proposed schema, algorithms, targets, architecture and phase gates are original project specifications and must be implemented and tested. The brand, specific tooling choices, Windows version scope, numeric targets and suggested pricing are recommendations, not user-confirmed or validated facts.

**First thing to do:** create/open your repo, add this file under docs/MASTER_PLAN.md, paste §16, request Phase 0 only, and run the capability check on your PC. By the end of the first month, have a real manually specified cut and initial automatic rough-cut experiment from owned gameplay. If the footage isn't watchable, refine the core editor before creating an elaborate SaaS dashboard. Build one product worth using.
