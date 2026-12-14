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
    assert (
        ollama_hook.score_opening_pull(
            settings=settings, words_text="hi", duration=10.0, opening_mean=0.1, body_mean=0.1
        )
        is None
    )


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
    assert (
        ollama_hook.score_prompt_match(
            settings=Settings(), prompt="x", excerpt="y", start=0.0, end=10.0
        )
        is None
    )


def test_ollama_reachable_false_on_connection_error(monkeypatch):
    def fake_get(url, timeout=None):
        raise ollama_hook.httpx.ConnectError("down")

    monkeypatch.setattr(ollama_hook.httpx, "get", fake_get)
    assert ollama_hook.ollama_reachable(Settings()) is False