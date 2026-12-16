from __future__ import annotations

import time
from pathlib import Path
import pytest

from app.db.base import get_session_factory
from app.db.models import RenderJob
from app.services.ffmpeg import get_ffmpeg_info, probe_media_file, run_safe_subprocess


@pytest.fixture()
def source_video_path(tmp_path: Path) -> Path:
    ffmpeg = get_ffmpeg_info()
    assert ffmpeg.available and ffmpeg.path
    out = tmp_path / "podcast_interview_16x9.mp4"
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
            "testsrc2=size=1280x720:rate=30:duration=6",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=523:sample_rate=48000:duration=6",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(out),
        ],
        timeout_seconds=30.0,
    )
    assert proc.returncode == 0, proc.stderr
    return out


def _wait_for_render(client, job_id: str, timeout_s: float = 45.0) -> dict:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        res = client.get(f"/api/renders/{job_id}")
        assert res.status_code == 200
        job = res.json()
        if job["status"] in ("completed", "failed", "cancelled"):
            return job
        time.sleep(0.25)
    raise AssertionError(f"Render job {job_id} did not finish within {timeout_s}s")


def test_project_trim_edl_vertical_export_and_dashboard(
    client, test_settings, source_video_path: Path
):
    # 1. Import media
    imp = client.post("/api/media/import", json={"path": str(source_video_path)})
    assert imp.status_code == 200
    asset_id = imp.json()["asset"]["id"]

    # 2. Create project
    proj_res = client.post(
        "/api/projects",
        json={
            "name": "Podcast Ep 12 Highlights",
            "description": "Vertical clips for TikTok",
            "editing_profile": "podcasts",
            "target_platform": "tiktok",
            "source_asset_id": asset_id,
        },
    )
    assert proj_res.status_code == 201, proj_res.text
    project_id = proj_res.json()["id"]

    # 3. Validate bad clip bounds rejected
    bad_clip = client.post(
        f"/api/projects/{project_id}/clips",
        json={"title": "Invalid", "start_time": 4.0, "end_time": 2.0},
    )
    assert bad_clip.status_code == 422

    too_long = client.post(
        f"/api/projects/{project_id}/clips",
        json={"title": "Past End", "start_time": 1.0, "end_time": 30.0},
    )
    assert too_long.status_code == 400

    # 4. Create valid 9:16 vertical clip (center_crop) and verify EDL v1
    clip_res = client.post(
        f"/api/projects/{project_id}/clips",
        json={
            "title": "Hook Segment",
            "start_time": 1.0,
            "end_time": 3.5,
            "aspect_ratio": "9:16",
            "reframe_mode": "center_crop",
        },
    )
    assert clip_res.status_code == 201, clip_res.text
    clip = clip_res.json()
    clip_id = clip["id"]
    assert clip["duration_seconds"] == 2.5
    assert clip["edl"]["schema_version"] == "1.0"
    assert clip["edl"]["video_transforms"]["target_width"] == 1080
    assert clip["edl"]["video_transforms"]["target_height"] == 1920

    # 5. Enqueue render with auto encoder (NVENC on RTX 4070 Ti SUPER or CPU fallback)
    render_res = client.post("/api/renders", json={"clip_id": clip_id, "encoder": "auto"})
    assert render_res.status_code == 202, render_res.text
    job_id = render_res.json()["id"]

    final_job = _wait_for_render(client, job_id)
    assert final_job["status"] == "completed", f"Render failed: {final_job}"
    assert final_job["progress_pct"] == 100.0
    assert final_job["encoder_used"] in ("h264_nvenc", "h264_amf", "h264_qsv", "libx264")
    assert final_job["has_output"] is True

    # 6. Probe exported MP4 with real FFprobe to guarantee 1080x1920 vertical format & audio
    exported_file = Path(final_job["output_path"])
    assert exported_file.is_file()
    probe = probe_media_file(exported_file, test_settings)
    v_stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a_stream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    assert int(v_stream["width"]) == 1080
    assert int(v_stream["height"]) == 1920
    out_dur = float(probe["format"]["duration"])
    assert 2.1 <= out_dur <= 2.9, f"Unexpected exported duration: {out_dur}"
    assert a_stream["codec_name"] == "aac"

    # 7. Verify render logs and download endpoint
    logs_res = client.get(f"/api/renders/{job_id}/logs")
    assert logs_res.status_code == 200
    assert "Attempt with encoder=" in logs_res.json()["logs"]

    dl_res = client.get(final_job["download_url"])
    assert dl_res.status_code == 200
    disposition = dl_res.headers["content-disposition"]
    assert disposition.lower().startswith("inline")
    assert "filename=" in disposition.lower()
    assert dl_res.headers["content-type"] == "video/mp4"
    assert len(dl_res.content) > 1024

    # 8. Also test blur_pad mode with explicit libx264 fallback
    blur_clip = client.post(
        f"/api/projects/{project_id}/clips",
        json={
            "title": "Blur Pad Segment",
            "start_time": 0.5,
            "end_time": 2.5,
            "aspect_ratio": "9:16",
            "reframe_mode": "blur_pad",
        },
    ).json()
    blur_job = client.post(
        "/api/renders", json={"clip_id": blur_clip["id"], "encoder": "libx264"}
    ).json()
    blur_done = _wait_for_render(client, blur_job["id"])
    assert blur_done["status"] == "completed", blur_done
    assert blur_done["encoder_used"] == "libx264"

    # 9. Verify Dashboard reports strictly real persisted metrics
    dash = client.get("/api/dashboard").json()
    assert dash["metrics"]["total_projects"] == 1
    assert dash["metrics"]["total_media_assets"] == 1
    assert dash["metrics"]["generated_clips"] == 2
    assert dash["metrics"]["completed_renders"] == 2
    assert set(dash["metrics"]) == {
        "total_projects",
        "total_media_assets",
        "generated_clips",
        "approved_clips",
        "rejected_clips",
        "processing_jobs",
        "completed_renders",
    }
    assert dash["storage"]["exports_bytes"] > 0
    assert len(dash["recent_activity"]) >= 4


def test_render_queue_restart_recovery(client, source_video_path: Path):
    imp = client.post("/api/media/import", json={"path": str(source_video_path)}).json()
    proj = client.post(
        "/api/projects",
        json={"name": "Recovery Test", "source_asset_id": imp["asset"]["id"]},
    ).json()
    clip = client.post(
        f"/api/projects/{proj['id']}/clips",
        json={"title": "Interrupted Clip", "start_time": 0.0, "end_time": 2.0},
    ).json()

    # Simulate an interrupted 'running' job left in DB before crash/restart
    with get_session_factory()() as db:
        stale = RenderJob(
            project_id=proj["id"],
            clip_id=clip["id"],
            status="running",
            progress_pct=42.0,
            encoder_requested="libx264",
            edl_version=1,
            edl_snapshot_json={},
        )
        db.add(stale)
        db.commit()
        stale_id = stale.id

    summary = client.app.state.render_queue.recover_interrupted_jobs()
    assert summary["interrupted_marked_failed"] == 1

    recovered = client.get(f"/api/renders/{stale_id}").json()
    assert recovered["status"] == "failed"
    assert "restart" in (recovered["error_message"] or "").lower()

    # Retry creates a new job and completes cleanly
    retried = client.post(f"/api/renders/{stale_id}/retry")
    assert retried.status_code == 202
    done = _wait_for_render(client, retried.json()["id"])
    assert done["status"] == "completed"
