from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.analysis.pipeline import start_analysis
from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.editing.draft import create_draft
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fingerprint import fingerprint_file
from clipforge.projects import (
    activate_revision,
    create_project,
    export_edl_json,
    get_edl,
    import_asset,
)
from tests.integration.test_analysis import _write_motion_clip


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


def test_draft_round_trip_and_activate(settings: EngineSettings, ffmpeg_bin: str):
    source = _write_motion_clip(
        ffmpeg_bin,
        settings.cache_dir / "fixtures" / "draft-src.mp4",
        settings.cache_dir,
    )
    before = fingerprint_file(source)
    conn = connect(settings.db_path)
    migrate(conn)
    project_id = create_project(conn, "Draft")
    import_asset(conn, settings, project_id, source)
    analysis = start_analysis(conn, settings, project_id, speech=False)
    draft = create_draft(
        conn,
        project_id,
        run_id=analysis["runId"],
        preset="balanced_short",
        target_min_ms=500,
        target_max_ms=8000,
    )
    assert draft["revision"] >= 1
    assert draft["clipCount"] >= 1
    edl = get_edl(conn, project_id, draft["revision"])
    assert edl["schemaVersion"] == 1
    assert edl["analysisRunId"] == analysis["runId"]
    for clip in edl["clips"]:
        assert 0 <= clip["sourceInMs"] < clip["sourceOutMs"] <= 10_000

    exported = export_edl_json(
        conn, project_id, draft["revision"], settings.workspace_dir / "edl.json"
    )
    assert exported.is_file()

    # Create a second revision via activate staying on same (undo no-op) then ensure source intact.
    activate_revision(conn, project_id, draft["revision"], expected_active_revision=draft["revision"])
    assert fingerprint_file(source).token == before.token
    conn.close()
