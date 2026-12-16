"""Render karaoke captions with the local Remotion CLI. Never uploads media."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.core.security import ensure_within_directory

REMOTION_TIMEOUT_S = 180


def remotion_render_argv(*, props_path: Path, output_path: Path) -> list[str]:
    return [
        "npx",
        "remotion",
        "render",
        "remotion/index.tsx",
        "ClipCaptions",
        str(output_path),
        "--props",
        str(props_path),
    ]


def write_remotion_props(
    *,
    captions_dir: Path,
    job_id: str,
    cues: dict,
    clip_src: Path,
    duration_seconds: float,
) -> Path:
    target = captions_dir / f"{job_id}.remotion.json"
    path = ensure_within_directory(captions_dir, target)
    payload = {
        "cues": cues,
        "clipSrc": str(clip_src),
        "durationSeconds": duration_seconds,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def run_remotion_render(
    *,
    frontend_dir: Path,
    props_path: Path,
    output_path: Path,
    timeout_s: int = REMOTION_TIMEOUT_S,
) -> bool:
    argv = remotion_render_argv(props_path=props_path, output_path=output_path)
    try:
        completed = subprocess.run(
            argv,
            cwd=str(frontend_dir),
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0 and output_path.is_file()