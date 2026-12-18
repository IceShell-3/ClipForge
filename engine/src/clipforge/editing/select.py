from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from clipforge.editing.score import score_window
from clipforge.util import new_id

MIN_CANDIDATE_MS = 8000
MAX_CANDIDATE_MS = 45000
CONTEXT_BEFORE_MS = 4000
CONTEXT_AFTER_MS = 5000
ACTIVE_SCORE = 0.28


@dataclass(frozen=True)
class Candidate:
    start_ms: int
    end_ms: int
    score: float
    reason_codes: tuple[str, ...]


def _clip_duration(start: int, end: int) -> int:
    return max(0, end - start)


def build_candidates(
    windows: list[dict[str, Any]],
    *,
    source_duration_ms: int,
) -> list[Candidate]:
    min_candidate_ms = MIN_CANDIDATE_MS
    if source_duration_ms < MIN_CANDIDATE_MS * 2:
        min_candidate_ms = max(250, source_duration_ms // 3)

    scored: list[tuple[int, int, float, list[str]]] = []
    for win in windows:
        score, reasons = score_window(win["signals"])
        scored.append((int(win["start_ms"]), int(win["end_ms"]), score, reasons))

    # Aggregate contiguous active windows.
    groups: list[Candidate] = []
    i = 0
    while i < len(scored):
        start, end, score, reasons = scored[i]
        if score < ACTIVE_SCORE:
            i += 1
            continue
        j = i
        reason_set = list(reasons)
        total_score = score
        count = 1
        while j + 1 < len(scored) and scored[j + 1][2] >= ACTIVE_SCORE:
            j += 1
            total_score += scored[j][2]
            count += 1
            for r in scored[j][3]:
                if r not in reason_set:
                    reason_set.append(r)
        g_start = scored[i][0]
        g_end = scored[j][1]
        avg = total_score / count
        groups.append(Candidate(g_start, g_end, avg, tuple(reason_set)))
        i = j + 1

    # If nothing cleared the activity threshold, take the single best window
    # (still evidence-based — not random) so short fixtures can draft.
    if not groups and scored:
        best = max(scored, key=lambda row: (row[2], -row[0]))
        if best[2] > 0:
            groups.append(Candidate(best[0], best[1], best[2], tuple(best[3] or ["context_padding"])))

    # Expand context and clamp.
    expanded: list[Candidate] = []
    for c in groups:
        before = CONTEXT_BEFORE_MS if source_duration_ms >= MIN_CANDIDATE_MS else min(CONTEXT_BEFORE_MS, 500)
        after = CONTEXT_AFTER_MS if source_duration_ms >= MIN_CANDIDATE_MS else min(CONTEXT_AFTER_MS, 500)
        start = max(0, c.start_ms - before)
        end = min(source_duration_ms, c.end_ms + after)
        if expanded and start <= expanded[-1].end_ms + 2000:
            prev = expanded[-1]
            reasons = list(dict.fromkeys(list(prev.reason_codes) + list(c.reason_codes)))
            if "context_padding" not in reasons:
                reasons.append("context_padding")
            merged_score = max(prev.score, c.score)
            expanded[-1] = Candidate(prev.start_ms, max(prev.end_ms, end), merged_score, tuple(reasons))
        else:
            reasons = list(c.reason_codes)
            if "context_padding" not in reasons:
                reasons.append("context_padding")
            expanded.append(Candidate(start, end, c.score, tuple(reasons)))

    # Enforce duration bounds by splitting long ones / dropping tiny.
    final: list[Candidate] = []
    for c in expanded:
        dur = _clip_duration(c.start_ms, c.end_ms)
        if dur < min_candidate_ms:
            if c.score >= 0.35 and dur >= 250:
                final.append(c)
            continue
        if dur <= MAX_CANDIDATE_MS:
            final.append(c)
            continue
        cursor = c.start_ms
        while cursor < c.end_ms:
            piece_end = min(c.end_ms, cursor + MAX_CANDIDATE_MS)
            if piece_end - cursor >= min_candidate_ms or piece_end == c.end_ms:
                final.append(Candidate(cursor, piece_end, c.score, c.reason_codes))
            cursor = piece_end
    return final


def plan_draft(
    candidates: list[Candidate],
    *,
    target_min_ms: int,
    target_max_ms: int,
    preferred_ms: int,
    locks: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """Select by score then chronological order. Returns clips + optional shortfall warning."""
    selected_intervals: list[tuple[int, int, float, tuple[str, ...], bool]] = []
    for lock in locks or []:
        selected_intervals.append(
            (
                int(lock["sourceInMs"]),
                int(lock["sourceOutMs"]),
                float(lock.get("score") or 1.0),
                tuple(lock.get("reasonCodes") or ["locked"]),
                True,
            )
        )

    def total_ms(intervals: list[tuple[int, int, float, tuple[str, ...], bool]]) -> int:
        return sum(b - a for a, b, *_ in intervals)

    locked_ms = total_ms(selected_intervals)
    warning = None
    if locked_ms > target_max_ms:
        warning = "Locked clips exceed the target maximum duration."

    ranked = sorted(candidates, key=lambda c: (-c.score, c.start_ms, c.start_ms))
    for c in ranked:
        if warning and locked_ms > target_max_ms:
            break
        # skip if overlaps selected
        overlaps = any(c.start_ms < b and a < c.end_ms for a, b, *_ in selected_intervals)
        if overlaps:
            continue
        proposed = selected_intervals + [(c.start_ms, c.end_ms, c.score, c.reason_codes, False)]
        if total_ms(proposed) > target_max_ms:
            continue
        selected_intervals = proposed
        if total_ms(selected_intervals) >= preferred_ms and c.score < 0.45:
            break

    if total_ms(selected_intervals) < target_min_ms:
        warning = warning or (
            f"Draft duration {total_ms(selected_intervals)}ms is below target minimum {target_min_ms}ms."
        )

    # Chronological order for playback.
    selected_intervals.sort(key=lambda x: (x[0], x[1]))
    clips = [
        {
            "id": new_id(),
            "sourceInMs": a,
            "sourceOutMs": b,
            "score": score,
            "reasonCodes": list(reasons),
            "locked": locked,
            "gainDb": 0.0,
        }
        for a, b, score, reasons, locked in selected_intervals
    ]
    return clips, warning
