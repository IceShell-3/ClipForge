from __future__ import annotations

import time
from pathlib import Path

import pytest

from app.services.ffmpeg import get_ffmpeg_info, run_safe_subprocess
from app.services.reframe.track import SAMPLE_FPS, write_track_file


@pytest.fixture()
def source_video_path(tmp_path: Path) -> Path:
    ffmpeg = get_ffmpeg_info()
    assert ffmpeg.available and ffmpeg.path
    out = tmp_path / "sample.mp4"
    proc = run_safe_subprocess(
        [
            ffmpeg.path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=30:duration=4",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=4",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(out),
        ],
        timeout_seconds=30.0,
    )
    assert proc.returncode == 0, proc.stderr
    return out


def _import_media(client, path: Path) -> str:
    res = client.post("/api/media/import", json={"path": str(path)})
    assert res.status_code == 200, res.text
    return res.json()["asset"]["id"]


def _project_with_clip(client, asset_id: str, *, reframe_mode: str = "center_crop") -> tuple[str, str]:
    proj = client.post(
        "/api/projects",
        json={"name": "Reframe test", "source_asset_id": asset_id},
    )
    assert proj.status_code == 201, proj.text
    project_id = proj.json()["id"]
    clip = client.post(
        f"/api/projects/{project_id}/clips",
        json={
            "title": "Clip",
            "start_time": 0.0,
            "end_time": 2.0,
            "reframe_mode": reframe_mode,
        },
    )
    assert clip.status_code == 201, clip.text
    return project_id, clip.json()["id"]


def _poll_clip(client, project_id: str, clip_id: str, want: str, timeout_s: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        res = client.get(f"/api/projects/{project_id}/clips")
        assert res.status_code == 200
        for item in res.json():
            if item["id"] == clip_id:
                if item["reframe_track_status"] == want:
                    return item
                if item["reframe_track_status"] == "failed" and want != "failed":
                    pytest.fail(f"track failed unexpectedly: {item}")
        time.sleep(0.05)
    raise AssertionError(f"clip {clip_id} did not reach reframe_track_status={want}")


@pytest.fixture()
def fake_track_builder(monkeypatch: pytest.MonkeyPatch):
    def _install(test_settings):
        def _build(*, clip, asset, settings, ffmpeg_path: str):
            del asset, ffmpeg_path
            points = [
                {"t": i / SAMPLE_FPS, "cx": 0.5, "cy": 0.5, "source": "face"} for i in range(4)
            ]
            path = settings.reframe_dir / f"{clip.id}.json"
            write_track_file(
                path,
                clip_id=clip.id,
                src_w=160,
                src_h=90,
                sample_fps=SAMPLE_FPS,
                points=points,
            )
            return path, True

        monkeypatch.setattr("app.services.reframe.queue.build_track_for_clip", _build)
        return _build

    return _install


def test_invalid_reframe_mode_rejected(client, tmp_path: Path, source_video_path: Path):
    asset_id = _import_media(client, source_video_path)
    proj = client.post("/api/projects", json={"name": "P", "source_asset_id": asset_id})
    project_id = proj.json()["id"]
    bad = client.post(
        f"/api/projects/{project_id}/clips",
        json={"title": "X", "start_time": 0.0, "end_time": 1.0, "reframe_mode": "magic_pan"},
    )
    assert bad.status_code == 422


def test_follow_subject_enqueues_and_completes(
    client, test_settings, source_video_path: Path, fake_track_builder
):
    fake_track_builder(test_settings)
    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="follow_subject")

    created = client.get(f"/api/projects/{project_id}/clips").json()
    clip = next(c for c in created if c["id"] == clip_id)
    assert clip["reframe_mode"] == "follow_subject"
    assert clip["reframe_track_status"] in ("queued", "running", "ready")

    done = _poll_clip(client, project_id, clip_id, "ready")
    assert done["reframe_track_path"]
    assert Path(done["reframe_track_path"]).is_file()


def test_switching_away_from_follow_subject_cancels_queue(
    client, test_settings, source_video_path: Path, fake_track_builder
):
    fake_track_builder(test_settings)
    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="follow_subject")

    patch = client.patch(f"/api/clips/{clip_id}", json={"reframe_mode": "center_crop"})
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["reframe_mode"] == "center_crop"
    assert body["reframe_track_status"] == "none"
    assert body["reframe_track_path"] is None


def test_switching_away_after_ready_clears_status_and_path(
    client, test_settings, source_video_path: Path, fake_track_builder
):
    fake_track_builder(test_settings)
    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="follow_subject")
    done = _poll_clip(client, project_id, clip_id, "ready")
    track_file = Path(done["reframe_track_path"])
    assert track_file.is_file()

    patch = client.patch(f"/api/clips/{clip_id}", json={"reframe_mode": "center_crop"})
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["reframe_track_status"] == "none"
    assert body["reframe_track_path"] is None
    assert not track_file.is_file()


def test_recover_interrupted_marks_running_failed(client, source_video_path: Path):
    from app.db.base import get_session_factory
    from app.db.models import Clip

    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="follow_subject")
    factory = get_session_factory()
    with factory() as db:
        clip = db.get(Clip, clip_id)
        assert clip is not None
        clip.reframe_track_status = "running"
        db.commit()

    client.app.state.reframe_queue.recover_interrupted()

    with factory() as db:
        clip = db.get(Clip, clip_id)
        assert clip is not None
        assert clip.reframe_track_status == "failed"


def test_title_only_patch_does_not_reenqueue_track(
    client, test_settings, source_video_path: Path, fake_track_builder
):
    fake_track_builder(test_settings)
    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="follow_subject")
    done = _poll_clip(client, project_id, clip_id, "ready")
    track_path = done["reframe_track_path"]

    patch = client.patch(f"/api/clips/{clip_id}", json={"title": "Renamed only"})
    assert patch.status_code == 200, patch.text
    body = patch.json()
    assert body["title"] == "Renamed only"
    assert body["reframe_track_status"] == "ready"
    assert body["reframe_track_path"] == track_path


def test_patch_to_follow_subject_validates_mode(client, source_video_path: Path, tmp_path: Path):
    asset_id = _import_media(client, source_video_path)
    project_id, clip_id = _project_with_clip(client, asset_id, reframe_mode="center_crop")
    bad = client.patch(f"/api/clips/{clip_id}", json={"reframe_mode": "not_a_mode"})
    assert bad.status_code == 400
