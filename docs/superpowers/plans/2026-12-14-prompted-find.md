# Prompted Find Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an optional prompt on AI Analysis that steers continuous clip suggestions via keyword match (always) and optional localhost Ollama semantic match, without changing Accept → Studio.

**Architecture:** Keep existing candidate windows and stronger-hooks scoring. When `prompt` is set, compute `keyword_match`, optionally inject up to 3 hit-seeded windows, blend optional Ollama `semantic` into `match`, reserve 0.35 of Signal score for `match`, drop windows with `match < 0.25`, then overlap-cull to 8. Empty prompt leaves the current path unchanged.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy/SQLite/Alembic, httpx, pytest, React/Vitest, optional Ollama on localhost.

## Global Constraints

- Local-first: media never leaves the machine; Ollama calls are localhost HTTP with transcript excerpts only.
- Product copy: “Signal score”, “matches your prompt”, “mentions \<token\>” — never viral / third-party product names.
- Empty/whitespace prompt = no prompt (`match_source=none`); behavior identical to today.
- Ollama down/slow/bad JSON must not fail the job; fall back to keywords.
- Nudge recomputes keyword match only; clears semantic; does not call Ollama.
- Prompt max length 200 after trim; longer → HTTP 400 before enqueue.
- Match filter threshold: drop if `match < 0.25`. Match weight when prompt set: **0.35**; other measurements share **0.65**.
- Hit-seeded windows: max **3**; overlap skip if ratio > 0.5.
- Stage while semantic runs: `prompt_match`. UI strings exact: `Matching prompt with Ollama.`, `Prompt matched with keywords.`, `No clips matched that prompt.`
- CI must not require live Ollama.
- Follow existing analysis patterns (`jobs.py` opening_pull loop, `ollama_hook.py`, Alembic + `ensure_runtime_schema`, AnalysisPage session notes).

## File map

| File | Responsibility |
| --- | --- |
| `backend/app/services/analysis/prompt_match.py` | Tokenize, keyword_match, phrase bonus, blend_match, weight scaling |
| `backend/app/services/analysis/ollama_hook.py` | Add `score_prompt_match(...)` sibling to opening pull |
| `backend/app/services/analysis/score.py` | Accept optional `match` into score total + reason clause |
| `backend/app/services/analysis/candidates.py` | Hit seeds; optional match map into scoring/filter |
| `backend/app/services/analysis/jobs.py` | Prompt path: seeds, keyword, Ollama stage, match_source, no-match message |
| `backend/app/core/config.py` | No new settings unless needed (reuse Ollama settings) |
| `backend/app/db/models.py` | `prompt`, `match_source` |
| `backend/alembic/versions/0004_prompt_match.py` | Migration |
| `backend/app/db/base.py` | Runtime ALTER |
| `backend/app/api/analysis.py` | Request/response fields; 400 on overlong prompt |
| `backend/tests/test_prompt_match.py` | Pure keyword/blend/weight tests |
| `backend/tests/test_analysis_api.py` | Prompt persistence, no-match, Ollama fake |
| `frontend/src/lib/types.ts` / `api.ts` | Prompt fields; `startAnalysis` 4th arg |
| `frontend/src/pages/AnalysisPage.tsx` + test | Prompt input + status copy |
| Spec: `docs/superpowers/specs/2026-12-14-prompted-find-design.md` | Source of truth |

---

### Task 1: Keyword match helpers and weight scaling

**Files:**
- Create: `backend/app/services/analysis/prompt_match.py`
- Create: `backend/tests/test_prompt_match.py`

**Interfaces:**
- Produces:
  - `STOPWORDS: frozenset[str]`
  - `tokenize_prompt(prompt: str) -> list[str]`
  - `keyword_match(*, prompt: str, words: list[dict], start: float, end: float) -> float`
  - `blend_match(keyword: float, semantic: float | None) -> float`
  - `scale_weights_for_prompt(weights: dict[str, float], match_weight: float = 0.35) -> dict[str, float]` — returns weights that include `"match": 0.35` and scale existing MEASUREMENT keys to sum to `1 - match_weight`
  - `MATCH_MIN = 0.25`

- [ ] **Step 1: Write failing tests**

```python
from app.services.analysis.prompt_match import (
    MATCH_MIN,
    blend_match,
    keyword_match,
    scale_weights_for_prompt,
    tokenize_prompt,
)

def test_tokenize_drops_stopwords_and_lowercases():
    assert tokenize_prompt("  The Dunks and the funny bit ") == ["dunks", "funny", "bit"]

def test_keyword_match_counts_token_hits_in_window():
    words = [
        {"text": "What", "start": 0.0, "end": 0.2},
        {"text": "a", "start": 0.3, "end": 0.4},
        {"text": "dunk!", "start": 0.5, "end": 0.8},
        {"text": "Amazing", "start": 1.0, "end": 1.3},
    ]
    assert abs(keyword_match(prompt="the dunks", words=words, start=0.0, end=2.0) - 1.0) < 1e-9

def test_phrase_bonus_raises_floor():
    words = [
        {"text": "funny", "start": 0.0, "end": 0.3},
        {"text": "bit", "start": 0.4, "end": 0.6},
        {"text": "here", "start": 0.7, "end": 0.9},
    ]
    # single-token prompts after stopword drop still get contiguous phrase check on full normalized prompt
    score = keyword_match(prompt="funny bit", words=words, start=0.0, end=2.0)
    assert score >= 0.85

def test_blend_match_and_weight_scale():
    assert blend_match(0.0, None) == 0.0
    assert abs(blend_match(0.0, 1.0) - 0.6) < 1e-9
    scaled = scale_weights_for_prompt({"hook": 0.5, "energy": 0.5, "speech": 0.0, "boundary": 0.0, "motion": 0.0})
    assert abs(scaled["match"] - 0.35) < 1e-9
    assert abs(sum(v for k, v in scaled.items() if k != "match") - 0.65) < 1e-9
    assert MATCH_MIN == 0.25
```

- [ ] **Step 2: Run tests — expect fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_prompt_match.py -v`

Expected: FAIL (module missing).

- [ ] **Step 3: Implement `prompt_match.py`**

```python
"""Prompt keyword matching and Signal-score weight scaling for prompted find."""

from __future__ import annotations

import re
from typing import Any

STOPWORDS = frozenset({"a", "an", "the", "of", "to", "and", "or", "for", "in", "on", "at", "is", "it"})
MATCH_MIN = 0.25
_WORD_EDGE = re.compile(r"^[^\w]+|[^\w]+$", re.UNICODE)

def tokenize_prompt(prompt: str) -> list[str]:
    tokens: list[str] = []
    for raw in prompt.strip().split():
        cleaned = _WORD_EDGE.sub("", raw).lower()
        if cleaned and cleaned not in STOPWORDS:
            tokens.append(cleaned)
    return tokens

def _normalize_word(text: str) -> str:
    return _WORD_EDGE.sub("", str(text)).lower()

def keyword_match(*, prompt: str, words: list[dict[str, Any]], start: float, end: float) -> float:
    tokens = tokenize_prompt(prompt)
    window_words = [w for w in words if float(w["end"]) > start and float(w["start"]) < end]
    joined = " ".join(_normalize_word(w["text"]) for w in window_words).strip()
    token_phrase = " ".join(tokens)
    phrase_hit = bool(token_phrase) and token_phrase in joined
    if not tokens:
        return 0.0
    present = sum(1 for t in tokens if any(_normalize_word(w["text"]) == t for w in window_words))
    ratio = present / len(tokens)
    if phrase_hit:
        ratio = max(ratio, 0.85)
    return max(0.0, min(1.0, ratio))

def blend_match(keyword: float, semantic: float | None) -> float:
    if semantic is None:
        return max(0.0, min(1.0, keyword))
    return max(0.0, min(1.0, 0.4 * keyword + 0.6 * float(semantic)))

def scale_weights_for_prompt(weights: dict[str, float], match_weight: float = 0.35) -> dict[str, float]:
    base = {k: float(weights.get(k, 0.0)) for k in ("hook", "energy", "speech", "boundary", "motion")}
    total = sum(base.values())
    scaled = {k: (0.0 if total <= 0 else base[k] / total * (1.0 - match_weight)) for k in base}
    scaled["match"] = match_weight
    return scaled
```

Fix the duplicate `present =` lines in the real file — keep **exact token equality** only (second assignment). For phrase bonus, use stopword-stripped joined tokens as contiguous phrase: `" ".join(tokens)` in `joined` (joined from window normalized words).

Cleaner phrase check:

```python
token_phrase = " ".join(tokens)
phrase_hit = bool(token_phrase) and token_phrase in joined
```

- [ ] **Step 4: Run tests — expect pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_prompt_match.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analysis/prompt_match.py backend/tests/test_prompt_match.py
git commit -m "feat(analysis): add prompt keyword match helpers"
```

---

### Task 2: Fold `match` into `score_window` reasons and totals

**Files:**
- Modify: `backend/app/services/analysis/score.py`
- Modify: `backend/tests/test_analysis_score.py`

**Interfaces:**
- Consumes: `blend_match` results from callers
- Produces: `score_window(..., match: float | None = None, match_token: str | None = None)`  
  - When `match is None`: behavior unchanged (no match in total).  
  - When `match` is set: `components["match"] = match`; total uses `weights.get("match", 0)` in addition to MEASUREMENTS — **or** require callers to pass weights already from `scale_weights_for_prompt` and compute  
    `total = sum(components[n]*weights[n] for n in MEASUREMENTS) + (0 if match is None else match * weights.get("match", 0))`.  
  - Reason: if `match >= 0.5` and match is among top weighted contributions (treat `"match"` as a pseudo-measurement for clause picking), add `"matches your prompt"` or `"mentions {match_token}"` when `match_token` is set.

- [ ] **Step 1: Write failing test**

```python
def test_score_window_includes_match_weight_and_reason_clause():
    words = _words(0.0, 40, step=0.5)
    energy = [{"t": i * 0.5, "rms": 0.2} for i in range(80)]
    weights = scale_weights_for_prompt(renormalize_weights(PODCAST_WEIGHTS))
    result = score_window(
        start=0.0, end=20.0, words=words, scenes=[0.0],
        energy=energy, energy_median=0.2,
        motion=[{"t": float(i), "rms": 0.1} for i in range(40)], motion_median=0.1,
        weights=weights, match=0.9, match_token=None,
    )
    assert "matches your prompt" in result["reason"].lower()
    assert result["components"]["match"] == 0.9
    assert "viral" not in result["reason"].lower()
```

Import `scale_weights_for_prompt` in the test file.

- [ ] **Step 2: Run — expect fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_score.py::test_score_window_includes_match_weight_and_reason_clause -v`

- [ ] **Step 3: Implement**

Extend `score_window` signature with `match: float | None = None`, `match_token: str | None = None`. Store match in components when not None. Extend `_reason` to consider match clause when `match >= CLAUSE_MIN`. Keep MEASUREMENTS loop for the five core signals; add match into total separately using `weights.get("match", 0.0)`.

- [ ] **Step 4: Run full score + prompt_match tests**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_score.py tests/test_prompt_match.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analysis/score.py backend/tests/test_analysis_score.py
git commit -m "feat(analysis): include prompt match in signal score and reasons"
```

---

### Task 3: Ollama semantic prompt scorer

**Files:**
- Modify: `backend/app/services/analysis/ollama_hook.py`
- Modify: `backend/tests/test_ollama_hook.py`

**Interfaces:**
- Produces: `score_prompt_match(*, settings, prompt: str, excerpt: str, start: float, end: float) -> float | None`  
  Same HTTP pattern as `score_opening_pull`; ask for 0–1 “how well does this clip answer the prompt?”; return None on failure.

- [ ] **Step 1: Write failing tests** (monkeypatch httpx like existing file)

```python
def test_score_prompt_match_parses_float(monkeypatch):
    def fake_post(url, json=None, timeout=None):
        return FakeResponse(200, {"response": "0.7"})
    monkeypatch.setattr(ollama_hook.httpx, "post", fake_post)
    value = ollama_hook.score_prompt_match(
        settings=Settings(), prompt="dunks", excerpt="what a dunk", start=1.0, end=15.0
    )
    assert abs(value - 0.7) < 1e-9

def test_score_prompt_match_none_on_error(monkeypatch):
    def fake_post(url, json=None, timeout=None):
        raise ollama_hook.httpx.TimeoutException("slow")
    monkeypatch.setattr(ollama_hook.httpx, "post", fake_post)
    assert ollama_hook.score_prompt_match(
        settings=Settings(), prompt="x", excerpt="y", start=0.0, end=10.0
    ) is None
```

Reuse `FakeResponse` already in the test file (or duplicate the small stub).

- [ ] **Step 2: Run — expect fail**

- [ ] **Step 3: Implement `score_prompt_match`** mirroring `score_opening_pull` prompt/HTTP/`_FLOAT` parse.

- [ ] **Step 4: Run** `pytest tests/test_ollama_hook.py -q` — PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analysis/ollama_hook.py backend/tests/test_ollama_hook.py
git commit -m "feat(analysis): add Ollama semantic prompt match client"
```

---

### Task 4: Candidates seeds + jobs wiring + schema/API

**Files:**
- Modify: `backend/app/services/analysis/candidates.py`
- Modify: `backend/app/services/analysis/jobs.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/app/db/base.py`
- Create: `backend/alembic/versions/0004_prompt_match.py` (`down_revision = "0003_hook_source"`)
- Modify: `backend/app/api/analysis.py`
- Modify: `backend/tests/test_analysis_api.py`
- Optionally: unit tests for hit seeds in `test_prompt_match.py` or `test_analysis_score.py`

**Interfaces:**
- `seed_prompt_windows(words, prompt, duration, min_len, max_len, existing: list[tuple[float,float]]) -> list[tuple[float,float]]` (max 3)
- `build_suggestions(..., prompt: str | None = None, matches: dict[tuple[float,float], float] | None = None, match_tokens: dict[...] | None = None)`  
  - When prompt set: merge seeds into windows before score; use `scale_weights_for_prompt(weights)`; pass `match` from `matches` map (or compute keyword-only if map missing); filter out `match < MATCH_MIN` before final cull; include match in score_window.
- Jobs: store prompt; if prompt: keyword pre-score → cull → top 12 → stage `prompt_match` + Ollama → build matches map → `build_suggestions`; set `match_source`; if suggestions empty and prompt set: `error_message = "No clips matched that prompt."`
- Keep existing opening_pull path; run prompt match **after** hook pulls are known (or combine in one scoring pass). Practical order in `_execute`:
  1. Build windows (+ seeds if prompt).
  2. Existing opening_pull Ollama for hooks (unchanged, on cull survivors).
  3. If prompt: compute keyword matches; if ollama reachable, stage `prompt_match`, fill semantic; blend.
  4. `build_suggestions` with pulls + matches + prompt.
- `_rescore_suggestion`: if job.prompt: keyword_match only, `match=blend_match(kw, None)`, scaled weights; clear semantic in components.
- API: `prompt: str | None = None` on create; validate `len(trim) <= 200`; serialize `prompt`, `match_source`.

- [ ] **Step 1: Schema migration + model + runtime guard**

```python
# models
prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
match_source: Mapped[str] = mapped_column(String(16), nullable=False, default="none")

# ensure_runtime_schema analysis_jobs additions
"prompt": "TEXT",
"match_source": "VARCHAR(16) NOT NULL DEFAULT 'none'",
```

- [ ] **Step 2: Failing API tests**

```python
def test_analysis_stores_prompt_and_keywords_match_source(client, monkeypatch):
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda s: False)
    # start with prompt="dunks" using existing fixtures; assert job.prompt == "dunks" and match_source in ("keywords","none") 
    # If transcript fixtures contain dunks, expect suggestions; match_source == "keywords"

def test_overlong_prompt_returns_400(client):
    # POST prompt of 201 chars → 400

def test_no_match_sets_banner_message(client, monkeypatch):
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda s: False)
    # prompt that cannot hit fixture words → completed, suggestions [], error_message == "No clips matched that prompt."
```

Adapt to existing test helpers in `test_analysis_api.py`.

- [ ] **Step 3: Run — expect fail**

- [ ] **Step 4: Implement candidates seeds + jobs + API**

Hit seed sketch:

```python
def seed_prompt_windows(...):
    tokens = set(tokenize_prompt(prompt))
    if not tokens: return []
    seeds = []
    for i, w in enumerate(words):
        if _normalize_word(w["text"]) not in tokens:
            continue
        start = float(w["start"])
        # grow to mid band on word ends; prefer sentence start within 0.4s via existing helpers if available
        ...
        if overlap ok and len(seeds) < 3:
            seeds.append((round(start,3), round(end,3)))
    return seeds
```

- [ ] **Step 5: Full backend pytest -q — PASS**

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/analysis/candidates.py backend/app/services/analysis/jobs.py backend/app/db/models.py backend/app/db/base.py backend/alembic/versions/0004_prompt_match.py backend/app/api/analysis.py backend/tests/test_analysis_api.py
git commit -m "feat(analysis): wire optional prompt match into analysis jobs"
```

---

### Task 5: Frontend prompt field and status copy

**Files:**
- Modify: `frontend/src/lib/types.ts`
- Modify: `frontend/src/lib/api.ts`
- Modify: `frontend/src/pages/AnalysisPage.tsx`
- Modify: `frontend/src/pages/AnalysisPage.test.tsx`

**Interfaces:**
- `AnalysisJob.prompt: string | null`
- `AnalysisJob.match_source: "none" | "keywords" | "ollama"`
- `api.startAnalysis(mediaAssetId, editingProfile, sourceHasCaptions = false, prompt = "")` — omit/null when empty
- UI: controlled prompt input; exact status strings; session-only keywords note (mirror `sessionSignalsJobId` pattern); show no-match via existing `error_message` banner when completed

- [ ] **Step 1: Failing Vitest cases**

```typescript
it("sends the prompt with Find clips", async () => { /* type prompt, click Find, expect startAnalysis(..., "dunks") */ });
it("shows Matching prompt with Ollama when stage is prompt_match", async () => { ... });
it("shows session keywords note when match_source is keywords after completion", async () => { ... });
```

Update `job()` helper defaults: `prompt: null`, `match_source: "none"`.

- [ ] **Step 2: Run** `npm test -- --run src/pages/AnalysisPage.test.tsx` — expect fail

- [ ] **Step 3: Implement UI + api + types**

- [ ] **Step 4: Run Vitest + `npx tsc --noEmit` — PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/lib/types.ts frontend/src/lib/api.ts frontend/src/pages/AnalysisPage.tsx frontend/src/pages/AnalysisPage.test.tsx
git commit -m "feat(analysis): add optional prompt field to AI Analysis"
```

---

### Task 6: Verification pass

- [ ] **Step 1:** `cd backend; .\.venv\Scripts\python.exe -m pytest -q` — all PASS  
- [ ] **Step 2:** `cd frontend; npx tsc --noEmit; npm test -- --run` — all PASS  
- [ ] **Step 3:** Commit only if fixes were required  

---

## Self-review (plan vs spec)

| Spec item | Task |
| --- | --- |
| Optional prompt UI + API 200 cap | Tasks 4–5 |
| Keyword tokenize/stopwords/phrase 0.85 | Task 1 |
| Ollama semantic + keywords fallback | Tasks 3–4 |
| Blend 0.4/0.6; weight 0.35/0.65; filter 0.25 | Tasks 1–2, 4 |
| Hit seeds max 3 | Task 4 |
| match_source none/keywords/ollama | Task 4 |
| Stage prompt_match + UI strings | Tasks 4–5 |
| Nudge keyword-only | Task 4 |
| No-match banner | Tasks 4–5 |
| No stitch/cloud/live Ollama in CI | Out of scope / fakes |
