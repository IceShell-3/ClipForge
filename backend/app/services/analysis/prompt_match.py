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
    window_tokens = [_normalize_word(w["text"]) for w in window_words]
    phrase_hit = False
    if tokens and len(tokens) <= len(window_tokens):
        width = len(tokens)
        for i in range(len(window_tokens) - width + 1):
            if window_tokens[i : i + width] == tokens:
                phrase_hit = True
                break
    if not tokens:
        return 0.0
    present = sum(1 for t in tokens if any(_normalize_word(w["text"]) == t for w in window_words))
    ratio = present / len(tokens)
    if phrase_hit:
        ratio = max(ratio, 0.85)
    return max(0.0, min(1.0, ratio))

def match_token_for_window(*, prompt: str, words: list[dict[str, Any]], start: float, end: float) -> str | None:
    tokens = tokenize_prompt(prompt)
    if not tokens:
        return None
    window_words = [w for w in words if float(w["end"]) > start and float(w["start"]) < end]
    hits = {token for token in tokens if any(_normalize_word(w["text"]) == token for w in window_words)}
    if len(hits) == 1:
        return next(iter(hits))
    return None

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