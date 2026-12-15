import json
from pathlib import Path

import numpy as np
import pytest

from app.core.config import Settings
from app.services.reframe import track as track_mod
from app.services.reframe.track import (
    MIN_USABLE_RATIO,
    build_track_points,
    load_track_file,
    write_track_file,
)

_FRAME = np.zeros((90, 160, 3), dtype=np.uint8)
_SRC_W, SRC_H = 1920, 1080
_OUT_W, OUT_H = 1080, 1920


def test_build_track_ok_false_when_mostly_center_fallback(monkeypatch):
    monkeypatch.setattr(track_mod, "pick_sample_center", lambda f, p: (0.5, 0.5, "center"))
    points, ok = build_track_points(
        [_FRAME] * 10,
        sample_fps=4.0,
        src_w=_SRC_W,
        src_h=SRC_H,
        out_w=_OUT_W,
        out_h=OUT_H,
    )
    assert len(points) == 10
    assert ok is False


def test_build_track_ok_true_when_enough_face_samples(monkeypatch):
    calls = {"n": 0}

    def fake_pick(frame, prev):
        calls["n"] += 1
        if calls["n"] <= 4:
            return (0.3, 0.4, "face")
        return (0.5, 0.5, "center")

    monkeypatch.setattr(track_mod, "pick_sample_center", fake_pick)
    points, ok = build_track_points(
        [_FRAME] * 10,
        sample_fps=4.0,
        src_w=_SRC_W,
        src_h=SRC_H,
        out_w=_OUT_W,
        out_h=OUT_H,
    )
    usable = sum(1 for p in points if p["source"] in ("face", "motion"))
    assert usable / len(points) >= MIN_USABLE_RATIO
    assert ok is True
    assert points[0]["t"] == 0.0
    assert points[1]["t"] == pytest.approx(0.25)


def test_track_json_round_trip(tmp_path: Path):
    path = tmp_path / "clip-1.json"
    points = [{"t": 0.0, "cx": 0.5, "cy": 0.42, "source": "face"}]
    write_track_file(
        path,
        clip_id="clip-1",
        src_w=1920,
        src_h=1080,
        sample_fps=4.0,
        points=points,
    )
    data = load_track_file(path)
    assert data["version"] == 1
    assert data["clip_id"] == "clip-1"
    assert data["source_width"] == 1920
    assert data["source_height"] == 1080
    assert data["sample_fps"] == 4.0
    assert data["points"] == points
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw == data


def test_sample_clip_frames_uses_downscaled_vf(monkeypatch, tmp_path: Path):
    source = tmp_path / "in.mp4"
    source.write_bytes(b"\x00")
    captured: dict = {}

    class _Reader:
        def read(self, _n: int) -> bytes:
            return b""

    class _FakeProc:
        returncode = 0
        stdout = _Reader()
        stderr = None

        def wait(self, timeout: float | None = None) -> int:
            return 0

        def kill(self) -> None:
            pass

    def _popen(cmd, **kwargs):
        captured["cmd"] = cmd
        return _FakeProc()

    monkeypatch.setattr(track_mod.subprocess, "Popen", _popen)
    frames = track_mod.sample_clip_frames(
        source, 0.0, 2.0, "ffmpeg", width=3840, height=2160, sample_fps=4.0
    )
    assert frames == []
    vf = captured["cmd"][captured["cmd"].index("-vf") + 1]
    assert "scale=640:" in vf


def test_settings_reframe_dir(tmp_path: Path):
    cfg = Settings(data_dir=str(tmp_path / "data"))
    cfg.ensure_directories()
    assert cfg.reframe_dir == cfg.data_path / "reframe"
    assert cfg.reframe_dir.is_dir()