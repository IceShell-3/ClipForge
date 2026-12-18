from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from clipforge.media.ffmpeg import run_safe_subprocess

SUPPORTED_SUFFIXES = {".mp4", ".mkv"}


class ProbeError(ValueError):
    """Raised when media cannot be probed or is unsupported."""


@dataclass(frozen=True)
class ProbeResult:
    duration_ms: int
    width: int | None
    height: int | None
    fps: float | None
    has_video: bool
    has_audio: bool
    video_codec: str | None
    audio_codec: str | None
    audio_stream_index: int | None
    start_time_ms: int
    raw: dict[str, Any]


def assert_local_media_path(path: Path) -> Path:
    text = str(path)
    parsed = urlparse(text)
    if parsed.scheme in {"http", "https", "ftp", "ftps", "rtmp", "rtsp"}:
        raise ProbeError("Network URLs are not allowed. Use a local file path.")
    if parsed.scheme in {"file"}:
        raise ProbeError("Use a normal local path, not a file:// URL.")
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"File not found: {resolved}")
    if resolved.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ProbeError("Only local .mp4 and .mkv files are supported in Phase 1.")
    return resolved


def _parse_fps(stream: dict[str, Any]) -> float | None:
    for key in ("avg_frame_rate", "r_frame_rate"):
        raw = stream.get(key)
        if not raw or raw in {"0/0", "N/A"}:
            continue
        if isinstance(raw, (int, float)):
            return float(raw)
        if isinstance(raw, str) and "/" in raw:
            num_s, den_s = raw.split("/", 1)
            try:
                num = float(num_s)
                den = float(den_s)
            except ValueError:
                continue
            if den:
                return num / den
    return None


def _duration_ms_from_probe(data: dict[str, Any], video: dict[str, Any] | None) -> tuple[int, int]:
    start = 0.0
    if video and video.get("start_time") not in (None, "N/A"):
        try:
            start = float(video["start_time"])
        except (TypeError, ValueError):
            start = 0.0
    duration = None
    format_block = data.get("format") or {}
    if format_block.get("duration") not in (None, "N/A"):
        try:
            duration = float(format_block["duration"])
        except (TypeError, ValueError):
            duration = None
    if duration is None and video and video.get("duration") not in (None, "N/A"):
        try:
            duration = float(video["duration"])
        except (TypeError, ValueError):
            duration = None
    if duration is None or duration <= 0:
        raise ProbeError("Could not determine a positive media duration.")
    # Normalize to presentation timeline starting at 0 after subtracting media start.
    duration_ms = max(1, int(round(duration * 1000)))
    start_ms = int(round(start * 1000))
    return duration_ms, start_ms


def probe_media(ffprobe_path: str, source: Path) -> ProbeResult:
    resolved = assert_local_media_path(source)
    argv = [
        ffprobe_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-show_format",
        "-show_streams",
        "-print_format",
        "json",
        str(resolved),
    ]
    proc = run_safe_subprocess(argv, timeout_seconds=60.0)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise ProbeError(f"ffprobe failed: {detail or 'unknown error'}")
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise ProbeError("ffprobe returned invalid JSON") from exc

    streams = list(data.get("streams") or [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if video is None:
        raise ProbeError("No video stream found.")

    duration_ms, start_ms = _duration_ms_from_probe(data, video)
    audio = audio_streams[0] if audio_streams else None
    audio_index = None
    if audio is not None:
        try:
            audio_index = int(audio.get("index"))
        except (TypeError, ValueError):
            audio_index = 0

    width = int(video["width"]) if video.get("width") is not None else None
    height = int(video["height"]) if video.get("height") is not None else None

    return ProbeResult(
        duration_ms=duration_ms,
        width=width,
        height=height,
        fps=_parse_fps(video),
        has_video=True,
        has_audio=audio is not None,
        video_codec=video.get("codec_name"),
        audio_codec=(audio or {}).get("codec_name"),
        audio_stream_index=audio_index,
        start_time_ms=start_ms,
        raw=data,
    )
