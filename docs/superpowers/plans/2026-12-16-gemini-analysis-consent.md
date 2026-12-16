# Gemini Analysis Consent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score existing analysis windows with Gemini for opening pull and prompted find only when external-AI consent and an API key are set, falling back per window to Ollama and then local signals.

**Architecture:** Add `gemini_hook.py` beside `ollama_hook.py`. `AnalysisQueue` tries Gemini first for each pre-culled window, then Ollama. `hook_source` / `match_source` record which provider actually returned a score. The analysis JSON includes a response-only `gemini_allowed` boolean (no new column, no API key) so the Analysis page can name Gemini in the progress line.

**Tech Stack:** FastAPI, httpx, pydantic-settings (`CLIPFORGE_` prefix), existing analysis queue, Next.js Analysis page, pytest, Vitest.

## Global Constraints

- Call Gemini only when `external_ai_consent` is true and `gemini_api_key` is non-empty.
- `gemini_api_key` defaults to `""` (`CLIPFORGE_GEMINI_API_KEY`). `gemini_model` defaults to `gemini-2.5-flash`.
- Reuse `ollama_hook_timeout_ms` as the Gemini HTTP timeout.
- Send the key in the `x-goog-api-key` header. Do not put it in the URL, logs, or API responses.
- Payload is the same text facts as the Ollama prompts (opening words, duration, RMS, prompt, excerpt, span). No media files, frames, or filesystem paths.
- A missing score, timeout, non-2xx, or number outside `[0, 1]` is a miss. Fall through. Do not fail the analysis job.
- `hook_source`: `gemini` if any opening-pull score came from Gemini, else `ollama` if any came from Ollama, else `signals`.
- `match_source` when a prompt was set: `gemini`, else `ollama`, else `keywords`.
- Progress copy names the provider tried first. Per-window fallback does not change the line mid-stage.
- Gemini allowed: `Scoring opening pull with Gemini.` and `Matching prompt with Gemini.`
- Gemini not allowed and Ollama in use: keep `Scoring opening pull with Ollama.` and `Matching prompt with Ollama.`
- Completed: `Opening pull from Gemini.` when `hook_source == gemini`. `Prompt matched with Gemini.` when `match_source == gemini`.
- No migration. CI must not call Gemini or require a key.
- No in-app consent toggle, no Gemini clip proposals, no other cloud provider.

## File map

| File | Responsibility |
| --- | --- |
| `backend/app/core/config.py` | `gemini_api_key`, `gemini_model` |
| `.env.example` | Empty `CLIPFORGE_GEMINI_API_KEY` and model placeholder |
| `backend/app/services/analysis/gemini_hook.py` | Allowed check, two score functions |
| `backend/tests/test_gemini_hook.py` | Fake httpx; no live network |
| `backend/app/services/analysis/jobs.py` | Per-window Gemini then Ollama; set sources |
| `backend/app/api/analysis.py` | Response field `gemini_allowed` |
| `backend/tests/test_analysis_api.py` | Job source labels |
| `frontend/lib/types.ts` | `gemini` union members and `gemini_allowed` |
| `frontend/views/AnalysisPage.tsx` | Progress and completed copy |
| `frontend/views/AnalysisPage.test.tsx` | Copy tests |

---

### Task 1: Gemini settings and HTTP client

**Files:**
- Modify: `backend/app/core/config.py`
- Modify: `.env.example`
- Create: `backend/app/services/analysis/gemini_hook.py`
- Test: `backend/tests/test_gemini_hook.py`

**Interfaces:**
- Consumes: `Settings.external_ai_consent`, `Settings.ollama_hook_timeout_ms`
- Produces:
  - `gemini_allowed(settings: Settings) -> bool`
  - `score_opening_pull(*, settings, words_text: str, duration: float, opening_mean: float, body_mean: float) -> float | None`
  - `score_prompt_match(*, settings, prompt: str, excerpt: str, start: float, end: float) -> float | None`

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_gemini_hook.py`:

```python
from app.core.config import Settings
from app.services.analysis import gemini_hook


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("http error")


def test_gemini_allowed_requires_consent_and_key():
    assert gemini_hook.gemini_allowed(Settings(external_ai_consent=False, gemini_api_key="k")) is False
    assert gemini_hook.gemini_allowed(Settings(external_ai_consent=True, gemini_api_key="  ")) is False
    assert gemini_hook.gemini_allowed(Settings(external_ai_consent=True, gemini_api_key="k")) is True


def test_score_opening_pull_skips_http_without_consent(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("http called")

    monkeypatch.setattr(gemini_hook.httpx, "post", boom)
    assert (
        gemini_hook.score_opening_pull(
            settings=Settings(external_ai_consent=False, gemini_api_key="secret"),
            words_text="Wait",
            duration=12.0,
            opening_mean=0.4,
            body_mean=0.2,
        )
        is None
    )


def test_score_opening_pull_posts_key_in_header_not_url(monkeypatch):
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen["url"] = url
        seen["headers"] = headers
        seen["json"] = json
        seen["timeout"] = timeout
        return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "0.81"}]}}]})

    monkeypatch.setattr(gemini_hook.httpx, "post", fake_post)
    settings = Settings(
        external_ai_consent=True,
        gemini_api_key="secret-key",
        gemini_model="gemini-2.5-flash",
        ollama_hook_timeout_ms=5000,
    )
    value = gemini_hook.score_opening_pull(
        settings=settings,
        words_text="Wait until you see this",
        duration=18.0,
        opening_mean=0.4,
        body_mean=0.2,
    )
    assert abs(value - 0.81) < 1e-9
    assert "secret-key" not in seen["url"]
    assert seen["headers"]["x-goog-api-key"] == "secret-key"
    assert seen["url"].endswith("/models/gemini-2.5-flash:generateContent")
    assert seen["timeout"] == 5.0
    prompt = seen["json"]["contents"][0]["parts"][0]["text"]
    assert "Wait until you see this" in prompt
    assert "C:\\" not in prompt
    assert "http" not in prompt.lower()


def test_score_opening_pull_none_on_http_error(monkeypatch):
    def fake_post(url, json=None, headers=None, timeout=None):
        return FakeResponse(500, {})

    monkeypatch.setattr(gemini_hook.httpx, "post", fake_post)
    settings = Settings(external_ai_consent=True, gemini_api_key="k")
    assert (
        gemini_hook.score_opening_pull(
            settings=settings, words_text="hi", duration=10.0, opening_mean=0.1, body_mean=0.1
        )
        is None
    )


def test_score_prompt_match_rejects_out_of_range(monkeypatch):
    def fake_post(url, json=None, headers=None, timeout=None):
        return FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "1.4"}]}}]})

    monkeypatch.setattr(gemini_hook.httpx, "post", fake_post)
    assert (
        gemini_hook.score_prompt_match(
            settings=Settings(external_ai_consent=True, gemini_api_key="k"),
            prompt="dunks",
            excerpt="what a dunk",
            start=1.0,
            end=15.0,
        )
        is None
    )
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_gemini_hook.py -v`

Expected: FAIL with `ModuleNotFoundError` or `ImportError` for `gemini_hook`.

- [ ] **Step 3: Add settings, env placeholder, and client**

In `backend/app/core/config.py`, after `ollama_hook_timeout_ms`:

```python
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")
```

In `.env.example`, under the external AI comment, add:

```text
CLIPFORGE_GEMINI_API_KEY=
CLIPFORGE_GEMINI_MODEL=gemini-2.5-flash
```

Create `backend/app/services/analysis/gemini_hook.py`:

```python
"""Optional Gemini scoring for opening pull and prompt match. Never sends media files."""

from __future__ import annotations

import re

import httpx

from app.core.config import Settings

_FLOAT = re.compile(r"([01](?:\.\d+)?|0?\.\d+)")
_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def gemini_allowed(settings: Settings) -> bool:
    return bool(settings.external_ai_consent and settings.gemini_api_key.strip())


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
    return _generate(settings, prompt)


def score_prompt_match(
    *,
    settings: Settings,
    prompt: str,
    excerpt: str,
    start: float,
    end: float,
) -> float | None:
    text = (
        "You score how well a video clip answers a viewer's search prompt. "
        "Reply with ONLY a number from 0 to 1. "
        "1 means the clip strongly satisfies what the viewer asked for. "
        f"Prompt: {prompt!r}. Clip excerpt: {excerpt!r}. "
        f"Clip span seconds: {start:.1f}–{end:.1f}."
    )
    return _generate(settings, text)


def _generate(settings: Settings, prompt: str) -> float | None:
    if not gemini_allowed(settings):
        return None
    url = _ENDPOINT.format(model=settings.gemini_model)
    timeout = settings.ollama_hook_timeout_ms / 1000.0
    try:
        response = httpx.post(
            url,
            headers={"x-goog-api-key": settings.gemini_api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0},
            },
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        parts = data["candidates"][0]["content"]["parts"]
        raw = str(parts[0].get("text", "")).strip()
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

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_gemini_hook.py -v`

Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/config.py backend/app/services/analysis/gemini_hook.py backend/tests/test_gemini_hook.py .env.example
git commit -m "feat(analysis): add consent-gated Gemini score client"
```

---

### Task 2: Per-window fallback in the analysis job

**Files:**
- Modify: `backend/app/services/analysis/jobs.py`
- Modify: `backend/app/api/analysis.py`
- Modify: `backend/tests/test_analysis_api.py`

**Interfaces:**
- Consumes: `gemini_hook.gemini_allowed`, `gemini_hook.score_opening_pull`, `gemini_hook.score_prompt_match`, `ollama_hook.ollama_reachable`, `ollama_hook.score_opening_pull`, `ollama_hook.score_prompt_match`
- Produces: completed jobs set `hook_source` and `match_source` as in Global Constraints. `AnalysisJobResponse.gemini_allowed: bool` is computed from settings at serialize time and is not stored.

- [ ] **Step 1: Write the failing API tests**

Add to `backend/tests/test_analysis_api.py`:

```python
def test_gemini_pull_sets_hook_source(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_opening_pull", lambda **kwargs: 0.77)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr(
        "app.services.analysis.ollama_hook.score_opening_pull",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("ollama used")),
    )

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "gemini"
    assert job["suggestions"][0]["components"].get("pull") == 0.77


def test_gemini_miss_falls_back_to_ollama(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_opening_pull", lambda **kwargs: None)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.ollama_hook.score_opening_pull", lambda **kwargs: 0.4)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "ollama"
    assert job["suggestions"][0]["components"].get("pull") == 0.4


def test_prompt_match_records_gemini(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_prompt_match", lambda **kwargs: 0.66)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "prompt": "dunks"},
    )
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["match_source"] == "gemini"
```

In `test_completed_job_records_ollama_when_pulls_return` and `test_completed_job_records_signals_hook_source_when_ollama_down`, add:

```python
monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: False)
```

so a local `.env` with consent on cannot flip those assertions.

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_api.py::test_gemini_pull_sets_hook_source tests/test_analysis_api.py::test_gemini_miss_falls_back_to_ollama tests/test_analysis_api.py::test_prompt_match_records_gemini -v`

Expected: FAIL because jobs never call Gemini (`hook_source` is `ollama` or `signals`, `match_source` is not `gemini`).

- [ ] **Step 3: Wire jobs and the response field**

In `backend/app/services/analysis/jobs.py`, import `gemini_hook` next to `ollama_hook`.

Replace the opening-pull block that starts at `pulls: dict[...] = {}` and ends before `matches: dict[...]` with:

```python
            pulls: dict[tuple[float, float], float] = {}
            pull_from_gemini = False
            gemini_on = gemini_hook.gemini_allowed(self._settings)
            ollama_on = ollama_hook.ollama_reachable(self._settings)
            if gemini_on or ollama_on:
                with self._session_factory() as db:
                    job = db.get(AnalysisJob, job_id)
                    if job is None or job.status == "cancelled":
                        return
                    job.stage = "opening_pull"
                    job.progress_pct = 90
                    db.commit()
                for start, end in top_keys:
                    with self._session_factory() as db:
                        job = db.get(AnalysisJob, job_id)
                        if job is None or job.status == "cancelled":
                            return
                    opening_mean = mean_rms(energy, start, start + HOOK_SECONDS) or 0.0
                    body_mean = mean_rms(energy, start + HOOK_SECONDS, end) or 0.0
                    words_text = _excerpt(words, start, end)
                    duration_s = end - start
                    pull = None
                    if gemini_on:
                        pull = gemini_hook.score_opening_pull(
                            settings=self._settings,
                            words_text=words_text,
                            duration=duration_s,
                            opening_mean=opening_mean,
                            body_mean=body_mean,
                        )
                        if pull is not None:
                            pull_from_gemini = True
                    if pull is None and ollama_on:
                        pull = ollama_hook.score_opening_pull(
                            settings=self._settings,
                            words_text=words_text,
                            duration=duration_s,
                            opening_mean=opening_mean,
                            body_mean=body_mean,
                        )
                    if pull is not None:
                        pulls[(start, end)] = pull
```

Replace the prompt-match remote branch so each window tries Gemini, then Ollama. Track `match_from_gemini` and `saw_semantic`. Keep the keyword-only `else` branch when both providers are off. Structure:

```python
                gemini_on = gemini_hook.gemini_allowed(self._settings)
                ollama_on = ollama_hook.ollama_reachable(self._settings)
                match_from_gemini = False
                saw_semantic = False
                if gemini_on or ollama_on:
                    with self._session_factory() as db:
                        job = db.get(AnalysisJob, job_id)
                        if job is None or job.status == "cancelled":
                            return
                        job.stage = "prompt_match"
                        job.progress_pct = 95
                        db.commit()
                    for start, end in top_keys:
                        with self._session_factory() as db:
                            job = db.get(AnalysisJob, job_id)
                            if job is None or job.status == "cancelled":
                                return
                        key = (round(start, 3), round(end, 3))
                        keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
                        excerpt = _excerpt(words, start, end)
                        semantic = None
                        if gemini_on:
                            semantic = gemini_hook.score_prompt_match(
                                settings=self._settings,
                                prompt=prompt,
                                excerpt=excerpt,
                                start=start,
                                end=end,
                            )
                            if semantic is not None:
                                match_from_gemini = True
                        if semantic is None and ollama_on:
                            semantic = ollama_hook.score_prompt_match(
                                settings=self._settings,
                                prompt=prompt,
                                excerpt=excerpt,
                                start=start,
                                end=end,
                            )
                        if semantic is not None:
                            saw_semantic = True
                        semantics[key] = semantic
                        matches[key] = blend_match(keyword_score, semantic)
                        token = match_token_for_window(prompt=prompt, words=words, start=start, end=end)
                        if token:
                            match_tokens[key] = token
                else:
                    for start, end in top_keys:
                        key = (round(start, 3), round(end, 3))
                        keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
                        semantics[key] = None
                        matches[key] = blend_match(keyword_score, None)
                        token = match_token_for_window(prompt=prompt, words=words, start=start, end=end)
                        if token:
                            match_tokens[key] = token
                if match_from_gemini:
                    match_source = "gemini"
                elif saw_semantic:
                    match_source = "ollama"
                else:
                    match_source = "keywords"
```

Replace the final source assignment:

```python
            if pull_from_gemini:
                hook_source = "gemini"
            elif pulls:
                hook_source = "ollama"
            else:
                hook_source = "signals"
            ollama_model = self._settings.ollama_model if hook_source == "ollama" else None
```

Leave `ollama_model` unset for Gemini so the key and Gemini model name are not stored on the job.

In `backend/app/api/analysis.py`:

- Add `gemini_allowed: bool` to `AnalysisJobResponse`.
- Import `gemini_hook`.
- In `serialize_job`, set `gemini_allowed=gemini_hook.gemini_allowed(get_settings())`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_analysis_api.py tests/test_gemini_hook.py -q`

Expected: PASS, including the previous Ollama and signals tests.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analysis/jobs.py backend/app/api/analysis.py backend/tests/test_analysis_api.py
git commit -m "feat(analysis): score windows with Gemini before Ollama"
```

---

### Task 3: Analysis page copy

**Files:**
- Modify: `frontend/lib/types.ts`
- Modify: `frontend/views/AnalysisPage.tsx`
- Modify: `frontend/views/AnalysisPage.test.tsx`

**Interfaces:**
- Consumes: `AnalysisJob.gemini_allowed`, `hook_source`, `match_source`, `stage`
- Produces: progress and completed strings from Global Constraints. Completed Gemini lines use the same session-job pattern as the signals and keywords notes (show for the job started in this visit).

- [ ] **Step 1: Write the failing UI tests**

In `job()` inside `frontend/views/AnalysisPage.test.tsx`, add `gemini_allowed: false`.

Extend the unions in the test's `AnalysisJob` usage by adding the field on the type in `frontend/lib/types.ts` as part of Step 3; the test file can set it once the type allows it. Add these tests:

```tsx
  it("shows Gemini opening-pull progress when Gemini is allowed", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "running", stage: "opening_pull", progress_pct: 90, gemini_allowed: true })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Scoring opening pull with Gemini.")).toBeInTheDocument();
  });

  it("shows a completed Gemini opening-pull note", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({ status: "completed", stage: "score", progress_pct: 100, hook_source: "gemini", gemini_allowed: true })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Opening pull from Gemini.")).toBeInTheDocument();
  });

  it("shows Gemini prompt-match progress and completed copy", async () => {
    vi.mocked(api.startAnalysis).mockResolvedValue(
      job({
        status: "completed",
        stage: "score",
        progress_pct: 100,
        prompt: "dunks",
        match_source: "gemini",
        gemini_allowed: true,
        suggestions: [
          {
            id: "s1",
            rank: 1,
            start_time: 0,
            end_time: 15,
            score: 70,
            reason: "Matched dunk highlight.",
            excerpt: "huge dunk",
            components: {},
            accepted_clip_id: null,
            caption_lines: [],
          },
        ],
      })
    );
    render(
      <AnalysisPage
        assets={[asset]}
        profiles={[{ id: "podcasts", name: "Podcasts", description: "", default_aspect_ratio: "9:16", default_reframe_mode: "center_crop", audio_target_lufs: -14, pacing: "measured" }]}
        projects={[]}
        apiBaseUrl=""
        initialAssetId="asset-1"
        onAccepted={() => undefined}
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /find clips/i }));
    expect(await screen.findByText("Prompt matched with Gemini.")).toBeInTheDocument();
  });
```

Also add a running-job case in that last test or a sibling: `stage: "prompt_match"` and `status: "running"` expects `Matching prompt with Gemini.` when `gemini_allowed` is true. Keep the existing Ollama progress test unchanged; its job defaults `gemini_allowed` to false.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `cd frontend; npx vitest run views/AnalysisPage.test.tsx`

Expected: FAIL because the Gemini strings are missing and `gemini_allowed` / `"gemini"` are not on the type yet.

- [ ] **Step 3: Update types and the page**

In `frontend/lib/types.ts` on `AnalysisJob`:

```ts
  hook_source: "signals" | "ollama" | "gemini";
  ollama_model: string | null;
  prompt: string | null;
  match_source: "none" | "keywords" | "ollama" | "gemini";
  gemini_allowed: boolean;
```

In `frontend/views/AnalysisPage.tsx`:

- Track `sessionGeminiHookJobId` and `sessionGeminiMatchJobId` the same way as `sessionSignalsJobId` and `sessionKeywordsJobId` (set on the started job and on poll when the completed source is `gemini`; clear the hook id when a new find completes with a different `hook_source`).
- Progress:

```tsx
{job?.stage === "opening_pull" && (
  <p className="mt-2 text-indigo-300">
    {job.gemini_allowed ? "Scoring opening pull with Gemini." : "Scoring opening pull with Ollama."}
  </p>
)}
{job?.stage === "prompt_match" && (
  <p className="mt-2 text-indigo-300">
    {job.gemini_allowed ? "Matching prompt with Gemini." : "Matching prompt with Ollama."}
  </p>
)}
```

- Completed notes, same muted style as the signals line:

```tsx
{job?.status === "completed" && job.hook_source === "gemini" && job.id === sessionGeminiHookJobId && (
  <p className="text-sm text-muted-foreground">Opening pull from Gemini.</p>
)}
{job?.status === "completed" && job.match_source === "gemini" && job.id === sessionGeminiMatchJobId && (
  <p className="text-sm text-muted-foreground">Prompt matched with Gemini.</p>
)}
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `cd frontend; npx vitest run views/AnalysisPage.test.tsx; npm run typecheck`

Expected: PASS and typecheck clean.

- [ ] **Step 5: Commit**

```bash
git add frontend/lib/types.ts frontend/views/AnalysisPage.tsx frontend/views/AnalysisPage.test.tsx
git commit -m "feat(analysis): show when opening pull or prompt match used Gemini"
```

---

## Self-review

1. **Spec coverage:** Consent and key gate, header not URL, text-only prompts, per-window fallback, source labels, progress and completed copy, no migration, fake HTTP tests — Tasks 1–3. In-app consent, clip proposals, and media upload are not tasks.
2. **Placeholders:** none. The keyword-only `else` branch in Task 2 keeps the existing loop already in `jobs.py` (lines that set `semantics[key] = None` and `blend_match(keyword_score, None)`).
3. **Types:** `gemini_allowed`, `score_opening_pull`, `score_prompt_match`, `hook_source` `gemini`, `match_source` `gemini` match across tasks.

## Execution handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-16-gemini-analysis-consent.md`. Two execution options:

**1. Subagent-Driven (recommended)** — fresh subagent per task, review between tasks

**2. Inline Execution** — execute tasks in this session with checkpoints

Which approach?
