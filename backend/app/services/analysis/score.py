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


mean_rms = _mean


def _versus_median(mean: float | None, median: float) -> float:
    if mean is None:
        return 0.0
    if median <= 1e-9:
        return 1.0 if mean > 0 else 0.0
    return _clamp(mean / (2.0 * median))


HOOK_SECONDS = 2.0
HOOK_LOUDER_BY = 1.0  # opening must be twice as loud as the rest of the window for full credit
CLAUSE_MIN = 0.5  # a measurement must reach this before its clause is named in the reason
OPENER_WORDS = frozenset({"look", "wait", "stop", "never", "always", "hey", "wow"})
LOCAL_HOOK_WEIGHTS = {"loudness": 0.45, "question_punch": 0.25, "density": 0.15, "spike": 0.15}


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


def local_hook_features(
    *, words: list[dict[str, Any]], energy: list[dict[str, float]], start: float, end: float, energy_median: float
) -> dict[str, float]:
    loudness = _hook(energy, start, end)
    opening_words = _words_overlapping(words, start, start + HOOK_SECONDS)
    question_punch = 0.0
    if opening_words:
        first = str(opening_words[0]["text"]).strip()
        line_ends_question = False
        for word in opening_words:
            text = str(word["text"]).strip()
            if text.endswith("?"):
                line_ends_question = True
                break
            if text.endswith(".") or text.endswith("!"):
                break
        if line_ends_question:
            question_punch = 1.0
        elif first.lower().strip(".,!") in OPENER_WORDS:
            question_punch = 0.5
    density = _speech(words, start, start + HOOK_SECONDS)
    opening_samples = [float(s["rms"]) for s in energy if start <= float(s["t"]) < start + HOOK_SECONDS]
    peak = max(opening_samples) if opening_samples else 0.0
    spike = _versus_median(peak, energy_median)
    local = (
        LOCAL_HOOK_WEIGHTS["loudness"] * loudness
        + LOCAL_HOOK_WEIGHTS["question_punch"] * question_punch
        + LOCAL_HOOK_WEIGHTS["density"] * density
        + LOCAL_HOOK_WEIGHTS["spike"] * spike
    )
    return {
        "loudness": loudness,
        "question_punch": question_punch,
        "density": density,
        "spike": spike,
        "local_hook": _clamp(local),
    }


def blend_hook(local_hook: float, pull: float | None) -> float:
    if pull is None:
        return _clamp(local_hook)
    return _clamp(0.4 * local_hook + 0.6 * float(pull))


def _hook_clause(components: dict[str, float]) -> str | None:
    hook = components.get("hook", 0.0)
    if hook < CLAUSE_MIN:
        return None
    loudness = components.get("loudness", 0.0)
    question_punch = components.get("question_punch", 0.0)
    density = components.get("density", 0.0)
    spike = components.get("spike", 0.0)
    named = {
        "loudness": loudness,
        "question_punch": question_punch,
        "density": density,
        "spike": spike,
    }
    strongest = max(named, key=lambda name: named[name])
    if loudness >= 0.5 and strongest == "loudness":
        return "loud cold open"
    if question_punch >= 0.5 and strongest == "question_punch":
        return "question up front"
    return "strong opening pull"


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


def _match_clause(match: float, match_token: str | None) -> str:
    if match_token:
        return f"mentions {match_token}"
    return "matches your prompt"


def _reason(
    components: dict[str, float],
    weights: dict[str, float],
    *,
    match: float | None = None,
    match_token: str | None = None,
) -> str:
    weighted = {name: components[name] * weights.get(name, 0.0) for name in MEASUREMENTS}
    ranking = list(MEASUREMENTS)
    if match is not None:
        weighted["match"] = match * weights.get("match", 0.0)
        ranking.append("match")
    top = sorted(ranking, key=lambda name: weighted[name], reverse=True)[:2]
    chosen: list[str] = []
    for name in top:
        if name == "match":
            if match is not None and match >= CLAUSE_MIN:
                clause = _match_clause(match, match_token)
                if clause not in chosen:
                    chosen.append(clause)
            continue
        if name == "hook":
            clause = _hook_clause(components)
            if clause is not None and clause not in chosen:
                chosen.append(clause)
            continue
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
    pull: float | None = None,
    match: float | None = None,
    match_token: str | None = None,
) -> dict[str, Any]:
    features = local_hook_features(
        words=words, energy=energy, start=start, end=end, energy_median=energy_median
    )
    components: dict[str, Any] = {
        "hook": blend_hook(features["local_hook"], pull),
        "energy": _versus_median(_mean(energy, start, end), energy_median),
        "speech": _speech(words, start, end),
        "boundary": _boundary(words, scenes, start, end),
        "motion": _versus_median(_mean(motion, start, end), motion_median),
        "local_hook": features["local_hook"],
        "loudness": features["loudness"],
        "question_punch": features["question_punch"],
        "density": features["density"],
        "spike": features["spike"],
        "pull": pull,
    }
    if match is not None:
        components["match"] = match
    total = sum(components[name] * weights.get(name, 0.0) for name in MEASUREMENTS)
    if match is not None:
        total += match * weights.get("match", 0.0)
    return {
        "score": int(round(total * 100)),
        "reason": _reason(components, weights, match=match, match_token=match_token),
        "components": components,
    }
