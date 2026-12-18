from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.worker import ProtocolError, WorkerSession, parse_line, run_worker


def test_parse_line_rejects_huge_payload():
    huge = '{"v":1,"id":"1","method":"x","params":{"blob":"' + ("a" * 1_000_001) + '"}}'
    with pytest.raises(ProtocolError, match="size"):
        parse_line(huge)


def test_unknown_method_and_network_path(tmp_path: Path):
    settings = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    settings.ensure_directories()
    session = WorkerSession(settings)
    events: list[dict] = []
    bad = session.handle(
        {"v": 1, "id": "1", "method": "shell.exec", "params": {}},
        events.append,
    )
    assert bad["ok"] is False
    assert bad["error"]["code"] == "INVALID_INPUT"

    denied = session.handle(
        {
            "v": 1,
            "id": "2",
            "method": "grant.readFile",
            "params": {"path": "https://evil.example/a.mp4"},
        },
        events.append,
    )
    assert denied["ok"] is False
    assert denied["error"]["code"] == "ACCESS_DENIED"
    session.close()


def test_worker_doctor_and_import_roundtrip(tmp_path: Path):
    ffmpeg = detect_binary("", "ffmpeg")
    if not ffmpeg.available or not ffmpeg.path:
        pytest.skip("ffmpeg missing")
    settings = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    settings.ensure_directories()
    source = write_synthetic_color_clip(
        ffmpeg_path=ffmpeg.path,
        output_path=settings.cache_dir / "fixtures" / "w.mp4",
        allowed_root=settings.cache_dir,
        duration_seconds=1.0,
    )

    stdin = StringIO(
        "\n".join(
            [
                json.dumps({"v": 1, "id": "a", "method": "system.doctor", "params": {}}),
                json.dumps(
                    {
                        "v": 1,
                        "id": "b",
                        "method": "project.create",
                        "params": {"name": "WorkerProj"},
                    }
                ),
            ]
        )
        + "\n"
    )
    stdout = StringIO()
    assert run_worker(stdin=stdin, stdout=stdout, settings=settings) == 0
    lines = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
    assert lines[0]["ok"] is True
    assert "ffmpeg" in lines[0]["result"]
    project_id = lines[1]["result"]["projectId"]

    session = WorkerSession(settings)
    events: list[dict] = []
    grant = session.handle(
        {"v": 1, "id": "g", "method": "grant.readFile", "params": {"path": str(source)}},
        events.append,
    )
    assert grant["ok"] is True
    imported = session.handle(
        {
            "v": 1,
            "id": "i",
            "method": "asset.import",
            "params": {
                "projectId": project_id,
                "readGrantId": grant["result"]["readGrantId"],
            },
        },
        events.append,
    )
    assert imported["ok"] is True
    analyzed = session.handle(
        {
            "v": 1,
            "id": "n",
            "method": "analysis.start",
            "params": {"projectId": project_id, "speech": False},
        },
        events.append,
    )
    assert analyzed["ok"] is True
    assert analyzed["result"]["status"] == "complete"
    assert any(e.get("event") == "job.progress" for e in events)

    draft = session.handle(
        {
            "v": 1,
            "id": "d",
            "method": "draft.start",
            "params": {
                "projectId": project_id,
                "runId": analyzed["result"]["runId"],
                "preset": "balanced_short",
            },
        },
        events.append,
    )
    assert draft["ok"] is True
    revision = int(draft["result"]["revision"])
    got = session.handle(
        {"v": 1, "id": "e", "method": "edl.get", "params": {"projectId": project_id}},
        events.append,
    )
    assert got["ok"] is True
    clip0 = got["result"]["edl"]["clips"][0]
    mid = (int(clip0["sourceInMs"]) + int(clip0["sourceOutMs"])) // 2
    split = session.handle(
        {
            "v": 1,
            "id": "s",
            "method": "edl.applyOp",
            "params": {
                "projectId": project_id,
                "baseRevision": revision,
                "op": "split",
                "clipId": clip0["id"],
                "atSourceMs": mid,
            },
        },
        events.append,
    )
    assert split["ok"] is True, split
    new_rev = int(split["result"]["revision"])
    undone = session.handle(
        {
            "v": 1,
            "id": "u",
            "method": "edl.activate",
            "params": {
                "projectId": project_id,
                "targetRevision": revision,
                "expectedActiveRevision": new_rev,
            },
        },
        events.append,
    )
    assert undone["ok"] is True
    active = revision

    out = settings.cache_dir / "exports" / "p5.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    # write grant requires parent dir; file need not exist
    wgrant = session.handle(
        {
            "v": 1,
            "id": "wg",
            "method": "grant.writeFile",
            "params": {"path": str(out)},
        },
        events.append,
    )
    assert wgrant["ok"] is True
    rendered = session.handle(
        {
            "v": 1,
            "id": "x",
            "method": "render.start",
            "params": {
                "projectId": project_id,
                "revision": active,
                "preset": "1080p30",
                "saveGrantId": wgrant["result"]["writeGrantId"],
                "overwriteConfirmed": True,
            },
        },
        events.append,
    )
    assert rendered["ok"] is True, rendered
    assert out.is_file()
    session.close()
