"""Signal scores from measurable windows. Campaign relevance is not measured."""

from __future__ import annotations

from typing import Any

MEASUREMENTS = ("hook", "energy", "speech", "boundary", "motion")
PROFILE_TO_MEASUREMENT = {
    "opening_hook": "hook",
    "entertainment_value": "energy",
    "retention_potential": "speech",
    "narrative_completeness": "boundary",
    "visual_interest": "motion",
}
CLAUSES = {
    "hook": "hook in the opening",
    "energy": "audio peak",
    "speech": "speech through the clip",
    "boundary": "in-point on a sentence",
    "motion": "motion peak",
}


def renormalize_weights(profile_weights: dict[str, float]) -> dict[str, float]:
    mapped = {name: 0.0 for name in MEASUREMENTS}
    for key, value in profile_weights.items():
        measurement = PROFILE_TO_MEASUREMENT.get(key)
        if measurement is not None:
            mapped[measurement] += float(value)
    total = sum(mapped.values())
    if total <= 0:
        even = 1.0 / len(MEASUREMENTS)
        return {name: even for name in MEASUREMENTS}
    return {name: mapped[name] / total for name in MEASUREMENTS}


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _words_overlapping(words: list[dict[str, Any]], start: float, end: float) -> list[dict[str, Any]]:
    return [word for word in words if float(word["end"]) > start and float(word["start"]) < end]


def _mean(samples: list[dict[str, float]], start: float, end: float) -> float | None:
    values = [float(sample["rms"]) for sample in samples if start <= float(sample["t"]) < end]
    if not values:
        return None
    return sum(values) / len(values)


def _versus_median(mean: float | None, median: float) -> float:
    if mean is None:
        return 0.0
    if median <= 1e-9:
        return 1.0 if mean > 0 else 0.0
    return _clamp(mean / (2.0 * median))


HOOK_SECONDS = 2.0
HOOK_LOUDER_BY = 1.0  # opening must be twice as loud as the rest of the window for full credit
CLAUSE_MIN = 0.5  # a measurement must reach this before its clause is named in the reason


def _hook(energy: list[dict[str, float]], start: float, end: float) -> float:
    """Opening loudness against the rest of the window.

    Speech fills almost every second, so "contains a word" says nothing about a
    hook. A hook is an opening that is clearly louder than what follows it.
    """
    opening = _mean(energy, start, start + HOOK_SECONDS)
    body = _mean(energy, start + HOOK_SECONDS, end)
    if opening is None:
        return 0.0
    if body is None or body <= 1e-9:
        return 1.0 if opening > 1e-9 else 0.0
    lift = opening / body - 1.0
    return _clamp(lift / HOOK_LOUDER_BY)


def _speech(words: list[dict[str, Any]], start: float, end: float) -> float:
    duration = max(0.001, end - start)
    covered = 0.0
    for word in _words_overlapping(words, start, end):
        covered += max(0.0, min(float(word["end"]), end) - max(float(word["start"]), start))
    return _clamp(covered / duration)


def _boundary(words: list[dict[str, Any]], scenes: list[float], start: float, end: float) -> float:
    ordered = sorted(words, key=lambda word: float(word["start"]))
    gap_points = [
        float(left["end"])
        for left, right in zip(ordered, ordered[1:])
        if float(right["start"]) - float(left["end"]) >= 0.35
    ]
    start_points = list(scenes) + gap_points
    start_ok = any(abs(point - start) <= 0.4 for point in start_points)
    end_ok = any(
        abs(float(word["end"]) - end) <= 0.15 or abs(float(word["start"]) - end) <= 0.15 for word in ordered
    )
    if start_ok and end_ok:
        return 1.0
    if start_ok or end_ok:
        return 0.5
    return 0.0


def _reason(components: dict[str, float], weights: dict[str, float]) -> str:
    weighted = {name: components[name] * weights.get(name, 0.0) for name in MEASUREMENTS}
    top = sorted(MEASUREMENTS, key=lambda name: weighted[name], reverse=True)[:2]
    chosen: list[str] = []
    for name in top:
        clause = CLAUSES[name]
        if components[name] >= CLAUSE_MIN and clause not in chosen:
            chosen.append(clause)
    if components["boundary"] >= 1.0 and CLAUSES["boundary"] not in chosen:
        chosen.append(CLAUSES["boundary"])
    if not chosen:
        return "Low signal across the window."
    text = ", ".join(chosen)
    return text[0].upper() + text[1:] + "."


def score_window(
    *,
    start: float,
    end: float,
    words: list[dict[str, Any]],
    scenes: list[float],
    energy: list[dict[str, float]],
    energy_median: float,
    motion: list[dict[str, float]],
    motion_median: float,
    weights: dict[str, float],
) -> dict[str, Any]:
    components = {
        "hook": _hook(energy, start, end),
        "energy": _versus_median(_mean(energy, start, end), energy_median),
        "speech": _speech(words, start, end),
        "boundary": _boundary(words, scenes, start, end),
        "motion": _versus_median(_mean(motion, start, end), motion_median),
    }
    total = sum(components[name] * weights.get(name, 0.0) for name in MEASUREMENTS)
    return {
        "score": int(round(total * 100)),
        "reason": _reason(components, weights),
        "components": components,
    }
