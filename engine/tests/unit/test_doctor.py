from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.doctor import run_doctor
from clipforge.media import ffmpeg as ffmpeg_mod
import clipforge.doctor as doctor_mod


def test_doctor_reports_missing_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings = EngineSettings(ffmpeg_path="", ffprobe_path="", cache_dir=tmp_path / "cache")

    def fake_detect(explicit_path: str, binary_name: str):
        return ffmpeg_mod.BinaryInfo(available=False, path=None, version=None)

    monkeypatch.setattr(doctor_mod, "detect_binary", fake_detect)

    report = run_doctor(settings)
    assert report["ok"] is False
    assert report["ffmpeg"]["available"] is False
    assert report["network_required_for_doctor"] is False
    assert any(w.startswith("TOOL_MISSING: ffmpeg") for w in report["warnings"])


def test_doctor_detects_installed_ffmpeg_when_present(tmp_path: Path):
    settings = EngineSettings(ffmpeg_path="", ffprobe_path="", cache_dir=tmp_path / "cache")
    report = run_doctor(settings)
    if not report["ffmpeg"]["available"]:
        pytest.skip("ffmpeg not installed on this host")
    assert report["ffprobe"]["available"] is True
    assert report["tiny_encode"]["ok"] is True
    assert report["tiny_encode"]["encoder"] in {
        "h264_nvenc",
        "h264_amf",
        "h264_qsv",
        "libx264",
    }
    assert report["network_required_for_doctor"] is False
