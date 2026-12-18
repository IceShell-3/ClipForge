from __future__ import annotations

import os
from pathlib import Path

import pytest

from clipforge.security.paths import (
    PathSecurityError,
    ensure_local_filesystem_path,
    ensure_within_directory,
    reject_symlink_chain,
)


def test_ensure_within_directory_accepts_child(tmp_path: Path):
    child = tmp_path / "a" / "b.mp4"
    child.parent.mkdir()
    child.write_bytes(b"x")
    assert ensure_within_directory(child, tmp_path) == child.resolve()


def test_ensure_within_directory_rejects_escape(tmp_path: Path):
    outside = tmp_path.parent / "escape.mp4"
    with pytest.raises(PathSecurityError):
        ensure_within_directory(outside, tmp_path)


def test_network_url_rejected():
    with pytest.raises(PathSecurityError, match="Network"):
        ensure_local_filesystem_path("https://evil.example/a.mp4")


def test_symlink_rejected(tmp_path: Path):
    target = tmp_path / "real.mp4"
    target.write_bytes(b"data")
    link = tmp_path / "link.mp4"
    try:
        os.symlink(target, link)
    except OSError:
        pytest.skip("symlink creation not permitted on this Windows account")
    with pytest.raises(PathSecurityError, match="Symlink"):
        reject_symlink_chain(link)
