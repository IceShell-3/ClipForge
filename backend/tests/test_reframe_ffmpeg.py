from pathlib import Path

import pytest

from app.services.analysis.captions import ffmpeg_subtitles_filter
from app.services.edl import ASPECT_RATIO_DIMENSIONS
from app.services.ffmpeg import get_ffmpeg_info, run_safe_subprocess
from app.services.reframe.ffmpeg_crop import (
    _crop_topleft_pixels,
    build_follow_subject_vf,
    write_sendcmd_file,
)
from app.services.render import _build_ffmpeg_argv, _build_video_filter, _resolve_follow_subject_track
from app.core.config import Settings
from types import SimpleNamespace


def _sample_track(*, clip_id: str = "clip-a") -> dict:
    return {
        "version": 1,
        "clip_id": clip_id,
        "source_width": 1920,
        "source_height": 1080,
        "sample_fps": 4.0,
        "points": [
            {"t": 0.0, "cx": 0.4, "cy": 0.5, "source": "face"},
            {"t": 0.25, "cx": 0.45, "cy": 0.5, "source": "face"},
        ],
    }


def test_write_sendcmd_one_line_per_timestamp(tmp_path: Path):
    track = _sample_track()
    cmd_path = tmp_path / "clip-a.cmd"
    out_w, out_h = ASPECT_RATIO_DIMENSIONS["9:16"]
    write_sendcmd_file(cmd_path, track=track, out_w=out_w, out_h=out_h)
    lines = [ln for ln in cmd_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 2
    for line in lines:
        assert " crop x " in line
        assert " crop y " in line
        assert " crop x " in line.split(";")[0]
        assert any(" crop y " in part for part in line.split(";"))


def test_build_follow_subject_vf_seeds_crop_from_earliest_t(tmp_path: Path):
    track = {
        **_sample_track(),
        "points": [
            {"t": 0.5, "cx": 0.9, "cy": 0.9, "source": "face"},
            {"t": 0.0, "cx": 0.4, "cy": 0.5, "source": "face"},
        ],
    }
    _, spec = build_follow_subject_vf(
        track=track,
        aspect_ratio="9:16",
        caption_ass=None,
        reframe_dir=tmp_path,
        clip_id="clip-a",
    )
    out_w, out_h = ASPECT_RATIO_DIMENSIONS["9:16"]
    x0, y0 = _crop_topleft_pixels(
        0.4,
        0.5,
        src_w=1920,
        src_h=1080,
        out_w=out_w,
        out_h=out_h,
    )
    assert f"crop={out_w}:{out_h}:{x0}:{y0}" in spec


def test_follow_subject_with_caption_ass_appends_subtitles(tmp_path: Path):
    track = _sample_track()
    ass = tmp_path / "clip-a.ass"
    ass.write_text("dummy", encoding="utf-8")
    _, spec = build_follow_subject_vf(
        track=track,
        aspect_ratio="9:16",
        caption_ass=ass,
        reframe_dir=tmp_path,
        clip_id="clip-a",
    )
    assert ffmpeg_subtitles_filter(ass) in spec


@pytest.mark.skipif(not get_ffmpeg_info().available, reason="ffmpeg not on PATH")
def test_follow_subject_vf_smoke_init(tmp_path: Path):
    track = _sample_track()
    _, spec = build_follow_subject_vf(
        track=track,
        aspect_ratio="9:16",
        caption_ass=None,
        reframe_dir=tmp_path,
        clip_id="clip-a",
    )
    ffmpeg = get_ffmpeg_info()
    proc = run_safe_subprocess(
        [
            ffmpeg.path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1920x1080:rate=30:duration=0.1",
            "-vf",
            spec,
            "-frames:v",
            "1",
            "-f",
            "null",
            str(tmp_path / "smoke.out"),
        ],
        timeout_seconds=30.0,
    )
    assert proc.returncode == 0


def test_build_follow_subject_vf_writes_sendcmd_and_crop_dims(tmp_path: Path):
    track = _sample_track()
    flag, spec = build_follow_subject_vf(
        track=track,
        aspect_ratio="9:16",
        caption_ass=None,
        reframe_dir=tmp_path,
        clip_id="clip-a",
    )
    out_w, out_h = ASPECT_RATIO_DIMENSIONS["9:16"]
    cmd_path = tmp_path / "clip-a.cmd"
    assert cmd_path.is_file()
    cmd_text = cmd_path.read_text(encoding="utf-8")
    assert "crop" in cmd_text.lower()
    assert flag == "-vf"
    assert f"crop={out_w}:{out_h}" in spec
    assert "sendcmd=" in spec
    assert "clip-a.cmd" in spec.replace("\\", "/")


def test_build_ffmpeg_argv_follow_subject_with_track(tmp_path: Path):
    track = _sample_track()
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0.0,
        duration=3.0,
        aspect_ratio="9:16",
        reframe_mode="follow_subject",
        encoder="libx264",
        has_audio=False,
        caption_ass=None,
        follow_track=track,
        reframe_dir=tmp_path,
        follow_clip_id="clip-a",
    )
    joined = " ".join(argv)
    assert "sendcmd=" in joined
    assert "crop=1080:1920" in joined


def test_follow_subject_without_track_matches_center_crop():
    flag_a, spec_a = _build_video_filter("9:16", "center_crop")
    flag_b, spec_b = _build_video_filter("9:16", "follow_subject", follow_track=None)
    assert (flag_a, spec_a) == (flag_b, spec_b)


def test_follow_subject_missing_track_file_matches_center_crop(tmp_path: Path):
    flag_a, spec_a = _build_video_filter("9:16", "center_crop")
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0.0,
        duration=1.0,
        aspect_ratio="9:16",
        reframe_mode="follow_subject",
        encoder="libx264",
        has_audio=False,
        follow_track=None,
        reframe_dir=tmp_path,
    )
    vf_idx = argv.index("-vf")
    assert argv[vf_idx + 1] == spec_a
    assert flag_a == "-vf"


def test_resolve_follow_subject_rejects_track_outside_reframe_dir(tmp_path: Path):
    cfg = Settings(data_dir=str(tmp_path / "data"))
    cfg.ensure_directories()
    outside = tmp_path / "evil.json"
    outside.write_text('{"points":[{"t":0,"cx":0.5,"cy":0.5}]}', encoding="utf-8")
    clip = SimpleNamespace(
        id="clip-a",
        reframe_track_status="ready",
        reframe_track_path=str(outside),
    )
    assert _resolve_follow_subject_track(clip, cfg) is None


def test_build_follow_subject_vf_ignores_hostile_track_clip_id(tmp_path: Path):
    track = _sample_track(clip_id="../../escape")
    build_follow_subject_vf(
        track=track,
        aspect_ratio="9:16",
        caption_ass=None,
        reframe_dir=tmp_path,
        clip_id="safe-clip",
    )
    assert (tmp_path / "safe-clip.cmd").is_file()
    assert not (tmp_path.parent / "escape.cmd").exists()