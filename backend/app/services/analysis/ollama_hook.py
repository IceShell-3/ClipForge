"""Optional localhost Ollama scoring for opening pull and prompt match. Never sends media files."""

from __future__ import annotations

import re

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


def score_prompt_match(
    *,
    settings: Settings,
    prompt: str,
    excerpt: str,
    start: float,
    end: float,
) -> float | None:
    ollama_prompt = (
        "You score how well a video clip answers a viewer's search prompt. "
        "Reply with ONLY a number from 0 to 1. "
        "1 means the clip strongly satisfies what the viewer asked for. "
        f"Prompt: {prompt!r}. Clip excerpt: {excerpt!r}. "
        f"Clip span seconds: {start:.1f}–{end:.1f}."
    )
    timeout = settings.ollama_hook_timeout_ms / 1000.0
    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": ollama_prompt,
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