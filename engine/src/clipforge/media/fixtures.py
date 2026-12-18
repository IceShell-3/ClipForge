from __future__ import annotations

from pathlib import Path

from clipforge.media.ffmpeg import run_safe_subprocess
from clipforge.security.paths import ensure_within_directory


def write_synthetic_color_clip(
    *,
    ffmpeg_path: str,
    output_path: Path,
    allowed_root: Path,
    duration_seconds: float = 1.0,
    width: int = 320,
    height: int = 240,
) -> Path:
    """Create a short H.264 MP4 with a solid color and a sine beep. Argument array only."""
    if duration_seconds <= 0 or duration_seconds > 30:
        raise ValueError("duration_seconds must be in (0, 30]")
    target = ensure_within_directory(output_path, allowed_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=blue:s={width}x{height}:d={duration_seconds}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=880:duration={duration_seconds}",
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
    proc = run_safe_subprocess(argv, timeout_seconds=30.0)
    if proc.returncode != 0 or not target.is_file():
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"Failed to write synthetic fixture: {detail}")
    return target


def write_synthetic_silent_clip(
    *,
    ffmpeg_path: str,
    output_path: Path,
    allowed_root: Path,
    duration_seconds: float = 1.0,
    width: int = 320,
    height: int = 240,
) -> Path:
    """Create a short H.264 MP4 with video only (no audio stream)."""
    if duration_seconds <= 0 or duration_seconds > 30:
        raise ValueError("duration_seconds must be in (0, 30]")
    target = ensure_within_directory(output_path, allowed_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=green:s={width}x{height}:d={duration_seconds}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-y",
        str(target),
    ]
    proc = run_safe_subprocess(argv, timeout_seconds=30.0)
    if proc.returncode != 0 or not target.is_file():
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"Failed to write silent fixture: {detail}")
    return target
