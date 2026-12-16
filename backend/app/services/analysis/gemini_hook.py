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
            headers={"x-goog-api-key": settings.gemini_api_key.strip()},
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