"""Render karaoke captions with the local Remotion CLI. Never uploads media."""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from app.core.security import ensure_within_directory

REMOTION_TIMEOUT_S = 180


def shift_caption_cues(cues: dict[str, Any], clip_start: float) -> dict[str, Any]:
    if not cues.get("generated"):
        return cues
    lines: list[dict[str, Any]] = []
    for line in cues.get("lines", []):
        words = [
            {**word, "start": word["start"] - clip_start, "end": word["end"] - clip_start}
            for word in line.get("words", [])
        ]
        lines.append(
            {
                **line,
                "start": line["start"] - clip_start,
                "end": line["end"] - clip_start,
                "words": words,
            }
        )
    return {**cues, "lines": lines}


def remotion_render_argv(
    *,
    frontend_dir: Path,
    props_path: Path,
    output_path: Path,
    public_dir: Path,
) -> list[str] | None:
    node = shutil.which("node")
    if node is None:
        return None
    cli = frontend_dir / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if not cli.is_file():
        return None
    return [
        node,
        str(cli),
        "render",
        "remotion/index.tsx",
        "ClipCaptions",
        str(output_path),
        "--props",
        str(props_path),
        "--public-dir",
        str(public_dir),
    ]


def write_remotion_props(
    *,
    captions_dir: Path,
    job_id: str,
    cues: dict[str, Any],
    clip_src: Path,
    duration_seconds: float,
    width: int,
    height: int,
) -> Path:
    target = captions_dir / f"{job_id}.remotion.json"
    path = ensure_within_directory(captions_dir, target)
    payload = {
        "cues": cues,
        "clipSrc": clip_src.name,
        "durationSeconds": duration_seconds,
        "width": width,
        "height": height,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def run_remotion_render(
    *,
    frontend_dir: Path,
    props_path: Path,
    output_path: Path,
    public_dir: Path,
    timeout_s: int = REMOTION_TIMEOUT_S,
    active_procs: dict[str, subprocess.Popen[Any]] | None = None,
    job_id: str | None = None,
    cancelled_ids: set[str] | None = None,
) -> tuple[bool, list[str]]:
    argv = remotion_render_argv(
        frontend_dir=frontend_dir,
        props_path=props_path,
        output_path=output_path,
        public_dir=public_dir,
    )
    if argv is None:
        return False, []

    stderr_buf: list[str] = []
    try:
        proc = subprocess.Popen(
            argv,
            cwd=str(frontend_dir),
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return False, []

    if active_procs is not None and job_id is not None:
        active_procs[job_id] = proc

    def _drain_stderr() -> None:
        assert proc.stderr is not None
        for line in proc.stderr:
            stderr_buf.append(line.rstrip("\r\n"))

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    deadline = time.monotonic() + timeout_s
    timed_out = False
    while proc.poll() is None:
        if cancelled_ids is not None and job_id is not None and job_id in cancelled_ids:
            proc.terminate()
            break
        if time.monotonic() >= deadline:
            proc.terminate()
            timed_out = True
            break
        time.sleep(0.2)

    returncode = proc.wait()
    stderr_thread.join(timeout=5.0)
    if active_procs is not None and job_id is not None:
        active_procs.pop(job_id, None)

    if timed_out:
        stderr_buf.append(f"Remotion timed out after {timeout_s}s")
    success = returncode == 0 and output_path.is_file() and output_path.stat().st_size > 0
    return success, stderr_buf[-40:]