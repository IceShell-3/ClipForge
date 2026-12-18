from __future__ import annotations

import math
from typing import Any

from clipforge.analysis import WINDOW_MS


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    idx = (len(sorted_vals) - 1) * p
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    w = idx - lo
    return sorted_vals[lo] * (1 - w) + sorted_vals[hi] * w


def _robust_norm(values: list[float]) -> list[float]:
    if not values:
        return []
    ordered = sorted(values)
    med = _percentile(ordered, 0.5)
    abs_dev = sorted(abs(v - med) for v in values)
    mad = _percentile(abs_dev, 0.5) or 1e-6
    out: list[float] = []
    for v in values:
        z = (v - med) / (1.4826 * mad)
        # squash to 0..1-ish via sigmoid-ish clamp of relative change
        norm = max(0.0, min(1.0, 0.5 + z / 6.0))
        out.append(norm)
    return out


def merge_feature_windows(
    *,
    duration_ms: int,
    audio_windows: list[dict],
    vision_windows: list[dict],
    transcript_segments: list[dict],
) -> list[dict[str, Any]]:
    audio_by_start = {w["start_ms"]: w for w in audio_windows}
    vision_by_start = {w["start_ms"]: w for w in vision_windows}

    starts: list[int] = []
    t = 0
    while t < duration_ms:
        starts.append(t)
        t += WINDOW_MS

    rms_raw = [float(audio_by_start.get(s, {}).get("rms", 0.0)) for s in starts]
    peak_raw = [float(audio_by_start.get(s, {}).get("peak", 0.0)) for s in starts]
    motion_raw = [float(vision_by_start.get(s, {}).get("motion", 0.0)) for s in starts]
    scene_raw = [float(vision_by_start.get(s, {}).get("scene_change", 0.0)) for s in starts]
    static_raw = [float(vision_by_start.get(s, {}).get("static_ratio", 1.0)) for s in starts]

    rms_n = _robust_norm(rms_raw) if any(rms_raw) else [0.0] * len(starts)
    peak_n = _robust_norm(peak_raw) if any(peak_raw) else [0.0] * len(starts)
    # motion/scene already roughly 0..1
    motion_n = [max(0.0, min(1.0, m)) for m in motion_raw]
    scene_n = [max(0.0, min(1.0, s)) for s in scene_raw]

    merged: list[dict[str, Any]] = []
    for i, start in enumerate(starts):
        end = min(start + WINDOW_MS, duration_ms)
        if end <= start:
            continue
        missing_audio = start not in audio_by_start or bool(
            audio_by_start.get(start, {}).get("missing_audio", False)
        )
        if not audio_windows:
            missing_audio = True
        missing_vision = bool(vision_by_start.get(start, {}).get("missing_vision", False))
        if not vision_windows:
            missing_vision = True

        # speech density: fraction of window covered by transcript
        covered = 0
        for seg in transcript_segments:
            seg_start = int(seg["start_ms"])
            seg_end = int(seg["end_ms"])
            overlap = max(0, min(end, seg_end) - max(start, seg_start))
            covered += overlap
        speech_density = min(1.0, covered / max(1, end - start))
        voice_activity = 1.0 if covered > 0 else 0.0

        static_duration = static_raw[i] * ((end - start) / 1000.0)

        merged.append(
            {
                "start_ms": start,
                "end_ms": end,
                "signals": {
                    "rms_norm": rms_n[i] if not missing_audio else 0.0,
                    "peak_norm": peak_n[i] if not missing_audio else 0.0,
                    "speech_density": speech_density,
                    "voice_activity": voice_activity,
                    "motion_norm": motion_n[i] if not missing_vision else 0.0,
                    "scene_change": scene_n[i] if not missing_vision else 0.0,
                    "static_duration": static_duration if not missing_vision else 0.0,
                    "missing_audio": missing_audio,
                    "missing_vision": missing_vision,
                    "missing_speech": len(transcript_segments) == 0,
                },
            }
        )
    return merged
