from __future__ import annotations

import copy
from typing import Any

from clipforge.editing.edl import EdlError, validate_edl
from clipforge.util import new_id


def _sorted_clips(edl: dict[str, Any]) -> list[dict[str, Any]]:
    return list(edl["clips"])


def _validate_working(
    edl: dict[str, Any],
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    return validate_edl(
        edl,
        project_id=project_id,
        asset_id=asset_id,
        fingerprint=fingerprint,
        duration_ms=duration_ms,
    )


def split_clip(
    edl: dict[str, Any],
    clip_id: str,
    at_source_ms: int,
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    clips = _sorted_clips(working)
    for index, clip in enumerate(clips):
        if clip["id"] != clip_id:
            continue
        start = int(clip["sourceInMs"])
        end = int(clip["sourceOutMs"])
        if not (start < at_source_ms < end):
            raise EdlError("Split point must be strictly inside the clip.")
        left = dict(clip)
        left["sourceOutMs"] = at_source_ms
        right = dict(clip)
        right["id"] = new_id()
        right["sourceInMs"] = at_source_ms
        clips[index : index + 1] = [left, right]
        working["clips"] = clips
        return _validate_working(
            working,
            project_id=project_id,
            asset_id=asset_id,
            fingerprint=fingerprint,
            duration_ms=duration_ms,
        )
    raise EdlError("Clip not found.")


def trim_clip(
    edl: dict[str, Any],
    clip_id: str,
    *,
    source_in_ms: int | None,
    source_out_ms: int | None,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    clips = _sorted_clips(working)
    for clip in clips:
        if clip["id"] != clip_id:
            continue
        start = int(clip["sourceInMs"]) if source_in_ms is None else int(source_in_ms)
        end = int(clip["sourceOutMs"]) if source_out_ms is None else int(source_out_ms)
        clip["sourceInMs"] = start
        clip["sourceOutMs"] = end
        working["clips"] = clips
        return _validate_working(
            working,
            project_id=project_id,
            asset_id=asset_id,
            fingerprint=fingerprint,
            duration_ms=duration_ms,
        )
    raise EdlError("Clip not found.")


def remove_clip(
    edl: dict[str, Any],
    clip_id: str,
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    clips = [c for c in working["clips"] if c["id"] != clip_id]
    if len(clips) == len(working["clips"]):
        raise EdlError("Clip not found.")
    if not clips:
        raise EdlError("EDL must contain a non-empty clips array.")
    working["clips"] = clips
    return _validate_working(
        working,
        project_id=project_id,
        asset_id=asset_id,
        fingerprint=fingerprint,
        duration_ms=duration_ms,
    )


def restore_interval(
    edl: dict[str, Any],
    *,
    source_in_ms: int,
    source_out_ms: int,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    clips = list(working["clips"])
    clips.append(
        {
            "id": new_id(),
            "sourceInMs": source_in_ms,
            "sourceOutMs": source_out_ms,
            "score": None,
            "reasonCodes": ["manual_restore"],
            "locked": False,
            "gainDb": 0.0,
        }
    )
    clips.sort(key=lambda c: (int(c["sourceInMs"]), int(c["sourceOutMs"])))
    working["clips"] = clips
    return _validate_working(
        working,
        project_id=project_id,
        asset_id=asset_id,
        fingerprint=fingerprint,
        duration_ms=duration_ms,
    )


def reorder_clips(
    edl: dict[str, Any],
    ordered_ids: list[str],
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    by_id = {c["id"]: c for c in working["clips"]}
    if set(ordered_ids) != set(by_id):
        raise EdlError("Reorder must include each clip id exactly once.")
    working["clips"] = [by_id[i] for i in ordered_ids]
    return _validate_working(
        working,
        project_id=project_id,
        asset_id=asset_id,
        fingerprint=fingerprint,
        duration_ms=duration_ms,
    )


def set_lock(
    edl: dict[str, Any],
    clip_id: str,
    locked: bool,
    *,
    project_id: str,
    asset_id: str,
    fingerprint: str,
    duration_ms: int,
) -> dict[str, Any]:
    working = copy.deepcopy(edl)
    found = False
    for clip in working["clips"]:
        if clip["id"] == clip_id:
            clip["locked"] = bool(locked)
            found = True
            break
    if not found:
        raise EdlError("Clip not found.")
    return _validate_working(
        working,
        project_id=project_id,
        asset_id=asset_id,
        fingerprint=fingerprint,
        duration_ms=duration_ms,
    )
