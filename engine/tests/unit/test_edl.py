from __future__ import annotations

import pytest

from clipforge.editing.edl import EdlError, validate_edl


def _base(**overrides):
    data = {
        "schemaVersion": 1,
        "projectId": "p1",
        "assetId": "a1",
        "sourceFingerprint": "fp",
        "clips": [
            {
                "id": "c1",
                "sourceInMs": 0,
                "sourceOutMs": 500,
                "score": None,
                "reasonCodes": ["manual_restore"],
            },
            {
                "id": "c2",
                "sourceInMs": 800,
                "sourceOutMs": 1200,
                "score": 0.5,
                "reasonCodes": ["manual_restore"],
            },
        ],
        "output": {"width": 1920, "height": 1080, "fps": 30},
    }
    data.update(overrides)
    return data


def test_validate_edl_accepts_two_clips():
    edl = validate_edl(_base(), project_id="p1", asset_id="a1", fingerprint="fp", duration_ms=2000)
    assert len(edl["clips"]) == 2


def test_validate_edl_rejects_overlap():
    data = _base()
    data["clips"][1]["sourceInMs"] = 400
    with pytest.raises(EdlError, match="Overlap"):
        validate_edl(data, project_id="p1", asset_id="a1", fingerprint="fp", duration_ms=2000)


def test_validate_edl_rejects_out_of_range():
    data = _base()
    data["clips"][1]["sourceOutMs"] = 5000
    with pytest.raises(EdlError, match="exceeds"):
        validate_edl(data, project_id="p1", asset_id="a1", fingerprint="fp", duration_ms=2000)


def test_validate_edl_rejects_wrong_version():
    with pytest.raises(EdlError, match="schemaVersion"):
        validate_edl(_base(schemaVersion=2), project_id="p1", asset_id="a1", fingerprint="fp", duration_ms=2000)
