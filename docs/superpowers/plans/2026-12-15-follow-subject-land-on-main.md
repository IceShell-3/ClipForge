# Land Follow-Subject Reframe on Main Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the completed follow-subject reframe feature from `feat/follow-subject-reframe` onto current `main` (Next.js frontend + prompted-find), then merge locally.

**Architecture:** Fresh commits on `feat/follow-subject-reframe-main` (already branched from `main`). Copy backend reframe services/tests from the old branch; renumber Alembic to `0005_follow_subject` after `0004_prompt_match`. Port Studio UI and `lib/reframe` into the Next tree. Do not literal-rebase the Vite-era commits.

**Tech Stack:** FastAPI, SQLAlchemy/SQLite/Alembic, OpenCV headless, FFmpeg sendcmd crop, Next.js App Router client views, Vitest, pytest.

## Global Constraints

- Behavior/UX/JSON/failures match the original design on `feat/follow-subject-reframe` (do not redesign).
- Alembic: single head `0005_follow_subject` with `down_revision = "0004_prompt_match"`; no second `0004_*`.
- Frontend paths: `frontend/views/`, `frontend/lib/` — never restore `frontend/src/`.
- Product copy: “Follow subject”, `Tracking subject…`, `Subject track ready.`, `Subject track failed — using center crop.`
- Media never leaves the machine; no cloud models; CI must not download large face weights (Haar only).
- Finish: merge into local `main` after green verify; leave old `feat/follow-subject-reframe` until optional cleanup.
- Source branch for file bodies: `feat/follow-subject-reframe` (local).

## File map

| File | Responsibility |
| --- | --- |
| `backend/alembic/versions/0005_follow_subject.py` | New migration (renumbered) |
| `backend/app/db/models.py` | Clip track columns |
| `backend/app/db/base.py` | `ensure_runtime_schema` for new columns |
| `backend/app/core/config.py` | `reframe_dir` + mkdir |
| `backend/app/services/reframe/*` | detect/geometry/track/ffmpeg_crop/queue |
| `backend/app/services/edl.py` | `VALID_REFRAME_MODES` includes `follow_subject` |
| `backend/app/services/render.py` | Crop path when track ready |
| `backend/app/api/projects.py` | Serialize + enqueue/cancel on mode |
| `backend/app/main.py` | Start/shutdown `ReframeQueue` |
| `backend/requirements.txt` | `opencv-python-headless>=4.10,<5` |
| `backend/tests/test_reframe_*.py` | Ported suites |
| `frontend/lib/reframe.ts` (+ test) | Status line helper |
| `frontend/lib/types.ts` | Clip track fields |
| `frontend/views/StudioPage.tsx` | Follow subject UI + poll |
| Spec (done): `docs/superpowers/specs/2026-12-15-follow-subject-land-on-main-design.md` | |

**Extract helper (PowerShell, repo root):**

```powershell
function Get-FromFollowSubject([string]$path) {
  git show "feat/follow-subject-reframe:$path"
}
```

---

### Task 1: Alembic 0005 + Clip model + runtime schema

**Files:**
- Create: `backend/alembic/versions/0005_follow_subject.py`
- Modify: `backend/app/db/models.py` (Clip)
- Modify: `backend/app/db/base.py` (`ensure_runtime_schema` clips map)
- Test: `backend/tests/test_follow_subject_schema.py`

**Interfaces:**
- Consumes: `0004_prompt_match` as prior revision
- Produces: columns `clips.reframe_track_path` (nullable Text), `clips.reframe_track_status` (String(16), default/server_default `"none"`); model fields `Clip.reframe_track_path`, `Clip.reframe_track_status`

- [ ] **Step 1: Write the failing schema test**

Create `backend/tests/test_follow_subject_schema.py`:

```python
from app.db.models import Clip
from app.core.config import Settings
from alembic.config import Config
from alembic.script import ScriptDirectory
from pathlib import Path

def test_alembic_head_is_0005_follow_subject():
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["0005_follow_subject"]


def test_clip_model_exposes_reframe_track_fields():
    assert hasattr(Clip, "reframe_track_path")
    assert hasattr(Clip, "reframe_track_status")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_follow_subject_schema.py -v`  
Expected: FAIL (missing revision / attributes).

- [ ] **Step 3: Add migration, model columns, runtime schema**

Create `backend/alembic/versions/0005_follow_subject.py`:

```python
"""Clip subject-track columns for follow_subject reframe.

Revision ID: 0005_follow_subject
Revises: 0004_prompt_match
Create Date: 2026-12-15
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_follow_subject"
down_revision: Union[str, None] = "0004_prompt_match"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clips", sa.Column("reframe_track_path", sa.Text(), nullable=True))
    op.add_column(
        "clips",
        sa.Column("reframe_track_status", sa.String(16), nullable=False, server_default="none"),
    )


def downgrade() -> None:
    op.drop_column("clips", "reframe_track_status")
    op.drop_column("clips", "reframe_track_path")
```

On `Clip` in `backend/app/db/models.py`, after `reframe_mode`, add the same two columns as on `feat/follow-subject-reframe` (`reframe_track_path` Text nullable; `reframe_track_status` String(16) default `"none"`, indexed).

In `backend/app/db/base.py` clips column map, add:

```python
"reframe_track_path": "TEXT",
"reframe_track_status": "VARCHAR(16) NOT NULL DEFAULT 'none'",
```

Confirm no file named `0004_follow_subject.py` exists on this branch.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_follow_subject_schema.py -v`  
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/alembic/versions/0005_follow_subject.py backend/app/db/models.py backend/app/db/base.py backend/tests/test_follow_subject_schema.py
git commit -m "feat(db): add clip reframe track columns as Alembic 0005"
```

---

### Task 2: Port reframe package + unit tests

**Files:**
- Create: `backend/app/services/reframe/__init__.py`
- Create: `backend/app/services/reframe/geometry.py`
- Create: `backend/app/services/reframe/detect.py`
- Create: `backend/app/services/reframe/track.py`
- Create: `backend/app/services/reframe/ffmpeg_crop.py`
- Create: `backend/app/services/reframe/queue.py`
- Create: `backend/tests/test_reframe_geometry.py`
- Create: `backend/tests/test_reframe_detect.py`
- Create: `backend/tests/test_reframe_track.py`
- Create: `backend/tests/test_reframe_ffmpeg.py`
- Modify: `backend/requirements.txt` (add OpenCV if missing)
- Modify: `backend/app/core/config.py` (`reframe_dir` + ensure dirs)

**Interfaces:**
- Consumes: Settings `data_path` / `reframe_dir`; Clip model track fields
- Produces (must match old branch public surface):
  - `ReframeQueue(session_factory, settings)` with `start()`, `shutdown()`, `enqueue(db, clip_id)`, `cancel_for_clip(db, clip_id)`
  - geometry/detect/track/ffmpeg helpers as used by queue + render (copy verbatim from old branch)

- [ ] **Step 1: Add dependency and config**

If `opencv-python-headless` is not in `backend/requirements.txt`, append:

```text
opencv-python-headless>=4.10,<5
```

Run: `cd backend; .\.venv\Scripts\python.exe -m pip install "opencv-python-headless>=4.10,<5"`

Port `reframe_dir` property and include it in the data-dir mkdir loop from `feat/follow-subject-reframe`’s `backend/app/core/config.py` into current `config.py`.

- [ ] **Step 2: Extract package and unit tests from old branch**

From repo root:

```powershell
New-Item -ItemType Directory -Force -Path backend/app/services/reframe | Out-Null
foreach ($f in @("__init__.py","geometry.py","detect.py","track.py","ffmpeg_crop.py","queue.py")) {
  git show "feat/follow-subject-reframe:backend/app/services/reframe/$f" |
    Set-Content -Encoding utf8 "backend/app/services/reframe/$f"
}
foreach ($f in @("test_reframe_geometry.py","test_reframe_detect.py","test_reframe_track.py","test_reframe_ffmpeg.py")) {
  git show "feat/follow-subject-reframe:backend/tests/$f" |
    Set-Content -Encoding utf8 "backend/tests/$f"
}
```

Fix any accidental UTF-8 BOM if Python complains. Do **not** change algorithm constants (EMA alpha, 4 fps, 30% failure threshold, sendcmd format) unless tests force a path fix for Windows encoding.

- [ ] **Step 3: Run unit tests**

Run:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_reframe_geometry.py tests/test_reframe_detect.py tests/test_reframe_track.py tests/test_reframe_ffmpeg.py -v
```

Expected: PASS (install OpenCV if import errors).

- [ ] **Step 4: Commit**

```bash
git add backend/app/services/reframe backend/tests/test_reframe_geometry.py backend/tests/test_reframe_detect.py backend/tests/test_reframe_track.py backend/tests/test_reframe_ffmpeg.py backend/requirements.txt backend/app/core/config.py
git commit -m "feat(reframe): port local subject track pipeline from follow-subject branch"
```

---

### Task 3: Wire API, render, EDL, app lifespan

**Files:**
- Modify: `backend/app/services/edl.py`
- Modify: `backend/app/services/render.py`
- Modify: `backend/app/api/projects.py`
- Modify: `backend/app/main.py`
- Create/port: `backend/tests/test_reframe_api.py`
- Possibly: `backend/tests/test_analysis_api.py` hunks from old branch only if they assert `follow_subject`

**Interfaces:**
- Consumes: `ReframeQueue`, `VALID_REFRAME_MODES`
- Produces: create/update/delete clip enqueue/cancel; ClipResponse includes `reframe_track_status` / `reframe_track_path`; render uses track when ready else center_crop

- [ ] **Step 1: Port API test then make it fail**

```powershell
git show "feat/follow-subject-reframe:backend/tests/test_reframe_api.py" |
  Set-Content -Encoding utf8 backend/tests/test_reframe_api.py
```

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_reframe_api.py -v`  
Expected: FAIL (missing API fields / queue / modes).

- [ ] **Step 2: Apply wiring from old branch**

1. `edl.py`: set `VALID_REFRAME_MODES = {"center_crop", "blur_pad", "follow_subject"}`.
2. `main.py`: import `ReframeQueue`; construct/start on lifespan; store `app.state.reframe_queue`; `shutdown()` in `finally` before analysis/render shutdown.
3. `projects.py`: port from old branch the ClipResponse fields, `serialize_clip` track fields, create/update enqueue rules, delete cancel + track file cleanup. Prefer applying the old-branch diff onto current file:

```powershell
git diff main...feat/follow-subject-reframe -- backend/app/api/projects.py
```

Apply the same hunks manually if `git apply` fails due to prompted-find drift — keep prompted-find behavior intact.
4. `render.py`: port follow_subject crop filter / sendcmd behavior from old branch via the same diff approach.

- [ ] **Step 3: Run API + render-related tests**

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_reframe_api.py tests/test_reframe_ffmpeg.py tests/test_follow_subject_schema.py -v
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add backend/app/services/edl.py backend/app/services/render.py backend/app/api/projects.py backend/app/main.py backend/tests/test_reframe_api.py
git commit -m "feat(api): enqueue follow-subject tracks and honor them on export"
```

---

### Task 4: Frontend reframe helper, types, Studio UI

**Files:**
- Create: `frontend/lib/reframe.ts`
- Create: `frontend/lib/reframe.test.ts`
- Modify: `frontend/lib/types.ts` (`Clip.reframe_track_status?`, `reframe_track_path?`)
- Modify: `frontend/views/StudioPage.tsx`

**Interfaces:**
- Consumes: `api.updateClip`, `api.listProjectClips`, Clip type
- Produces: `subjectTrackStatusLine(reframeMode: string, reframeTrackStatus: string | undefined): string | null`

- [ ] **Step 1: Write failing Vitest for status lines**

Create `frontend/lib/reframe.test.ts` with the exact cases from the old branch:

```ts
import { describe, expect, it } from "vitest";
import { subjectTrackStatusLine } from "@/lib/reframe";

describe("subjectTrackStatusLine", () => {
  it("returns null when mode is not follow_subject", () => {
    expect(subjectTrackStatusLine("center_crop", "running")).toBeNull();
  });

  it("shows tracking copy for queued and running", () => {
    expect(subjectTrackStatusLine("follow_subject", "queued")).toBe("Tracking subject…");
    expect(subjectTrackStatusLine("follow_subject", "running")).toBe("Tracking subject…");
  });

  it("shows ready and failed copy", () => {
    expect(subjectTrackStatusLine("follow_subject", "ready")).toBe("Subject track ready.");
    expect(subjectTrackStatusLine("follow_subject", "failed")).toBe(
      "Subject track failed — using center crop."
    );
  });
});
```

Run: `cd frontend; npx vitest run lib/reframe.test.ts`  
Expected: FAIL (module missing).

- [ ] **Step 2: Implement helper + Clip types**

`frontend/lib/reframe.ts`:

```ts
export function subjectTrackStatusLine(
  reframeMode: string,
  reframeTrackStatus: string | undefined
): string | null {
  if (reframeMode !== "follow_subject") return null;
  switch (reframeTrackStatus) {
    case "queued":
    case "running":
      return "Tracking subject…";
    case "ready":
      return "Subject track ready.";
    case "failed":
      return "Subject track failed — using center crop.";
    default:
      return null;
  }
}
```

On `Clip` in `frontend/lib/types.ts` add:

```ts
reframe_track_status?: string;
reframe_track_path?: string | null;
```

- [ ] **Step 3: Port Studio UI from old branch into `views/StudioPage.tsx`**

Apply the Studio changes from `git diff main...feat/follow-subject-reframe -- frontend/src/pages/StudioPage.tsx` onto `frontend/views/StudioPage.tsx`:

- Import `subjectTrackStatusLine` from `@/lib/reframe`.
- Add `selectedClipId` state + sync effect.
- Poll `listProjectClips` every 1s while any clip is `queued`/`running`.
- New-clip form `<option value="follow_subject">Follow subject</option>`.
- Per selected clip: reframe `<select aria-label="Clip reframing mode">` calling `handleReframeModeChange`.
- Show `trackStatusLine` under the selected clip.
- Keep `"use client"` at top of the view file.

- [ ] **Step 4: Run frontend tests**

```powershell
cd frontend
npx vitest run lib/reframe.test.ts
npm test
npm run typecheck
```

Expected: all PASS / typecheck clean.

- [ ] **Step 5: Commit**

```bash
git add frontend/lib/reframe.ts frontend/lib/reframe.test.ts frontend/lib/types.ts frontend/views/StudioPage.tsx
git commit -m "feat(studio): add Follow subject mode and track status on Next UI"
```

---

### Task 5: Full verify + merge to main

**Files:**
- None new (integration)

**Interfaces:**
- Consumes: all prior tasks
- Produces: follow-subject on local `main`

- [ ] **Step 1: Backend regression suite (focused + broader)**

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests/test_reframe_geometry.py tests/test_reframe_detect.py tests/test_reframe_track.py tests/test_reframe_ffmpeg.py tests/test_reframe_api.py tests/test_follow_subject_schema.py tests/test_prompt_match.py -q
```

Expected: PASS.

- [ ] **Step 2: Frontend full check**

```powershell
cd frontend
npm test
npm run typecheck
npm run build
```

Expected: PASS / clean build (backend not required for build).

- [ ] **Step 3: Manual smoke (record results in commit body or report)**

With `.\scripts\dev.ps1 -WebOnly`:

1. Open Studio, create or select a clip, set reframing to **Follow subject**.
2. Confirm status becomes `Tracking subject…` then `Subject track ready.` or failed copy.
3. Export once; if track ready, export should succeed; if failed/queued, center crop fallback still exports.

If backend/media unavailable, note blocked smoke in the merge commit message body and rely on automated tests.

- [ ] **Step 4: Merge into main and delete landing branch**

```powershell
git checkout main
git merge feat/follow-subject-reframe-main -m "Merge branch 'feat/follow-subject-reframe-main'"
# re-run quick verify on main:
cd frontend; npm test
cd ../backend; .\.venv\Scripts\python.exe -m pytest tests/test_reframe_api.py tests/test_follow_subject_schema.py -q
git branch -d feat/follow-subject-reframe-main
```

Do **not** delete `feat/follow-subject-reframe` in this task. Do **not** push unless the user asks.

- [ ] **Step 5: Confirm**

`git branch --show-current` → `main`  
`git log -1 --oneline` → merge commit present  
Alembic heads → only `0005_follow_subject`

---

## Self-review checklist (author)

1. **Spec coverage:** Alembic 0005 → Task 1; backend port → Tasks 2–3; Next UI → Task 4; local merge → Task 5.
2. **Placeholders:** none; large ports use exact `git show` extraction commands.
3. **Types:** `reframe_track_status` / `reframe_track_path` / `ReframeQueue` / `subjectTrackStatusLine` consistent across tasks.

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-15-follow-subject-land-on-main.md`. Two execution options:

**1. Subagent-Driven (recommended)** — fresh subagent per task, review between tasks  
**2. Inline Execution** — execute in this session with checkpoints  

Which approach?
