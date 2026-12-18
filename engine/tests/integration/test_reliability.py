from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fingerprint import fingerprint_file
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.media.render import RenderError, render_revision
from clipforge.projects import commit_edl, create_project, get_asset_for_project, import_asset
from clipforge.worker import WorkerSession


@pytest.fixture()
def settings(tmp_path: Path) -> EngineSettings:
    s = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    s.ensure_directories()
    return s


@pytest.fixture()
def ffmpeg_bin() -> str:
    det = detect_binary("", "ffmpeg")
    if not det.available or not det.path:
        pytest.skip("ffmpeg missing")
    return det.path


def _commit_short(conn, settings, project_id, asset_id, source: Path):
    asset = get_asset_for_project(conn, project_id)
    edl = {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset_id,
        "sourceFingerprint": asset["fingerprint"],
        "clips": [
            {
                "id": "c1",
                "sourceInMs": 0,
                "sourceOutMs": 800,
                "score": None,
                "reasonCodes": ["manual_restore"],
            },
        ],
        "output": {"width": 320, "height": 240, "fps": 30},
    }
    return commit_edl(conn, project_id, edl, "reliability")


def test_cancel_does_not_overwrite_existing_export(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "rel-src.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=2.0,
    )
    before = fingerprint_file(source)
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Rel")
    asset_id = import_asset(conn, settings, project_id, source)
    revision = _commit_short(conn, settings, project_id, asset_id, source)

    out = settings.workspace_dir / "exports" / "kept.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(b"EXISTING-EXPORT")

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
            overwrite=True,
            should_cancel=should_cancel,
        )
    assert exc.value.code == "CANCELLED"
    # Cancel must not leave a corrupted final file replacing the prior bytes when
    # atomic replace never ran — existing content preserved or removed partial only.
    assert out.read_bytes() == b"EXISTING-EXPORT"
    assert fingerprint_file(source).token == before.token
    conn.close()


def test_overwrite_false_preserves_existing(settings: EngineSettings, ffmpeg_bin: str):
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg_bin,
        output_path=settings.cache_dir / "fixtures" / "ov.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=1.0,
    )
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Ov")
    asset_id = import_asset(conn, settings, project_id, source)
    revision = _commit_short(conn, settings, project_id, asset_id, source)
    out = settings.workspace_dir / "exports" / "no-ov.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(b"SAFE")
    with pytest.raises(RenderError) as exc:
        render_revision(conn, settings, project_id, revision, "1080p30", out, overwrite=False)
    assert exc.value.code == "ACCESS_DENIED"
    assert out.read_bytes() == b"SAFE"
    conn.close()


def test_worker_marks_interrupted_on_start(settings: EngineSettings):
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Crash")
    from clipforge.projects import create_job, get_job

    job_id = create_job(conn, project_id=project_id, job_type="analyze", input_obj={})
    conn.execute("UPDATE jobs SET status = 'running' WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()

    session = WorkerSession(settings)
    row = get_job(session.conn, job_id)
    assert row["status"] == "interrupted"
    session.close()
