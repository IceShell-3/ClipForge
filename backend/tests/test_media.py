from __future__ import annotations

from pathlib import Path
import pytest

from app.services.ffmpeg import get_ffmpeg_info, run_safe_subprocess


@pytest.fixture()
def sample_video_path(tmp_path: Path) -> Path:
    """Generate a real 6-second 1280x720 MP4 with audio tone using FFmpeg."""
    ffmpeg = get_ffmpeg_info()
    assert ffmpeg.available and ffmpeg.path, "FFmpeg is required for integration tests"

    out = tmp_path / "sample_source_16x9.mp4"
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
            "sine=frequency=440:sample_rate=48000:duration=6",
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
    assert proc.returncode == 0, f"Failed to synthesize test video: {proc.stderr}"
    assert out.is_file()
    return out


def test_media_import_metadata_thumbnail_dedupe_stream_and_safe_delete(
    client, sample_video_path: Path
):
    # 1. Import real video
    res = client.post("/api/media/import", json={"path": str(sample_video_path), "tags": ["test"]})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["duplicate"] is False
    asset = body["asset"]
    asset_id = asset["id"]

    assert asset["media_type"] == "video"
    assert asset["width"] == 1280
    assert asset["height"] == 720
    assert 5.5 <= asset["duration_seconds"] <= 6.5
    assert asset["has_audio"] is True
    assert asset["has_thumbnail"] is True
    assert asset["tags"] == ["test"]

    # 2. Thumbnail endpoint serves valid JPEG
    thumb_res = client.get(asset["thumbnail_url"])
    assert thumb_res.status_code == 200
    assert thumb_res.headers["content-type"] == "image/jpeg"
    assert thumb_res.content[:2] == b"\xff\xd8"

    # 3. Duplicate detection flags identical file
    dup_res = client.post("/api/media/import", json={"path": str(sample_video_path)})
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate"] is True
    assert dup_res.json()["asset"]["id"] == asset_id

    # 4. Search & type filter
    list_res = client.get("/api/media", params={"q": "sample_source", "media_type": "video"})
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # 5. HTTP HEAD + Range streaming returns 200 / 206 Partial Content (Safari/Firefox/Chrome)
    head_res = client.head(asset["stream_url"])
    assert head_res.status_code == 200
    assert head_res.headers.get("accept-ranges") == "bytes"

    stream_res = client.get(asset["stream_url"], headers={"Range": "bytes=0-1023"})
    assert stream_res.status_code == 206
    assert len(stream_res.content) == 1024
    assert stream_res.headers["content-range"].startswith("bytes 0-1023/")

    # 6. Deleting removes asset record but preserves user's original source file
    del_res = client.delete(f"/api/media/{asset_id}")
    assert del_res.status_code == 200
    assert del_res.json()["original_file_preserved"] is True
    assert sample_video_path.is_file()
    assert client.get(f"/api/media/{asset_id}").status_code == 404


def test_media_import_rejects_bad_paths_and_extensions(client, tmp_path: Path):
    bad_ext = tmp_path / "payload.exe"
    bad_ext.write_bytes(b"not a video")

    res_ext = client.post("/api/media/import", json={"path": str(bad_ext)})
    assert res_ext.status_code == 400

    res_missing = client.post("/api/media/import", json={"path": str(tmp_path / "missing.mp4")})
    assert res_missing.status_code == 400

    res_dir = client.post("/api/media/import", json={"path": str(tmp_path)})
    assert res_dir.status_code == 400
