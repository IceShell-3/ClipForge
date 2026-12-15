from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

from app.db.models import Clip, MediaAsset
from app.core.config import Settings
from app.services.edl import ASPECT_RATIO_DIMENSIONS
from app.services.reframe.detect import pick_sample_center
from app.services.reframe.geometry import clamp_crop_center, smooth_centers

SAMPLE_FPS = 4.0
MIN_USABLE_RATIO = 0.30
SAMPLE_MAX_WIDTH = 640
SAMPLE_TIMEOUT_BASE = 30.0
SAMPLE_TIMEOUT_PER_SEC = 3.0
SAMPLE_TIMEOUT_CAP = 600.0
_TRACK_VERSION = 1


def _sample_frame_size(src_w: int, src_h: int) -> tuple[int, int]:
    """Even dimensions for rawvideo, width capped for detection."""
    if src_w <= 0 or src_h <= 0:
        return SAMPLE_MAX_WIDTH, 360
    if src_w <= SAMPLE_MAX_WIDTH:
        w, h = src_w, src_h
    else:
        w = SAMPLE_MAX_WIDTH
        h = int(round(src_h * w / src_w))
    if w % 2:
        w += 1
    if h % 2:
        h += 1
    return w, h


def build_track_points(
    frames: list[np.ndarray],
    *,
    sample_fps: float,
    src_w: int,
    src_h: int,
    out_w: int,
    out_h: int,
) -> tuple[list[dict], bool]:
    if not frames:
        return [], False

    raw: list[tuple[float, float, float, str]] = []
    prev_gray: np.ndarray | None = None
    for i, frame in enumerate(frames):
        t = i / sample_fps
        cx, cy, source = pick_sample_center(frame, prev_gray)
        cx, cy = clamp_crop_center(cx, cy, src_w=src_w, src_h=src_h, out_w=out_w, out_h=out_h)
        raw.append((t, cx, cy, source))
        if frame.ndim == 2:
            prev_gray = frame
        else:
            prev_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    pts_for_smooth = [(t, cx, cy) for t, cx, cy, _ in raw]
    smoothed = smooth_centers(pts_for_smooth, width=src_w, height=src_h)

    points: list[dict] = []
    for (_, _, _, source), (t, cx, cy) in zip(raw, smoothed, strict=True):
        points.append({"t": t, "cx": cx, "cy": cy, "source": source})

    usable = sum(1 for p in points if p["source"] in ("face", "motion"))
    ok = (usable / len(points)) >= MIN_USABLE_RATIO
    return points, ok


def write_track_file(
    path: Path,
    *,
    clip_id: str,
    src_w: int,
    src_h: int,
    sample_fps: float,
    points: list[dict],
) -> None:
    payload = {
        "version": _TRACK_VERSION,
        "clip_id": clip_id,
        "source_width": src_w,
        "source_height": src_h,
        "sample_fps": sample_fps,
        "points": points,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_track_file(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sample_clip_frames(
    source: Path,
    start: float,
    end: float,
    ffmpeg_path: str,
    *,
    width: int,
    height: int,
    sample_fps: float = SAMPLE_FPS,
) -> list[np.ndarray]:
    """Extract downscaled BGR frames at sample_fps between start and end via ffmpeg rawvideo."""
    duration = max(0.0, end - start)
    if duration <= 0 or not source.is_file():
        return []

    sample_w, sample_h = _sample_frame_size(width, height)
    timeout = min(SAMPLE_TIMEOUT_CAP, SAMPLE_TIMEOUT_BASE + SAMPLE_TIMEOUT_PER_SEC * duration)

    cmd = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(source),
        "-vf",
        f"fps={sample_fps},scale={sample_w}:{sample_h}",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "pipe:1",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    frame_bytes = sample_w * sample_h * 3
    frames: list[np.ndarray] = []
    buf = bytearray()
    deadline = time.monotonic() + timeout
    stderr_chunks: list[bytes] = []
    try:
        while True:
            if time.monotonic() > deadline:
                proc.kill()
                raise RuntimeError("ffmpeg frame sample timed out")
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            buf.extend(chunk)
            while len(buf) >= frame_bytes:
                raw = bytes(buf[:frame_bytes])
                del buf[:frame_bytes]
                frames.append(
                    np.frombuffer(raw, dtype=np.uint8).reshape((sample_h, sample_w, 3)).copy()
                )
        if proc.stderr is not None:
            stderr_chunks.append(proc.stderr.read())
        proc.wait(timeout=max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        proc.kill()
        raise RuntimeError("ffmpeg frame sample timed out") from None
    stderr = b"".join(stderr_chunks)
    if proc.returncode != 0:
        raise RuntimeError(stderr.decode("utf-8", errors="replace") or "ffmpeg frame sample failed")
    return frames


def build_track_for_clip(
    *,
    clip: Clip,
    asset: MediaAsset,
    settings: Settings,
    ffmpeg_path: str,
) -> tuple[Path, bool]:
    """Sample the clip span, build subject track JSON under data/reframe, return path and quality ok."""
    src_w = int(asset.width or 1920)
    src_h = int(asset.height or 1080)
    out_w, out_h = ASPECT_RATIO_DIMENSIONS.get(clip.aspect_ratio, (1080, 1920))
    frames = sample_clip_frames(
        Path(asset.source_path),
        clip.start_time,
        clip.end_time,
        ffmpeg_path,
        width=src_w,
        height=src_h,
        sample_fps=SAMPLE_FPS,
    )
    points, ok = build_track_points(
        frames,
        sample_fps=SAMPLE_FPS,
        src_w=src_w,
        src_h=src_h,
        out_w=out_w,
        out_h=out_h,
    )
    track_path = settings.reframe_dir / f"{clip.id}.json"
    write_track_file(
        track_path,
        clip_id=clip.id,
        src_w=src_w,
        src_h=src_h,
        sample_fps=SAMPLE_FPS,
        points=points,
    )
    return track_path, ok