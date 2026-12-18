from __future__ import annotations

import json
from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fingerprint import fingerprint_file
from clipforge.media.fixtures import write_synthetic_color_clip, write_synthetic_silent_clip
from clipforge.media.probe import ProbeError, assert_local_media_path
from clipforge.media.render import RenderError, render_revision
from clipforge.projects import (
    ProjectError,
    commit_edl,
    create_project,
    get_asset_for_project,
    get_job,
    import_asset,
)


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


def test_rejects_network_url():
    with pytest.raises(ProbeError, match="Network"):
        assert_local_media_path(Path("https://example.com/a.mp4"))


def test_import_preserves_source_hash(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "src.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=2.0,
    )
    before = fingerprint_file(source)
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Import")
    asset_id = import_asset(conn, settings, project_id, source)
    after = fingerprint_file(source)
    assert after.token == before.token
    asset = get_asset_for_project(conn, project_id)
    assert asset["id"] == asset_id
    assert asset["fingerprint"] == before.token
    conn.close()


def test_unicode_path_import(settings: EngineSettings, ffmpeg_bin: str):
    folder = settings.cache_dir / "fixtures" / "unicodé-路径"
    folder.mkdir(parents=True, exist_ok=True)
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=folder / "clip.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=1.0,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Unicode")
    import_asset(conn, settings, project_id, source)
    conn.close()


def test_two_cut_render_and_collision(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "long.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=3.0,
    )
    before = fingerprint_file(source)
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Render")
    asset_id = import_asset(conn, settings, project_id, source)
    asset = get_asset_for_project(conn, project_id)
    edl = {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset_id,
        "sourceFingerprint": asset["fingerprint"],
        "clips": [
            {"id": "c1", "sourceInMs": 200, "sourceOutMs": 700, "score": None, "reasonCodes": ["manual_restore"]},
            {"id": "c2", "sourceInMs": 1200, "sourceOutMs": 1800, "score": None, "reasonCodes": ["manual_restore"]},
        ],
        "output": {"width": 1280, "height": 720, "fps": 30},
    }
    revision = commit_edl(conn, project_id, edl, "two cuts")
    out = settings.workspace_dir / "exports" / "out.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    job_id = render_revision(conn, settings, project_id, revision, "1080p30", out)
    job = get_job(conn, job_id)
    assert job["status"] == "succeeded"
    assert out.is_file()
    assert fingerprint_file(source).token == before.token

    with pytest.raises(RenderError, match="already exists"):
        render_revision(conn, settings, project_id, revision, "1080p30", out, overwrite=False)

    # Overwrite path works and still leaves source untouched.
    job2 = render_revision(conn, settings, project_id, revision, "1080p30", out, overwrite=True)
    assert get_job(conn, job2)["status"] == "succeeded"
    assert fingerprint_file(source).token == before.token
    conn.close()


def test_silent_source_render(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_silent_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "silent.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=1.5,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Silent")
    asset_id = import_asset(conn, settings, project_id, source)
    asset = get_asset_for_project(conn, project_id)
    edl = {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset_id,
        "sourceFingerprint": asset["fingerprint"],
        "clips": [
            {"id": "c1", "sourceInMs": 100, "sourceOutMs": 900, "score": None, "reasonCodes": ["manual_restore"]},
        ],
        "output": {"width": 640, "height": 360, "fps": 30},
    }
    revision = commit_edl(conn, project_id, edl, "silent")
    out = settings.workspace_dir / "exports" / "silent-out.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    job_id = render_revision(conn, settings, project_id, revision, "1080p30", out)
    assert get_job(conn, job_id)["status"] == "succeeded"
    assert out.is_file()
    conn.close()


def test_cancel_during_render(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "cancel.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=2.0,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Cancel")
    asset_id = import_asset(conn, settings, project_id, source)
    asset = get_asset_for_project(conn, project_id)
    edl = {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset_id,
        "sourceFingerprint": asset["fingerprint"],
        "clips": [
            {"id": "c1", "sourceInMs": 0, "sourceOutMs": 1500, "score": None, "reasonCodes": ["manual_restore"]},
        ],
        "output": {"width": 640, "height": 360, "fps": 30},
    }
    revision = commit_edl(conn, project_id, edl, "cancel")
    out = settings.workspace_dir / "exports" / "cancelled.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    calls = {"n": 0}

    def should_cancel() -> bool:
        calls["n"] += 1
        return calls["n"] > 1

    with pytest.raises(RenderError) as exc:
        render_revision(
            conn,
            settings,
            project_id,
            revision,
            "1080p30",
            out,
            should_cancel=should_cancel,
        )
    assert exc.value.code == "CANCELLED"
    assert not out.exists()
    assert not out.with_name(out.name + ".partial.mp4").exists()
    conn.close()
