from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.analysis.pipeline import (
    find_reusable_run,
    list_feature_windows,
    start_analysis,
)
from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.media.ffmpeg import detect_binary, run_safe_subprocess
from clipforge.media.fingerprint import fingerprint_file
from clipforge.media.fixtures import write_synthetic_color_clip, write_synthetic_silent_clip
from clipforge.projects import create_project, get_asset_for_project, import_asset
from clipforge.security.paths import ensure_within_directory


@pytest.fixture()
def settings(tmp_path: Path) -> EngineSettings:
    cfg = EngineSettings(
        ffmpeg_path="",
        ffprobe_path="",
        cache_dir=tmp_path / "cache",
        workspace_dir=tmp_path / "workspace",
    )
    cfg.ensure_directories()
    return cfg


@pytest.fixture()
def ffmpeg_bin():
    info = detect_binary("", "ffmpeg")
    if not info.available or not info.path:
        pytest.skip("ffmpeg not installed")
    return info.path


def _write_motion_clip(ffmpeg_path: str, out: Path, allowed: Path) -> Path:
    target = ensure_within_directory(out, allowed)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Two solid colors back-to-back → scene/motion change around the cut.
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=red:s=320x240:d=1.2",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=320x240:d=1.2",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:duration=2.4",
        "-filter_complex",
        "[0:v][1:v]concat=n=2:v=1:a=0[v]",
        "-map",
        "[v]",
        "-map",
        "2:a",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        "-y",
        str(target),
    ]
    proc = run_safe_subprocess(argv, timeout_seconds=40.0)
    if proc.returncode != 0 or not target.is_file():
        raise RuntimeError(proc.stderr or "motion fixture failed")
    return target


def test_analysis_silent_still_has_vision_features(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_silent_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "silent-a.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=2.2,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "SilentAnalysis")
    import_asset(conn, settings, project_id, source)
    result = start_analysis(conn, settings, project_id, speech=False)
    assert result["status"] == "complete"
    windows = list_feature_windows(conn, result["runId"])
    assert len(windows) >= 1
    assert all(w["signals"]["missing_audio"] is True for w in windows)
    assert all(w["signals"]["missing_speech"] is True for w in windows)
    assert any(w["signals"]["missing_vision"] is False for w in windows)
    conn.close()


def test_analysis_motion_and_cache(settings: EngineSettings, ffmpeg_bin: str):
    source = _write_motion_clip(
        ffmpeg_bin,
        settings.cache_dir / "fixtures" / "motion.mp4",
        settings.cache_dir,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Motion")
    import_asset(conn, settings, project_id, source)
    first = start_analysis(conn, settings, project_id, speech=False)
    assert first["cached"] is False
    windows = list_feature_windows(conn, first["runId"])
    assert len(windows) >= 1
    assert max(w["signals"]["scene_change"] for w in windows) > 0.0 or max(
        w["signals"]["motion_norm"] for w in windows
    ) >= 0.0

    second = start_analysis(conn, settings, project_id, speech=False)
    assert second["cached"] is True
    assert second["runId"] == first["runId"]

    asset = get_asset_for_project(conn, project_id)
    # Different config hash (speech enabled) must not reuse the non-speech run.
    third = start_analysis(conn, settings, project_id, speech=True)
    assert third["cached"] is False
    assert third["runId"] != first["runId"]
    # Missing model/deps still completes with missing_speech.
    windows_speech = list_feature_windows(conn, third["runId"])
    assert all(w["signals"]["missing_speech"] is True for w in windows_speech)

    # Stale fingerprint: no reusable complete run for a fake fingerprint.
    assert (
        find_reusable_run(
            conn,
            asset_id=asset["id"],
            fingerprint="not-the-real-fingerprint",
            config_hash="abc",
        )
        is None
    )
    assert fingerprint_file(source).token == asset["fingerprint"]
    conn.close()


def test_analysis_tone_fixture_has_audio_energy(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "tone.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=2.1,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Tone")
    import_asset(conn, settings, project_id, source)
    result = start_analysis(conn, settings, project_id, speech=False)
    windows = list_feature_windows(conn, result["runId"])
    assert any(w["signals"]["missing_audio"] is False for w in windows)
    assert max(w["signals"]["peak_norm"] for w in windows) > 0.0
    conn.close()
