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


def _hook(words: list[dict[str, Any]], energy: list[dict[str, float]], start: float, energy_median: float) -> float:
    hook_end = start + 2.0
    buckets = [sample for sample in energy if start <= float(sample["t"]) < hook_end]
    if not buckets:
        return 1.0 if _words_overlapping(words, start, hook_end) else 0.0
    hits = 0
    for sample in buckets:
        t0 = float(sample["t"])
        has_word = any(float(word["end"]) > t0 and float(word["start"]) < t0 + 0.5 for word in words)
        if has_word or float(sample["rms"]) > energy_median:
            hits += 1
    return hits / len(buckets)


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
        if components[name] > 0 and clause not in chosen:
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
        "hook": _hook(words, energy, start, energy_median),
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
