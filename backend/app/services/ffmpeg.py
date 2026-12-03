from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings


CANDIDATE_HW_ENCODERS: tuple[str, ...] = (
    "h264_nvenc",
    "hevc_nvenc",
    "av1_nvenc",
    "h264_amf",
    "hevc_amf",
    "h264_qsv",
    "hevc_qsv",
)


class FFmpegError(RuntimeError):
    """Raised when FFmpeg/FFprobe execution fails."""


@dataclass(frozen=True)
class BinaryInfo:
    available: bool
    path: str | None
    version: str | None


def _resolve_binary(explicit_path: str, binary_name: str) -> str | None:
    if explicit_path:
        p = Path(explicit_path)
        if p.is_file():
            return str(p.resolve())
    found = shutil.which(binary_name)
    if found:
        return found
    # Check common Windows WinGet shim directory when spawned from stripped PATHs
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        winget_shim = Path(local_app_data) / "Microsoft" / "WinGet" / "Links" / f"{binary_name}.exe"
        if winget_shim.is_file():
            return str(winget_shim)
    return None


def run_safe_subprocess(
    argv: list[str],
    timeout_seconds: float = 30.0,
) -> subprocess.CompletedProcess[str]:
    """Execute an external binary strictly using an argument array (never shell=True)."""
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        raise ValueError("Subprocess command must be a non-empty list of strings")
    return subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
        check=False,
    )


def detect_binary(explicit_path: str, binary_name: str) -> BinaryInfo:
    resolved = _resolve_binary(explicit_path, binary_name)
    if not resolved:
        return BinaryInfo(available=False, path=None, version=None)
    try:
        proc = run_safe_subprocess([resolved, "-version"], timeout_seconds=10.0)
        first_line = (proc.stdout or proc.stderr).splitlines()[0].strip() if (proc.stdout or proc.stderr) else None
        return BinaryInfo(available=proc.returncode == 0, path=resolved, version=first_line)
    except Exception:
        return BinaryInfo(available=False, path=resolved, version=None)


def get_ffmpeg_info(settings: Settings | None = None) -> BinaryInfo:
    cfg = settings or get_settings()
    return detect_binary(cfg.ffmpeg_path, "ffmpeg")


def get_ffprobe_info(settings: Settings | None = None) -> BinaryInfo:
    cfg = settings or get_settings()
    return detect_binary(cfg.ffprobe_path, "ffprobe")


def list_compiled_encoders(ffmpeg_path: str) -> list[str]:
    proc = run_safe_subprocess([ffmpeg_path, "-hide_banner", "-encoders"], timeout_seconds=15.0)
    if proc.returncode != 0:
        return []
    found: list[str] = []
    text = proc.stdout
    for enc in CANDIDATE_HW_ENCODERS + ("libx264",):
        if f" {enc} " in text or f" {enc}\n" in text or f" {enc}\r" in text:
            found.append(enc)
    return found


def test_encoder_runtime(ffmpeg_path: str, encoder: str) -> bool:
    """Verify whether a hardware encoder actually initializes on this host's GPU/driver."""
    argv = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=256x256:d=0.1",
        "-frames:v",
        "2",
        "-c:v",
        encoder,
        "-f",
        "null",
        "-",
    ]
    try:
        proc = run_safe_subprocess(argv, timeout_seconds=12.0)
        return proc.returncode == 0
    except Exception:
        return False


def detect_usable_encoders(ffmpeg_path: str | None) -> tuple[list[str], list[str], str]:
    """Return (compiled_encoders, verified_usable_encoders, recommended_encoder)."""
    if not ffmpeg_path:
        return [], [], "libx264"
    compiled = list_compiled_encoders(ffmpeg_path)
    usable: list[str] = []
    for enc in ("h264_nvenc", "h264_amf", "h264_qsv"):
        if enc in compiled and test_encoder_runtime(ffmpeg_path, enc):
            usable.append(enc)
    if "libx264" in compiled:
        usable.append("libx264")

    recommended = usable[0] if usable else "libx264"
    return compiled, usable, recommended


def probe_media_file(file_path: Path, settings: Settings | None = None) -> dict[str, Any]:
    ffprobe = get_ffprobe_info(settings)
    if not ffprobe.available or not ffprobe.path:
        raise FFmpegError("FFprobe is not available on this system")

    argv = [
        ffprobe.path,
        "-v",
        "error",
        "-show_format",
        "-show_streams",
        "-print_format",
        "json",
        str(file_path),
    ]
    proc = run_safe_subprocess(argv, timeout_seconds=30.0)
    if proc.returncode != 0:
        raise FFmpegError(f"FFprobe failed for {file_path.name}: {proc.stderr.strip()}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise FFmpegError(f"FFprobe returned invalid JSON: {exc}") from exc


def parse_fps(raw_rate: str | None) -> float | None:
    if not raw_rate or raw_rate in ("0/0", "N/A"):
        return None
    if "/" in raw_rate:
        num_str, den_str = raw_rate.split("/", 1)
        try:
            num, den = float(num_str), float(den_str)
            return round(num / den, 3) if den > 0 else None
        except ValueError:
            return None
    try:
        return round(float(raw_rate), 3)
    except ValueError:
        return None
