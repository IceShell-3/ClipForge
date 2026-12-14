"""Candidate clip windows, overlap removal, and nudge steps."""

from __future__ import annotations

from typing import Any

from app.services.analysis.prompt_match import (
    MATCH_MIN,
    _normalize_word,
    blend_match,
    keyword_match,
    match_token_for_window,
    scale_weights_for_prompt,
    tokenize_prompt,
)
from app.services.analysis.score import score_window

PACING_BANDS: dict[str, tuple[float, float]] = {
    "fast": (8.0, 20.0),
    "dynamic": (8.0, 20.0),
    "timing_sensitive": (8.0, 20.0),
    "measured": (15.0, 45.0),
    "clear": (15.0, 45.0),
    "structured": (15.0, 45.0),
}


def pacing_band(pacing: str) -> tuple[float, float]:
    return PACING_BANDS.get(pacing, (15.0, 45.0))


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _nearest(points: list[float], target: float, tolerance: float) -> float | None:
    close = [point for point in points if abs(point - target) <= tolerance]
    if not close:
        return None
    return min(close, key=lambda point: abs(point - target))


def _excerpt(words: list[dict[str, Any]], start: float, end: float) -> str:
    chosen = [
        str(word["text"]).strip()
        for word in words
        if str(word["text"]).strip() and start - 0.01 <= float(word["start"]) < end
    ]
    return " ".join(chosen[:12])


SENTENCE_END = (".", "?", "!")
PAUSE_SECONDS = 0.35


def _sentence_start_indices(words: list[dict[str, Any]]) -> list[int]:
    """Words that begin a sentence: after end punctuation or after a clear pause."""
    starts: list[int] = []
    for index, word in enumerate(words):
        if index == 0:
            starts.append(index)
            continue
        previous = words[index - 1]
        after_punctuation = str(previous["text"]).rstrip().endswith(SENTENCE_END)
        after_pause = float(word["start"]) - float(previous["end"]) >= PAUSE_SECONDS
        if after_punctuation or after_pause:
            starts.append(index)
    return starts


def word_windows(words: list[dict[str, Any]], duration: float, min_len: float, max_len: float) -> list[tuple[float, float]]:
    target = (min_len + max_len) / 2
    ends = [float(word["end"]) for word in words]
    windows: list[tuple[float, float]] = []
    seen: set[tuple[float, float]] = set()
    allowed = _sentence_start_indices(words) or list(range(len(words)))
    for index in allowed:
        word = words[index]
        start = round(float(word["start"]), 3)
        desired = start + target
        options = [end for end in ends if start + min_len - 0.05 <= end <= min(duration, start + max_len) + 0.05]
        if not options:
            continue
        end = round(min(options, key=lambda value: abs(value - desired)), 3)
        if end <= start or end - start < min_len - 0.05 or end - start > max_len + 0.05:
            continue
        pair = (start, end)
        if pair not in seen:
            seen.add(pair)
            windows.append(pair)
    return windows


def _energy_windows(duration: float, min_len: float, max_len: float, scenes: list[float]) -> list[tuple[float, float]]:
    target = (min_len + max_len) / 2
    windows: list[tuple[float, float]] = []
    t = 0.0
    while t + min_len <= duration + 1e-6:
        raw_end = min(duration, t + target)
        start = _nearest(scenes, t, 0.4) or t
        end = _nearest(scenes, raw_end, 0.4) or raw_end
        if min_len - 0.05 <= end - start <= max_len + 0.05:
            windows.append((round(start, 3), round(end, 3)))
        t += max(0.5, target / 2)
    return windows


def _overlap_ratio(left: tuple[float, float], right: tuple[float, float]) -> float:
    intersection = max(0.0, min(left[1], right[1]) - max(left[0], right[0]))
    shorter = min(left[1] - left[0], right[1] - right[0])
    if shorter <= 0:
        return 1.0
    return intersection / shorter


def cull_overlapping_windows(
    windows: list[tuple[float, float]],
    *,
    threshold: float = 0.5,
    limit: int | None = None,
) -> list[tuple[float, float]]:
    kept: list[tuple[float, float]] = []
    for pair in windows:
        if any(_overlap_ratio(pair, other) > threshold for other in kept):
            continue
        kept.append(pair)
        if limit is not None and len(kept) >= limit:
            break
    return kept


def seed_prompt_windows(
    words: list[dict[str, Any]],
    prompt: str,
    duration: float,
    min_len: float,
    max_len: float,
    existing: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    tokens = set(tokenize_prompt(prompt))
    if not tokens:
        return []
    target = (min_len + max_len) / 2
    ends = [float(word["end"]) for word in words]
    sentence_starts = _sentence_start_indices(words)
    seeds: list[tuple[float, float]] = []
    pool = list(existing) + seeds
    for index, word in enumerate(words):
        if _normalize_word(str(word["text"])) not in tokens:
            continue
        hit_start = float(word["start"])
        start = hit_start
        nearest_sentence: float | None = None
        for sentence_index in sentence_starts:
            sentence_start = float(words[sentence_index]["start"])
            if abs(sentence_start - hit_start) <= 0.4:
                if nearest_sentence is None or abs(sentence_start - hit_start) < abs(nearest_sentence - hit_start):
                    nearest_sentence = sentence_start
        if nearest_sentence is not None:
            start = nearest_sentence
        start = round(start, 3)
        desired = start + target
        options = [
            end
            for end in ends
            if start + min_len - 0.05 <= end <= min(duration, start + max_len) + 0.05
        ]
        if not options:
            continue
        end = round(min(options, key=lambda value: abs(value - desired)), 3)
        if end <= start or end - start < min_len - 0.05 or end - start > max_len + 0.05:
            continue
        pair = (start, end)
        if any(_overlap_ratio(pair, other) > 0.5 for other in pool):
            continue
        seeds.append(pair)
        pool.append(pair)
        if len(seeds) >= 3:
            break
    return seeds


def build_suggestions(
    *,
    words: list[dict[str, Any]],
    scenes: list[float],
    energy: list[dict[str, float]],
    motion: list[dict[str, float]],
    duration: float,
    pacing: str,
    weights: dict[str, float],
    pulls: dict[tuple[float, float], float] | None = None,
    prompt: str | None = None,
    matches: dict[tuple[float, float], float] | None = None,
    match_tokens: dict[tuple[float, float], str] | None = None,
    semantics: dict[tuple[float, float], float | None] | None = None,
) -> list[dict[str, Any]]:
    min_len, max_len = pacing_band(pacing)
    if duration < min_len:
        return []
    windows = (
        word_windows(words, duration, min_len, max_len)
        if words
        else _energy_windows(duration, min_len, max_len, scenes)
    )
    if prompt and words and matches is None:
        for seed in seed_prompt_windows(words, prompt, duration, min_len, max_len, windows):
            if seed not in windows:
                windows.append(seed)
    if prompt and matches is not None:
        windows = list(matches.keys())
    active_weights = scale_weights_for_prompt(weights) if prompt else weights
    energy_median = _median([float(sample["rms"]) for sample in energy])
    motion_median = _median([float(sample["rms"]) for sample in motion])
    scored: list[dict[str, Any]] = []
    for start, end in windows:
        key = (round(start, 3), round(end, 3))
        pull = None if not pulls else pulls.get(key)
        match: float | None = None
        match_token: str | None = None
        keyword_score: float | None = None
        semantic_score: float | None = None
        if prompt:
            keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
            if matches is not None and key in matches:
                match = matches[key]
            else:
                match = blend_match(keyword_score, None)
            if match_tokens is not None and key in match_tokens:
                match_token = match_tokens[key]
            else:
                match_token = match_token_for_window(prompt=prompt, words=words, start=start, end=end)
            if semantics is not None and key in semantics:
                semantic_score = semantics[key]
        result = score_window(
            start=start,
            end=end,
            words=words,
            scenes=scenes,
            energy=energy,
            energy_median=energy_median,
            motion=motion,
            motion_median=motion_median,
            weights=active_weights,
            pull=pull,
            match=match,
            match_token=match_token,
        )
        components = dict(result["components"])
        if prompt:
            components["keyword_match"] = keyword_score
            if semantic_score is not None:
                components["semantic"] = semantic_score
        if prompt and match is not None and match < MATCH_MIN:
            continue
        scored.append(
            {
                "start": start,
                "end": end,
                "score": result["score"],
                "reason": result["reason"],
                "excerpt": _excerpt(words, start, end),
                "components": components,
            }
        )
    scored.sort(key=lambda item: item["score"], reverse=True)
    order = cull_overlapping_windows(
        [(item["start"], item["end"]) for item in scored],
        limit=8,
    )
    by_pair = {(item["start"], item["end"]): item for item in scored}
    return [by_pair[pair] for pair in order]


def nudge_range(
    *,
    start: float,
    end: float,
    edge: str,
    words: list[dict[str, Any]],
    scenes: list[float],
    min_len: float,
    max_len: float,
    duration: float,
) -> tuple[tuple[float, float] | None, str | None]:
    boundaries = sorted(
        {0.0, duration}
        | {float(word["start"]) for word in words}
        | {float(word["end"]) for word in words}
        | {float(scene) for scene in scenes}
    )
    if edge == "start":
        candidates = [point for point in boundaries if point < start - 0.1]
        message = "No earlier word boundary"
        if not candidates:
            return None, message
        new_start, new_end = candidates[-1], end
    else:
        candidates = [point for point in boundaries if point > end + 0.1]
        message = "No later word boundary"
        if not candidates:
            return None, message
        new_start, new_end = start, candidates[0]
    length = new_end - new_start
    if length > max_len + 0.05:
        return None, "Can't lengthen past this profile's maximum"
    if length < min_len - 0.05:
        return None, "Can't shorten past this profile's minimum length"
    return (round(new_start, 3), round(new_end, 3)), None
