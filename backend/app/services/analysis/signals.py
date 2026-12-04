"""Audio energy, motion, and scene cuts collected with FFmpeg."""

from __future__ import annotations

import re
import struct
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.ffmpeg import get_ffmpeg_info, probe_media_file

_SCENE_TIME = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")


def collect_signals(path: Path, settings: Settings) -> dict[str, Any]:
    probe = probe_media_file(path, settings)
    streams = probe.get("streams", [])
    raw_duration = (probe.get("format") or {}).get("duration")
    duration = float(raw_duration) if raw_duration else 0.0
    ffmpeg = get_ffmpeg_info(settings)
    if not ffmpeg.available or not ffmpeg.path:
        raise RuntimeError("FFmpeg binary not available")
    return {
        "duration": duration,
        "scenes": _scene_times(ffmpeg.path, path, duration),
        "energy": _audio_energy(ffmpeg.path, path, duration),
        "motion": _motion(ffmpeg.path, path, duration),
        "streams": streams,
    }


def _run_bytes(argv: list[str], timeout: float) -> bytes:
    proc = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    return proc.stdout or b""


def _audio_energy(ffmpeg: str, path: Path, duration: float) -> list[dict[str, float]]:
    raw = _run_bytes(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        timeout=max(30.0, duration * 2),
    )
    if len(raw) < 4:
        return []
    count = len(raw) // 4
    samples = struct.unpack_from(f"<{count}f", raw)
    window = 8000
    energy: list[dict[str, float]] = []
    for index in range(0, len(samples), window):
        chunk = samples[index : index + window]
        if not chunk:
            continue
        mean_sq = sum(value * value for value in chunk) / len(chunk)
        energy.append({"t": round(index / 16000, 3), "rms": round(mean_sq ** 0.5, 6)})
    return energy


def _motion(ffmpeg: str, path: Path, duration: float) -> list[dict[str, float]]:
    width, height = 160, 90
    raw = _run_bytes(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path),
            "-vf", f"fps=2,scale={width}:{height},format=gray",
            "-f", "rawvideo", "-",
        ],
        timeout=max(30.0, duration * 4),
    )
    frame_size = width * height
    if len(raw) < frame_size * 2:
        return []
    frames = [raw[offset : offset + frame_size] for offset in range(0, len(raw) - frame_size + 1, frame_size)]
    motion: list[dict[str, float]] = []
    for index in range(1, len(frames)):
        diff = sum(abs(a - b) for a, b in zip(frames[index], frames[index - 1])) / frame_size
        motion.append({"t": round(index / 2, 3), "rms": round(diff / 255, 6)})
    return motion


def _scene_times(ffmpeg: str, path: Path, duration: float) -> list[float]:
    proc = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-i", str(path),
            "-vf", "select='gt(scene,0.27)',showinfo",
            "-f", "null", "-",
        ],
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=max(30.0, duration * 4),
        check=False,
    )
    times = []
    for match in _SCENE_TIME.finditer(proc.stderr or ""):
        times.append(round(float(match.group(1)), 3))
    return sorted(set(times))
