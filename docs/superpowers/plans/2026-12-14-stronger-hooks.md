# Stronger Hooks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make ClipForge suggestion ranking prefer windows with a stronger opening pull, using always-on local opening features and optional localhost Ollama scoring, without cloud calls or Opus-style product language.

**Architecture:** Keep existing candidate windows. Expand `score_window` so `opening_hook` is a blend of `local_hook` features (loudness, question/punch, density, spike) and an optional per-window `pull` float from Ollama. The analysis job probes Ollama once before scoring; on success it scores openings for a capped set of top local candidates, reblends, then overlap-culls to 8. Nudge recomputes local features only and clears `pull`. UI shows a quiet progress line while Ollama runs and records `hook_source` on the job.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy/SQLite/Alembic, httpx (already in requirements), pytest, React/Vitest, optional Ollama on `127.0.0.1:11434`.

## Global Constraints

- Local-first: media never leaves the machine; Ollama calls are localhost HTTP with transcript snippets and numeric summaries only.
- Product copy: “Signal score”, “opening pull”, “strong opening pull”, “question up front”, “loud cold open” — never viral / entertainment / third-party product names.
- Ollama down, slow, or invalid JSON must not fail the analysis job; fall back to signals.
- Nudge must not call Ollama; after nudge `opening_hook = local_hook` and `pull` is cleared.
- Default CI must not require a live Ollama or model download.
- Settings use `CLIPFORGE_` prefix via pydantic-settings.
- Follow existing patterns in `backend/app/services/analysis/`, Alembic + `ensure_runtime_schema`, and AnalysisPage progress copy.

## File map

| File | Responsibility |
| --- | --- |
| `backend/app/services/analysis/score.py` | Local opening features, blend, hook-specific reason clauses, `score_window(..., pull=)` |
| `backend/app/services/analysis/ollama_hook.py` | Reachability + per-window pull HTTP client (httpx) |
| `backend/app/services/analysis/candidates.py` | Optional pulls map into scoring; unchanged window geometry |
| `backend/app/services/analysis/jobs.py` | Stage `opening_pull`, call Ollama, set `hook_source` / `ollama_model`, nudge clears pull |
| `backend/app/core/config.py` | `ollama_base_url`, `ollama_model`, `ollama_hook_timeout_ms` |
| `backend/app/db/models.py` | `AnalysisJob.hook_source`, `AnalysisJob.ollama_model` |
| `backend/alembic/versions/0003_hook_source.py` | Migration for new columns |
| `backend/app/db/base.py` | Runtime ALTER for new columns |
| `backend/app/api/analysis.py` | Serialize new job fields |
| `backend/tests/test_analysis_score.py` | Local features, blend, reasons |
| `backend/tests/test_ollama_hook.py` | Fake httpx / client success + failure |
| `backend/tests/test_analysis_api.py` | Job records `hook_source` (extend existing patterns) |
| `frontend/src/lib/types.ts` | `hook_source`, `ollama_model` on `AnalysisJob` |
| `frontend/src/pages/AnalysisPage.tsx` | Progress + completed quiet note |
| `frontend/src/pages/AnalysisPage.test.tsx` | Vitest for new copy |
| Spec (done): `docs/superpowers/specs/2026-12-14-stronger-hooks-design.md` | Source of truth |

---

### Task 1: Local opening features, blend, and reason clauses

**Files:**
- Modify: `backend/app/services/analysis/score.py`
- Test: `backend/tests/test_analysis_score.py`

**Interfaces:**
- Consumes: existing energy/words helpers in `score.py`
- Produces:
  - `OPENER_WORDS: frozenset[str]`
  - `local_hook_features(*, words, energy, start, end, energy_median) -> dict[str, float]` with keys `loudness`, `question_punch`, `density`, `spike`, `local_hook`
  - `blend_hook(local_hook: float, pull: float | None) -> float`
  - `score_window(..., pull: float | None = None) -> dict` whose `components` include measurement keys plus `local_hook`, `pull` (float or omitted/`None`), and feature keys needed for reasons
  - Hook reason text never contains `"hook in the opening"`

- [ ] **Step 1: Write the failing tests**

Add to `backend/tests/test_analysis_score.py`:

```python
from app.services.analysis.score import blend_hook, local_hook_features, score_window, renormalize_weights

def test_question_opening_beats_flat_statement_in_local_hook():
    words_q = [{"text": "Really?", "start": 0.0, "end": 0.4}, {"text": "yes", "start": 0.5, "end": 0.8}]
    words_flat = [{"text": "The", "start": 0.0, "end": 0.2}, {"text": "car", "start": 0.3, "end": 0.5}]
    energy = [{"t": i * 0.5, "rms": 0.2} for i in range(40)]
    q = local_hook_features(words=words_q, energy=energy, start=0.0, end=20.0, energy_median=0.2)
    flat = local_hook_features(words=words_flat, energy=energy, start=0.0, end=20.0, energy_median=0.2)
    assert q["question_punch"] == 1.0
    assert flat["question_punch"] == 0.0
    assert q["local_hook"] > flat["local_hook"]


def test_blend_hook_prefers_pull_when_present():
    assert blend_hook(0.0, None) == 0.0
    assert abs(blend_hook(0.0, 1.0) - 0.6) < 1e-9
    assert abs(blend_hook(1.0, 0.0) - 0.4) < 1e-9


def test_score_window_reason_uses_clipforge_hook_clauses_not_old_hook_string():
    loud = [{"t": i * 0.5, "rms": 0.8 if i < 4 else 0.2} for i in range(80)]
    words = [{"text": "Wait", "start": 0.0, "end": 0.3}, {"text": "for", "start": 0.4, "end": 0.6}] + [
        {"text": f"w{i}", "start": 1.0 + i * 0.4, "end": 1.3 + i * 0.4} for i in range(40)
    ]
    result = score_window(
        start=0.0,
        end=20.0,
        words=words,
        scenes=[0.0],
        energy=loud,
        energy_median=0.3,
        motion=[{"t": float(i), "rms": 0.1} for i in range(40)],
        motion_median=0.1,
        weights=renormalize_weights(PODCAST_WEIGHTS),
        pull=0.9,
    )
    lowered = result["reason"].lower()
    assert "hook in the opening" not in lowered
    assert "viral" not in lowered
    assert result["components"]["pull"] == 0.9
    assert "local_hook" in result["components"]
    assert any(phrase in lowered for phrase in ("strong opening pull", "loud cold open", "question up front"))
```

Keep existing tests that still apply. Update any test that asserts `"hook in the opening"` to expect the new clauses (or assert absence of the old string and presence of a new one). Keep `test_flat_opening_gets_no_hook_credit_even_with_words_everywhere` — flat energy + no question should keep `components["hook"]` low and omit hook clauses.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_score.py::test_question_opening_beats_flat_statement_in_local_hook tests/test_analysis_score.py::test_blend_hook_prefers_pull_when_present tests/test_analysis_score.py::test_score_window_reason_uses_clipforge_hook_clauses_not_old_hook_string -v`

Expected: FAIL with `ImportError` / `not defined` for `local_hook_features` / `blend_hook`.

- [ ] **Step 3: Implement local features, blend, and reasons**

In `score.py`:

```python
OPENER_WORDS = frozenset({"look", "wait", "stop", "never", "always", "hey", "wow"})
LOCAL_HOOK_WEIGHTS = {"loudness": 0.45, "question_punch": 0.25, "density": 0.15, "spike": 0.15}

def local_hook_features(*, words, energy, start, end, energy_median) -> dict[str, float]:
    loudness = _hook(energy, start, end)  # existing loudness-lift helper
    opening_words = _words_overlapping(words, start, start + HOOK_SECONDS)
    question_punch = 0.0
    if opening_words:
        first = str(opening_words[0]["text"]).strip()
        if first.endswith("?"):
            question_punch = 1.0
        elif first.lower().strip(".,!") in OPENER_WORDS:
            question_punch = 0.5
    density = _speech(words, start, start + HOOK_SECONDS)
    opening_samples = [float(s["rms"]) for s in energy if start <= float(s["t"]) < start + HOOK_SECONDS]
    peak = max(opening_samples) if opening_samples else 0.0
    spike = _versus_median(peak, energy_median)
    local = (
        LOCAL_HOOK_WEIGHTS["loudness"] * loudness
        + LOCAL_HOOK_WEIGHTS["question_punch"] * question_punch
        + LOCAL_HOOK_WEIGHTS["density"] * density
        + LOCAL_HOOK_WEIGHTS["spike"] * spike
    )
    return {
        "loudness": loudness,
        "question_punch": question_punch,
        "density": density,
        "spike": spike,
        "local_hook": _clamp(local),
    }

def blend_hook(local_hook: float, pull: float | None) -> float:
    if pull is None:
        return _clamp(local_hook)
    return _clamp(0.4 * local_hook + 0.6 * float(pull))
```

Replace generic `CLAUSES["hook"]` usage in `_reason` with a helper that picks among:

- `"loud cold open"` when `loudness >= 0.5` and loudness is the strongest named hook feature
- `"question up front"` when `question_punch >= 0.5` and it wins
- else `"strong opening pull"` when blended `hook >= CLAUSE_MIN`

Remove the string `"hook in the opening"` entirely.

`score_window` must accept `pull: float | None = None`, set `components["hook"] = blend_hook(...)`, and include `local_hook`, feature keys, and `pull` (use `None` when absent).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_score.py -v`

Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analysis/score.py backend/tests/test_analysis_score.py
git commit -m "feat(analysis): score opening pull from local hook features"
```

---

### Task 2: Ollama hook client

**Files:**
- Create: `backend/app/services/analysis/ollama_hook.py`
- Create: `backend/tests/test_ollama_hook.py`
- Modify: `backend/app/core/config.py`

**Interfaces:**
- Consumes: `Settings` fields below; httpx
- Produces:
  - Settings: `ollama_base_url: str = "http://127.0.0.1:11434"`, `ollama_model: str = "llama3.2"`, `ollama_hook_timeout_ms: int = 5000`
  - `ollama_reachable(settings: Settings) -> bool`
  - `score_opening_pull(*, settings, words_text: str, duration: float, opening_mean: float, body_mean: float) -> float | None`
  - Never raises into the job for network/parse errors; return `None`

- [ ] **Step 1: Add settings fields**

In `backend/app/core/config.py` on `Settings`:

```python
ollama_base_url: str = Field(default="http://127.0.0.1:11434")
ollama_model: str = Field(default="llama3.2")
ollama_hook_timeout_ms: int = Field(default=5000, ge=500, le=60000)
```

- [ ] **Step 2: Write the failing client tests**

Create `backend/tests/test_ollama_hook.py`:

```python
from app.core.config import Settings
from app.services.analysis import ollama_hook

class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload
    def json(self):
        return self._payload
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("http error")

def test_score_opening_pull_parses_numeric_response(monkeypatch):
    def fake_post(url, json=None, timeout=None):
        return FakeResponse(200, {"response": "0.82"})
    monkeypatch.setattr(ollama_hook.httpx, "post", fake_post)
    settings = Settings(ollama_base_url="http://127.0.0.1:11434", ollama_model="llama3.2")
    value = ollama_hook.score_opening_pull(
        settings=settings,
        words_text="Wait until you see this",
        duration=18.0,
        opening_mean=0.4,
        body_mean=0.2,
    )
    assert abs(value - 0.82) < 1e-9

def test_score_opening_pull_returns_none_on_timeout(monkeypatch):
    def fake_post(url, json=None, timeout=None):
        raise ollama_hook.httpx.TimeoutException("slow")
    monkeypatch.setattr(ollama_hook.httpx, "post", fake_post)
    settings = Settings()
    assert ollama_hook.score_opening_pull(
        settings=settings, words_text="hi", duration=10.0, opening_mean=0.1, body_mean=0.1
    ) is None

def test_ollama_reachable_false_on_connection_error(monkeypatch):
    def fake_get(url, timeout=None):
        raise ollama_hook.httpx.ConnectError("down")
    monkeypatch.setattr(ollama_hook.httpx, "get", fake_get)
    assert ollama_hook.ollama_reachable(Settings()) is False
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_ollama_hook.py -v`

Expected: FAIL (module missing).

- [ ] **Step 4: Implement `ollama_hook.py`**

```python
"""Optional localhost Ollama scoring for opening pull. Never sends media files."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.config import Settings

_FLOAT = re.compile(r"([01](?:\.\d+)?|0?\.\d+)")

def ollama_reachable(settings: Settings) -> bool:
    try:
        response = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.5)
        return response.status_code == 200
    except Exception:
        return False

def score_opening_pull(
    *,
    settings: Settings,
    words_text: str,
    duration: float,
    opening_mean: float,
    body_mean: float,
) -> float | None:
    prompt = (
        "You score short-form video openings. Reply with ONLY a number from 0 to 1. "
        "1 means a cold viewer would keep watching past the first two seconds. "
        f"Opening words: {words_text!r}. Clip length seconds: {duration:.1f}. "
        f"Opening RMS {opening_mean:.3f}, rest-of-clip RMS {body_mean:.3f}."
    )
    timeout = settings.ollama_hook_timeout_ms / 1000.0
    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        raw = str(response.json().get("response", "")).strip()
    except Exception:
        return None
    match = _FLOAT.search(raw)
    if not match:
        return None
    value = float(match.group(1))
    if 0.0 <= value <= 1.0:
        return value
    return None
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_ollama_hook.py tests/test_analysis_score.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/core/config.py backend/app/services/analysis/ollama_hook.py backend/tests/test_ollama_hook.py
git commit -m "feat(analysis): add optional Ollama opening-pull client"
```

---

### Task 3: Wire pulls into candidates + jobs; persist hook_source

**Files:**
- Modify: `backend/app/services/analysis/candidates.py`
- Modify: `backend/app/services/analysis/jobs.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/base.py`
- Create: `backend/alembic/versions/0003_hook_source.py`
- Modify: `backend/app/api/analysis.py`
- Modify: `backend/tests/test_analysis_api.py` (and `test_system_and_db.py` if it asserts columns)
- Test: extend / add job-level tests with monkeypatched Ollama

**Interfaces:**
- Consumes: `score_window(..., pull=)`, `ollama_reachable`, `score_opening_pull`, `local_hook_features` / `_mean` for energy summary
- Produces:
  - `build_suggestions(..., pulls: dict[tuple[float, float], float] | None = None)`
  - Job fields `hook_source: str` default `"signals"`, `ollama_model: str | None`
  - During Ollama scoring set `job.stage = "opening_pull"` then finish `completed` with `hook_source` `ollama` or `signals`
  - `_rescore_suggestion` calls `score_window(..., pull=None)` and must strip any previous `pull` from components

- [ ] **Step 1: Schema — model, migration, runtime guard**

Add to `AnalysisJob`:

```python
hook_source: Mapped[str] = mapped_column(String(16), nullable=False, default="signals")
ollama_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
```

Alembic `0003_hook_source.py` (`down_revision = "0002_analysis_captions"`):

```python
def upgrade() -> None:
    op.add_column("analysis_jobs", sa.Column("hook_source", sa.String(16), nullable=False, server_default="signals"))
    op.add_column("analysis_jobs", sa.Column("ollama_model", sa.String(64), nullable=True))

def downgrade() -> None:
    op.drop_column("analysis_jobs", "ollama_model")
    op.drop_column("analysis_jobs", "hook_source")
```

In `ensure_runtime_schema` additions for `analysis_jobs`:

```python
"hook_source": "VARCHAR(16) NOT NULL DEFAULT 'signals'",
"ollama_model": "VARCHAR(64)",
```

- [ ] **Step 2: Pass optional pulls through `build_suggestions`**

```python
def build_suggestions(..., pulls: dict[tuple[float, float], float] | None = None) -> list[dict[str, Any]]:
    ...
    for start, end in windows:
        key = (round(start, 3), round(end, 3))
        pull = None if not pulls else pulls.get(key)
        result = score_window(..., pull=pull)
```

Round keys consistently wherever pulls are filled.

- [ ] **Step 3: Write failing API/job test for hook_source**

Extend `backend/tests/test_analysis_api.py` (follow existing monkeypatch of `transcribe_media` / `collect_signals`):

```python
def test_completed_job_records_signals_hook_source_when_ollama_down(client, monkeypatch):
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)
    # start analysis with existing fixtures; wait/poll until completed
    # assert body["hook_source"] == "signals"
    # assert body["ollama_model"] is None

def test_completed_job_records_ollama_when_pulls_return(client, monkeypatch):
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr(
        "app.services.analysis.ollama_hook.score_opening_pull",
        lambda **kwargs: 0.9,
    )
    # complete job; assert hook_source == "ollama" and ollama_model == settings model
```

Adapt to the file’s real client helpers; do not invent a new test harness.

- [ ] **Step 4: Run the new tests — expect fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_api.py -k hook_source -v`

Expected: FAIL (missing columns / fields / wiring).

- [ ] **Step 5: Implement jobs wiring**

In `_execute` after transcription, before final persistence:

1. In `_execute`, after words/signals are ready:
   - Import `word_windows`, `_energy_windows`, `pacing_band` from candidates; import `_mean` from score (export `_mean` as a public `mean_energy` alias if tests need it, or duplicate the tiny helper in jobs).
   - `min_len, max_len = pacing_band(...)`; build `windows` via `word_windows` or `_energy_windows`.
   - Score each window with `score_window(..., pull=None)`; sort by score descending; take up to **24** `(round(start,3), round(end,3))` keys.
   - `pulls: dict[tuple[float,float], float] = {}`.
   - If `ollama_reachable(self._settings)`: set `job.stage = "opening_pull"`, `job.progress_pct = 90`, commit; for each key call `score_opening_pull` with first-12-word text and opening/body means; store only successful floats in `pulls`.
   - `suggestions = build_suggestions(..., pulls=pulls or None)`.
   - `job.hook_source = "ollama" if pulls else "signals"`; `job.ollama_model = self._settings.ollama_model if pulls else None`.

2. `_rescore_suggestion`: `score_window(..., pull=None)` only; ensure saved components have `"pull": None` or omit pull.

3. Serialize in `AnalysisJobResponse` + `serialize_job`: add `hook_source: str`, `ollama_model: str | None`.

- [ ] **Step 6: Run backend tests**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest -q`

Expected: all PASS.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/analysis/candidates.py backend/app/services/analysis/jobs.py backend/app/db/models.py backend/app/db/base.py backend/alembic/versions/0003_hook_source.py backend/app/api/analysis.py backend/tests/test_analysis_api.py backend/tests/test_system_and_db.py
git commit -m "feat(analysis): optional Ollama opening pull on analysis jobs"
```

---

### Task 4: Frontend status copy

**Files:**
- Modify: `frontend/src/lib/types.ts`
- Modify: `frontend/src/pages/AnalysisPage.tsx`
- Modify: `frontend/src/pages/AnalysisPage.test.tsx`

**Interfaces:**
- Consumes: `AnalysisJob.hook_source`, `AnalysisJob.ollama_model`, `stage === "opening_pull"`
- Produces: UI strings exactly:
  - Running + stage opening_pull: `Scoring opening pull with Ollama.`
  - Completed + `hook_source === "signals"`: `Opening pull from local signals.`

- [ ] **Step 1: Write the failing Vitest cases**

Update the `job()` helper defaults:

```typescript
hook_source: "signals",
ollama_model: null,
```

Add:

```typescript
it("shows Ollama opening-pull progress", async () => {
  vi.mocked(api.startAnalysis).mockResolvedValue(
    job({ status: "running", stage: "opening_pull", progress_pct: 90, device: "cpu" })
  );
  // render + Find clips
  expect(await screen.findByText(/Scoring opening pull with Ollama/i)).toBeInTheDocument();
});

it("notes local signals after completion when hook_source is signals", async () => {
  vi.mocked(api.startAnalysis).mockResolvedValue(
    job({
      status: "completed",
      stage: "score",
      progress_pct: 100,
      hook_source: "signals",
      suggestions: [
        {
          id: "s1",
          rank: 1,
          start_time: 0,
          end_time: 15,
          score: 70,
          reason: "Strong opening pull.",
          excerpt: "Wait for it",
          components: {},
          accepted_clip_id: null,
          caption_lines: [],
        },
      ],
    })
  );
  // render + Find clips (or set job via latestAnalysis mock)
  expect(await screen.findByText(/Opening pull from local signals/i)).toBeInTheDocument();
});
```

Match existing test patterns for polling/`getAnalysis` if Find clips alone is not enough.

- [ ] **Step 2: Run Vitest — expect fail**

Run: `cd frontend; npm test -- --run src/pages/AnalysisPage.test.tsx`

Expected: FAIL on missing copy / types.

- [ ] **Step 3: Implement types + UI**

`types.ts` on `AnalysisJob`:

```typescript
hook_source: "signals" | "ollama";
ollama_model: string | null;
```

In `AnalysisPage.tsx` progress block:

```tsx
{job?.stage === "opening_pull" && (
  <p className="mt-2 text-indigo-300">Scoring opening pull with Ollama.</p>
)}
```

After successful completed state (near other banners):

```tsx
{job?.status === "completed" && job.hook_source === "signals" && (
  <p className="text-sm text-muted-foreground">Opening pull from local signals.</p>
)}
```

- [ ] **Step 4: Run Vitest — expect pass**

Run: `cd frontend; npm test -- --run src/pages/AnalysisPage.test.tsx`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/types.ts frontend/src/pages/AnalysisPage.tsx frontend/src/pages/AnalysisPage.test.tsx
git commit -m "feat(analysis): show opening-pull status in AI Analysis"
```

---

### Task 5: Verification pass

**Files:** none new — run suites and fix any fallout from Tasks 1–4.

- [ ] **Step 1: Backend full suite**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest -q`

Expected: all PASS.

- [ ] **Step 2: Frontend typecheck + tests**

Run: `cd frontend; npx tsc --noEmit; npm test -- --run`

Expected: clean tsc, all Vitest PASS.

- [ ] **Step 3: Manual smoke (optional if Ollama installed)**

- Without Ollama: Find clips → completed job `hook_source=signals`, quiet note visible, reasons use new clauses.
- With Ollama + model pulled: stage briefly `opening_pull`, completed `hook_source=ollama`, top reasons can say “strong opening pull”.
- Nudge a suggestion: stays fast; components have no live pull.

- [ ] **Step 4: Final commit only if verification fixed files**

If fixes were needed:

```bash
git add -A
git commit -m "fix(analysis): finish stronger-hooks verification fallout"
```

Otherwise no empty commit.

---

## Self-review (plan vs spec)

| Spec requirement | Task |
| --- | --- |
| Local loudness / question / density / spike → `local_hook` | Task 1 |
| Blend 0.4 / 0.6 with optional pull | Task 1 |
| ClipForge reason clauses; no old “hook in the opening” / viral | Task 1 |
| Ollama settings + localhost client + None on failure | Task 2 |
| Reachability; job continues on Ollama failure | Tasks 2–3 |
| Cap / sequential scoring; stage UI for Ollama | Task 3 (+ UI Task 4) |
| `hook_source` / `ollama_model` persistence + API | Task 3 |
| Nudge local-only, clear pull | Task 3 |
| Progress + completed quiet note | Task 4 |
| CI without live Ollama | Tasks 2–3 fakes |
| No stitch / captions polish / prompts / cloud | Out of scope — not in tasks |
