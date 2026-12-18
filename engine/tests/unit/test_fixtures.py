from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.security.paths import PathSecurityError


def test_write_synthetic_color_clip(tmp_path: Path):
    ffmpeg = detect_binary("", "ffmpeg")
    if not ffmpeg.available or not ffmpeg.path:
        pytest.skip("ffmpeg not installed on this host")
    settings = EngineSettings(cache_dir=tmp_path / "cache")
    settings.ensure_directories()
    out = settings.cache_dir / "fixtures" / "sample.mp4"
    path = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg.path,
        output_path=out,
        allowed_root=settings.cache_dir,
        duration_seconds=0.5,
    )
    assert path.is_file()
    assert path.stat().st_size > 0


def test_fixture_rejects_path_escape(tmp_path: Path):
    ffmpeg = detect_binary("", "ffmpeg")
    if not ffmpeg.available or not ffmpeg.path:
        pytest.skip("ffmpeg not installed on this host")
    with pytest.raises(PathSecurityError):
        write_synthetic_color_clip(
            ffmpeg_path=ffmpeg.path,
            output_path=tmp_path.parent / "escape.mp4",
            allowed_root=tmp_path,
        )
