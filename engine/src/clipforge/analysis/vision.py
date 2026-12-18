from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from clipforge.analysis import WINDOW_MS

FRAME_W = 320
FRAME_H = 180
FRAME_BYTES = FRAME_W * FRAME_H  # gray8
SAMPLE_FPS = 1.0


def _histogram(frame: bytes) -> list[int]:
    hist = [0] * 16
    for b in frame:
        hist[b >> 4] += 1
    return hist


def _hist_diff(a: list[int], b: list[int]) -> float:
    total = sum(abs(x - y) for x, y in zip(a, b))
    return min(1.0, total / (2.0 * FRAME_BYTES))


def _frame_diff(a: bytes, b: bytes) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    acc = 0
    step = 4  # subsample for speed
    n = 0
    for i in range(0, len(a), step):
        acc += abs(a[i] - b[i])
        n += 1
    return min(1.0, (acc / max(n, 1)) / 255.0)


def extract_vision_windows(
    *,
    ffmpeg_path: str,
    source: Path,
    duration_ms: int,
    should_cancel: Callable[[], bool] | None = None,
) -> list[dict]:
    """Sample ~1 fps gray frames; aggregate motion/scene into 2s windows."""
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source),
        "-vf",
        f"fps={SAMPLE_FPS},scale={FRAME_W}:{FRAME_H},format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    proc = subprocess.Popen(
        argv,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None

    per_second: list[dict] = []
    prev: bytes | None = None
    prev_hist: list[int] | None = None
    t_ms = 0
    try:
        while t_ms < duration_ms:
            if should_cancel and should_cancel():
                proc.kill()
                raise RuntimeError("CANCELLED")
            buf = b""
            while len(buf) < FRAME_BYTES:
                chunk = proc.stdout.read(FRAME_BYTES - len(buf))
                if not chunk:
                    break
                buf += chunk
            if len(buf) < FRAME_BYTES:
                break
            hist = _histogram(buf)
            motion = _frame_diff(prev, buf) if prev is not None else 0.0
            scene = _hist_diff(prev_hist, hist) if prev_hist is not None else 0.0
            per_second.append(
                {
                    "t_ms": t_ms,
                    "motion": motion,
                    "scene": scene,
                    "static": 1.0 if motion < 0.02 else 0.0,
                }
            )
            prev = buf
            prev_hist = hist
            t_ms += int(1000 / SAMPLE_FPS)
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        proc.wait(timeout=5)

    windows: list[dict] = []
    start = 0
    while start < duration_ms:
        end = min(start + WINDOW_MS, duration_ms)
        samples = [s for s in per_second if start <= s["t_ms"] < end]
        if samples:
            motion = sum(s["motion"] for s in samples) / len(samples)
            scene = max(s["scene"] for s in samples)
            static = sum(s["static"] for s in samples) / len(samples)
        else:
            motion = 0.0
            scene = 0.0
            static = 1.0
        windows.append(
            {
                "start_ms": start,
                "end_ms": end,
                "motion": motion,
                "scene_change": scene,
                "static_ratio": static,
                "missing_vision": not samples,
            }
        )
        start = end
    return windows
