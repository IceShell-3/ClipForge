from __future__ import annotations

import pytest

from clipforge.editing.edl import EdlError, validate_edl
from clipforge.editing.ops import remove_clip, reorder_clips, restore_interval, split_clip, trim_clip
from clipforge.editing.select import Candidate, build_candidates, plan_draft
from clipforge.editing.score import score_window


def test_score_deterministic():
    signals = {
        "rms_norm": 0.8,
        "peak_norm": 0.9,
        "speech_density": 0.0,
        "voice_activity": 0.0,
        "motion_norm": 0.7,
        "scene_change": 0.2,
        "static_duration": 0.0,
        "missing_audio": False,
        "missing_vision": False,
        "missing_speech": True,
    }
    a, ra = score_window(signals)
    b, rb = score_window(signals)
    assert a == b
    assert ra == rb
    assert a > 0.4


def test_plan_draft_respects_budget_and_order():
    candidates = [
        Candidate(0, 10000, 0.9, ("audio_peak",)),
        Candidate(20000, 28000, 0.8, ("motion_peak",)),
        Candidate(40000, 52000, 0.95, ("speech_activity",)),
    ]
    clips, warning = plan_draft(
        candidates,
        target_min_ms=5000,
        target_max_ms=20000,
        preferred_ms=15000,
    )
    assert clips
    assert all(c["sourceOutMs"] > c["sourceInMs"] for c in clips)
    # chronological
    starts = [c["sourceInMs"] for c in clips]
    assert starts == sorted(starts)
    total = sum(c["sourceOutMs"] - c["sourceInMs"] for c in clips)
    assert total <= 20000
    assert warning is None or "below" in warning or "exceed" in warning


def test_build_candidates_from_windows():
    windows = []
    for i in range(0, 20000, 2000):
        high = i >= 4000 and i < 14000
        windows.append(
            {
                "start_ms": i,
                "end_ms": i + 2000,
                "signals": {
                    "rms_norm": 0.9 if high else 0.05,
                    "peak_norm": 0.9 if high else 0.05,
                    "speech_density": 0.0,
                    "voice_activity": 0.0,
                    "motion_norm": 0.8 if high else 0.01,
                    "scene_change": 0.0,
                    "static_duration": 0.0 if high else 1.5,
                    "missing_audio": False,
                    "missing_vision": False,
                    "missing_speech": True,
                },
            }
        )
    cands = build_candidates(windows, source_duration_ms=20000)
    assert cands
    assert all(c.end_ms > c.start_ms for c in cands)


def _edl():
    return {
        "schemaVersion": 1,
        "projectId": "p",
        "assetId": "a",
        "sourceFingerprint": "fp",
        "clips": [
            {
                "id": "c1",
                "sourceInMs": 0,
                "sourceOutMs": 5000,
                "score": 0.5,
                "reasonCodes": ["manual_restore"],
                "locked": False,
                "gainDb": 0,
            },
            {
                "id": "c2",
                "sourceInMs": 8000,
                "sourceOutMs": 12000,
                "score": 0.4,
                "reasonCodes": ["manual_restore"],
                "locked": False,
                "gainDb": 0,
            },
        ],
        "output": {"width": 1920, "height": 1080, "fps": 30},
    }


def test_split_trim_remove_restore_reorder():
    kwargs = dict(project_id="p", asset_id="a", fingerprint="fp", duration_ms=20000)
    split = split_clip(_edl(), "c1", 2000, **kwargs)
    assert len(split["clips"]) == 3
    trimmed = trim_clip(split, split["clips"][0]["id"], source_in_ms=0, source_out_ms=1500, **kwargs)
    assert trimmed["clips"][0]["sourceOutMs"] == 1500
    removed = remove_clip(trimmed, trimmed["clips"][-1]["id"], **kwargs)
    assert len(removed["clips"]) == 2
    restored = restore_interval(removed, source_in_ms=15000, source_out_ms=17000, **kwargs)
    assert any(c["sourceInMs"] == 15000 for c in restored["clips"])
    ids = [c["id"] for c in restored["clips"]]
    reordered = reorder_clips(restored, list(reversed(ids)), **kwargs)
    assert [c["id"] for c in reordered["clips"]] == list(reversed(ids))
    validate_edl(reordered, project_id="p", asset_id="a", fingerprint="fp", duration_ms=20000)


def test_overlap_restore_rejected():
    kwargs = dict(project_id="p", asset_id="a", fingerprint="fp", duration_ms=20000)
    with pytest.raises(EdlError):
        restore_interval(_edl(), source_in_ms=1000, source_out_ms=3000, **kwargs)
