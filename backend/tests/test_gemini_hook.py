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
        gemini_api_key="  secret-key  ",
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