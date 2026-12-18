from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.security.paths import PathSecurityError, ensure_within_directory


def test_ensure_within_directory_accepts_child(tmp_path: Path):
    child = tmp_path / "a" / "b.mp4"
    child.parent.mkdir()
    child.write_bytes(b"x")
    assert ensure_within_directory(child, tmp_path) == child.resolve()


def test_ensure_within_directory_rejects_escape(tmp_path: Path):
    outside = tmp_path.parent / "escape.mp4"
    with pytest.raises(PathSecurityError):
        ensure_within_directory(outside, tmp_path)
