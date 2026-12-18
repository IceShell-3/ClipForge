from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

CANDIDATE_ENCODERS: tuple[str, ...] = (
    "h264_nvenc",
    "h264_amf",
    "h264_qsv",
    "libx264",
)


@dataclass(frozen=True)
class BinaryInfo:
    available: bool
    path: str | None
    version: str | None


def run_safe_subprocess(
    argv: list[str],
    *,
    timeout_seconds: float = 30.0,
) -> subprocess.CompletedProcess[str]:
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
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


def _resolve_binary(explicit_path: str, binary_name: str) -> str | None:
    if explicit_path:
        candidate = Path(explicit_path)
        if candidate.is_file():
            return str(candidate.resolve())
    found = shutil.which(binary_name)
    if found:
        return found
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        winget_shim = Path(local_app_data) / "Microsoft" / "WinGet" / "Links" / f"{binary_name}.exe"
        if winget_shim.is_file():
            return str(winget_shim)
    return None


def detect_binary(explicit_path: str, binary_name: str) -> BinaryInfo:
    resolved = _resolve_binary(explicit_path, binary_name)
    if not resolved:
        return BinaryInfo(available=False, path=None, version=None)
    try:
        proc = run_safe_subprocess([resolved, "-version"], timeout_seconds=10.0)
        text = proc.stdout or proc.stderr
        first = text.splitlines()[0].strip() if text else None
        return BinaryInfo(available=proc.returncode == 0, path=resolved, version=first)
    except Exception:
        return BinaryInfo(available=False, path=resolved, version=None)


def list_compiled_encoders(ffmpeg_path: str) -> list[str]:
    proc = run_safe_subprocess([ffmpeg_path, "-hide_banner", "-encoders"], timeout_seconds=15.0)
    if proc.returncode != 0:
        return []
    found: list[str] = []
    text = proc.stdout
    for enc in CANDIDATE_ENCODERS:
        if enc in text:
            found.append(enc)
    return found


def probe_encoder(ffmpeg_path: str, encoder: str, output_path: Path) -> bool:
    """Attempt a one-frame encode. Returns True when the file is written."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=320x240:d=0.1",
        "-frames:v",
        "1",
        "-c:v",
        encoder,
    ]
    if encoder == "libx264":
        argv.extend(["-preset", "ultrafast"])
    argv.extend(["-pix_fmt", "yuv420p", "-y", str(output_path)])
    try:
        proc = run_safe_subprocess(argv, timeout_seconds=20.0)
    except Exception:
        return False
    return proc.returncode == 0 and output_path.is_file() and output_path.stat().st_size > 0


def detect_usable_encoders(ffmpeg_path: str, work_dir: Path) -> tuple[list[str], list[str], str | None]:
    compiled = list_compiled_encoders(ffmpeg_path)
    usable: list[str] = []
    for enc in CANDIDATE_ENCODERS:
        if enc not in compiled:
            continue
        out = work_dir / f"probe_{enc}.mp4"
        if probe_encoder(ffmpeg_path, enc, out):
            usable.append(enc)
        if out.exists():
            try:
                out.unlink()
            except OSError:
                pass
    recommended = None
    for preferred in ("h264_nvenc", "h264_amf", "h264_qsv", "libx264"):
        if preferred in usable:
            recommended = preferred
            break
    return compiled, usable, recommended
