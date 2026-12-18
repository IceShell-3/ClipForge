# Phase 1 — Media import and deterministic export

> **For agentic workers:** Implement task-by-task with TDD. Do not modify legacy `backend/`, `frontend/`, or `desktop/`. Stay on `feat/phase-0-foundation` (or rename to reflect Phase 1). Stop before Phase 2.

**Goal:** CLI vertical slice: create project → import one local MP4/MKV (read-only) → commit manual EDL v1 → render verified 1080p30 MP4 with cancel, disk preflight, and atomic output.

**Architecture:** All logic lives in `engine/`. SQLite is the source of truth under the workspace. FFprobe/FFmpeg use argument arrays only. Local file paths only (no network URLs). Source media is never copied or mutated.

**Tech Stack:** Python 3.12 stdlib + pytest; sqlite3; existing engine ffmpeg helpers; JSON Schema file in `packages/contracts`.

## Global Constraints

- One video asset per project at P0.
- Source files remain read-only; fingerprint before/after import and render must match.
- Intervals are half-open `[start,end)` in integer milliseconds.
- Subprocess: `shell=False`, local file inputs only, no arbitrary filter text from EDL.
- Presets for Phase 1: `1080p30` (and CPU encoder fallback). Prefer NVENC when usable.
- No analysis, captions burn-in UI, Tauri, FastAPI, or paid services.
- Windows PowerShell: do not join commands with `&&`.
- Owned gameplay render is NOT VERIFIED unless a user-provided path exists; synthetic fixtures cover automated gates.

## File structure

- `engine/src/clipforge/db.py` — connection, migrations, pragmas
- `engine/src/clipforge/migrations/001_phase1.sql`
- `engine/src/clipforge/projects.py` — project/asset/job/edl/export services
- `engine/src/clipforge/media/probe.py` — FFprobe parse + duration_ms
- `engine/src/clipforge/media/fingerprint.py` — size+mtime+bounded SHA-256
- `engine/src/clipforge/editing/edl.py` — validate/load/dump EDL v1
- `engine/src/clipforge/media/render.py` — chunks, concat, progress, cancel, atomic commit
- `engine/src/clipforge/__main__.py` — CLI commands
- `packages/contracts/schemas/edl.v1.json`
- Tests under `engine/tests/unit` and `engine/tests/integration`

---

### Task 1: SQLite workspace and project services

**Files:**
- Create: `engine/src/clipforge/db.py`
- Create: `engine/src/clipforge/migrations/001_phase1.sql`
- Create: `engine/src/clipforge/projects.py`
- Modify: `engine/src/clipforge/config.py` (workspace_dir, db_path)
- Test: `engine/tests/unit/test_db.py`

**Interfaces:**
- Produces: `connect(db_path) -> sqlite3.Connection`, `migrate(conn)`, `create_project(conn, name) -> str`, `get_project(conn, id)`, `create_job(...)`, `cas_job_status(...)`

Schema tables for Phase 1: `projects`, `assets`, `jobs`, `edl_revisions`, `exports`, plus `schema_migrations`. Skip analysis/transcript/feature tables until Phase 2.

- [ ] **Step 1–5:** TDD migrate on empty DB; FK ON; create project; cascade delete project removes jobs; commit.

---

### Task 2: Probe, fingerprint, import

**Files:**
- Create: `engine/src/clipforge/media/probe.py`
- Create: `engine/src/clipforge/media/fingerprint.py`
- Modify: `engine/src/clipforge/projects.py` (`import_asset`)
- Test: `engine/tests/unit/test_probe.py`, `engine/tests/integration/test_import.py`

**Interfaces:**
- Produces: `probe_media(ffprobe_path, source) -> ProbeResult`, `fingerprint_file(path) -> Fingerprint`, `import_asset(conn, settings, project_id, source_path, audio_stream_index=None) -> asset id`
- Rejects non-http(s) N/A — reject non-local paths, URLs (`http://`, `https://`, `ftp://`), missing files, unsupported containers (not mp4/mkv), zero duration.
- Does not copy or write the source file.

- [ ] **Step 1–5:** Synthetic fixture import; source hash unchanged; URL path rejected; commit.

---

### Task 3: EDL v1 validation and revision commit

**Files:**
- Create: `engine/src/clipforge/editing/edl.py`
- Create: `packages/contracts/schemas/edl.v1.json`
- Modify: `projects.py` (`commit_edl`, `get_edl`)
- Test: `engine/tests/unit/test_edl.py`

**Interfaces:**
- Produces: `validate_edl(data, *, project_id, asset_id, fingerprint, duration_ms) -> dict`, `commit_edl(conn, project_id, edl, reason, base_revision=None) -> revision`
- Rejects schemaVersion != 1, empty clips, overlaps, out-of-range, wrong project/asset ids.
- Manual clips may use `reasonCodes: ["manual_restore"]` and `score: null`.

- [ ] **Step 1–5:** TDD valid two-clip EDL; overlap rejected; commit.

---

### Task 4: Render pipeline

**Files:**
- Create: `engine/src/clipforge/media/render.py`
- Test: `engine/tests/integration/test_render.py`

**Interfaces:**
- Produces: `render_revision(conn, settings, project_id, revision, preset, output_path, *, should_cancel=None, on_progress=None) -> job_id`
- Disk preflight before writing; refuse existing output without overwrite flag; write `*.partial.mp4` then atomic replace; kill process tree on cancel; verify output with ffprobe; leave source untouched.
- Preset `1080p30`: scale+pad to 1920x1080, 30fps, yuv420p, AAC if audio present else silent track optional — for Phase 1 if source has audio map it; if no audio, video-only MP4 is acceptable and documented.

- [ ] **Step 1–5:** Two-cut synthetic render; duration within tolerance; source hash unchanged; cancel leaves no final file; collision fails; commit.

---

### Task 5: CLI + STATUS

**Files:**
- Modify: `engine/src/clipforge/__main__.py`
- Modify: `docs/STATUS.md`, `engine/README.md`
- Test: CLI smoke via subprocess in integration test or documented commands

Commands:
```text
clipforge workspace init
clipforge project create --name NAME
clipforge asset import --project-id ID --path PATH
clipforge edl commit --project-id ID --edl PATH
clipforge render --project-id ID --revision N --preset 1080p30 --output PATH
clipforge job get --job-id ID
```

- [ ] Update STATUS with A2/A5 PASS/FAIL/NOT VERIFIED; document codec gaps; stop before Phase 2.
