from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class EdlError(ValueError):
    """Raised when an EDL fails validation."""


def _require_dict(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise EdlError(f"{label} must be an object")
    return value


def validate_edl(
    data: dict[str, Any],
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    edl = _require_dict(data, "edl")
    version = edl.get("schemaVersion")
    if version != 1:
        raise EdlError("Unsupported EDL schemaVersion; only version 1 is accepted.")
    if edl.get("projectId") != project_id:
        raise EdlError("EDL projectId does not match the project.")
    if edl.get("assetId") != asset_id:
        raise EdlError("EDL assetId does not match the imported asset.")
    if edl.get("sourceFingerprint") != fingerprint:
        raise EdlError("EDL sourceFingerprint does not match the imported asset.")

    clips = edl.get("clips")
    if not isinstance(clips, list) or not clips:
        raise EdlError("EDL must contain a non-empty clips array.")
    if len(clips) > 2000:
        raise EdlError("EDL exceeds the maximum clip count.")

    normalized_clips: list[dict[str, Any]] = []
    intervals: list[tuple[int, int]] = []
    for index, raw_clip in enumerate(clips):
        clip = _require_dict(raw_clip, f"clips[{index}]")
        clip_id = clip.get("id")
        if not isinstance(clip_id, str) or not clip_id.strip():
            raise EdlError(f"clips[{index}].id must be a non-empty string")
        try:
            start = int(clip["sourceInMs"])
            end = int(clip["sourceOutMs"])
        except (KeyError, TypeError, ValueError) as exc:
            raise EdlError(f"clips[{index}] has invalid sourceInMs/sourceOutMs") from exc
        if start < 0 or end <= start:
            raise EdlError(f"clips[{index}] must satisfy 0 <= sourceInMs < sourceOutMs")
        if end > duration_ms:
            raise EdlError(f"clips[{index}] sourceOutMs exceeds source duration")
        if end - start < 1:
            raise EdlError(f"clips[{index}] is shorter than one millisecond")
        for other_start, other_end in intervals:
            if start < other_end and other_start < end:
                raise EdlError("Overlapping source intervals are not allowed in Phase 1")
        intervals.append((start, end))
        score = clip.get("score", None)
        if score is not None:
            try:
                score_f = float(score)
            except (TypeError, ValueError) as exc:
                raise EdlError(f"clips[{index}].score must be a number or null") from exc
            if not 0.0 <= score_f <= 1.0:
                raise EdlError(f"clips[{index}].score must be between 0 and 1")
            score = score_f
        reasons = clip.get("reasonCodes", ["manual_restore"])
        if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
            raise EdlError(f"clips[{index}].reasonCodes must be a string array")
        locked = bool(clip.get("locked", False))
        gain = clip.get("gainDb", 0)
        try:
            gain_f = float(gain)
        except (TypeError, ValueError) as exc:
            raise EdlError(f"clips[{index}].gainDb must be a number") from exc
        normalized_clips.append(
            {
                "id": clip_id,
                "sourceInMs": start,
                "sourceOutMs": end,
                "score": score,
                "reasonCodes": reasons,
                "locked": locked,
                "gainDb": gain_f,
            }
        )

    output = edl.get("output") or {"width": 1920, "height": 1080, "fps": 30}
    output = _require_dict(output, "output")
    try:
        width = int(output.get("width", 1920))
        height = int(output.get("height", 1080))
        fps = int(output.get("fps", 30))
    except (TypeError, ValueError) as exc:
        raise EdlError("output width/height/fps must be integers") from exc
    if width <= 0 or height <= 0 or fps <= 0:
        raise EdlError("output dimensions and fps must be positive")

    captions = edl.get("captions")
    if captions is not None:
        captions = _require_dict(captions, "captions")

    target = edl.get("targetDurationMs")
    if target is not None:
        target = _require_dict(target, "targetDurationMs")

    return {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset_id,
        "sourceFingerprint": fingerprint,
        "analysisRunId": edl.get("analysisRunId"),
        "targetDurationMs": target,
        "preset": edl.get("preset") or "manual",
        "clips": normalized_clips,
        "captions": captions,
        "output": {"width": width, "height": height, "fps": fps},
    }


def load_edl_file(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise EdlError("EDL file is not valid JSON") from exc
    if not isinstance(data, dict):
        raise EdlError("EDL root must be an object")
    return data
