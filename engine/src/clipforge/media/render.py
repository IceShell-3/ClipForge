from __future__ import annotations

import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable

from clipforge.config import EngineSettings
from clipforge.entitlement import require_export_preset
from clipforge.media.ffmpeg import detect_binary, detect_usable_encoders, run_safe_subprocess
from clipforge.media.fingerprint import fingerprint_file
from clipforge.media.probe import probe_media
from clipforge.projects import (
    ProjectError,
    cas_job_status,
    create_job,
    get_asset_for_project,
    get_edl,
    get_job,
    get_project,
)
from clipforge.util import new_id, utc_now_iso

PRESETS: dict[str, dict[str, Any]] = {
    "1080p30": {"width": 1920, "height": 1080, "fps": 30, "video_bitrate": None},
    "720p30": {"width": 1280, "height": 720, "fps": 30, "video_bitrate": None},
    "1440p30": {"width": 2560, "height": 1440, "fps": 30, "video_bitrate": None},
}


class RenderError(RuntimeError):
    def __init__(self, message: str, *, code: str = "RENDER_FAILED"):
        super().__init__(message)
        self.code = code


def _disk_preflight(path: Path, required_bytes: int) -> None:
    usage = shutil.disk_usage(path if path.exists() else path.parent)
    # Keep a safety margin.
    if usage.free < required_bytes + (200 * 1024 * 1024):
        raise RenderError("Insufficient disk space for render.", code="DISK_LOW")


def _pick_encoder(settings: EngineSettings) -> str:
    ffmpeg = detect_binary(settings.ffmpeg_path, "ffmpeg")
    if not ffmpeg.available or not ffmpeg.path:
        raise RenderError("ffmpeg is not available.", code="TOOL_MISSING")
    work = settings.cache_dir / "doctor"
    work.mkdir(parents=True, exist_ok=True)
    _compiled, usable, recommended = detect_usable_encoders(ffmpeg.path, work)
    if not recommended:
        raise RenderError("No usable H.264 encoder.", code="TOOL_MISSING")
    return recommended


def _build_chunk_argv(
    *,
    ffmpeg_path: str,
    source: Path,
    start_ms: int,
    duration_ms: int,
    encoder: str,
    has_audio: bool,
    audio_stream_index: int | None,
    output: Path,
    width: int,
    height: int,
    fps: int,
) -> list[str]:
    start_s = f"{start_ms / 1000:.3f}"
    dur_s = f"{duration_ms / 1000:.3f}"
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},setpts=PTS-STARTPTS"
    )
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        start_s,
        "-i",
        str(source),
        "-t",
        dur_s,
        "-map",
        "0:v:0",
        "-vf",
        vf,
        "-c:v",
        encoder,
    ]
    if encoder == "libx264":
        argv.extend(["-preset", "veryfast", "-crf", "20"])
    elif encoder == "h264_nvenc":
        argv.extend(["-preset", "p4", "-cq", "21", "-b:v", "0"])
    argv.extend(["-pix_fmt", "yuv420p"])
    if has_audio and audio_stream_index is not None:
        argv.extend(
            [
                "-map",
                f"0:{audio_stream_index}",
                "-af",
                "asetpts=PTS-STARTPTS",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
            ]
        )
    else:
        argv.append("-an")
    argv.extend(["-movflags", "+faststart", "-y", str(output)])
    return argv


def _concat_chunks(
    *,
    ffmpeg_path: str,
    chunk_paths: list[Path],
    manifest_path: Path,
    output_path: Path,
) -> None:
    lines = ["ffconcat version 1.0"]
    for chunk in chunk_paths:
        # concat demuxer requires escaped paths; use forward slashes.
        escaped = chunk.resolve().as_posix().replace("'", r"\'")
        lines.append(f"file '{escaped}'")
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(manifest_path),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        "-y",
        str(output_path),
    ]
    proc = run_safe_subprocess(argv, timeout_seconds=120.0)
    if proc.returncode != 0 or not output_path.is_file():
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RenderError(f"Concat failed: {detail or 'unknown error'}")


def _run_ffmpeg_cancellable(
    argv: list[str],
    *,
    should_cancel: Callable[[], bool] | None,
    timeout_seconds: float = 300.0,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.Popen(
        argv,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stdout_chunks: list[str] = []
    stderr_chunks: list[str] = []

    def _pump(stream, bucket):
        if stream is None:
            return
        for line in stream:
            bucket.append(line)

    t_out = threading.Thread(target=_pump, args=(proc.stdout, stdout_chunks), daemon=True)
    t_err = threading.Thread(target=_pump, args=(proc.stderr, stderr_chunks), daemon=True)
    t_out.start()
    t_err.start()
    try:
        while True:
            try:
                proc.wait(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                if should_cancel and should_cancel():
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    raise RenderError("Render cancelled.", code="CANCELLED")
    finally:
        t_out.join(timeout=2)
        t_err.join(timeout=2)
    return subprocess.CompletedProcess(
        argv,
        proc.returncode or 0,
        "".join(stdout_chunks),
        "".join(stderr_chunks),
    )


def render_revision(
    conn,
    settings: EngineSettings,
    project_id: str,
    revision: int,
    preset_name: str,
    output_path: Path,
    *,
    overwrite: bool = False,
    should_cancel: Callable[[], bool] | None = None,
    on_progress: Callable[[float, str], None] | None = None,
) -> str:
    get_project(conn, project_id)
    asset = get_asset_for_project(conn, project_id)
    if asset is None:
        raise ProjectError("Import an asset before rendering.")
    if preset_name not in PRESETS:
        raise ProjectError(f"Unknown preset: {preset_name}")
    require_export_preset(settings, preset_name)
    preset = PRESETS[preset_name]
    edl = get_edl(conn, project_id, revision)
    source = Path(asset["source_path"])
    if not source.is_file():
        raise RenderError("Source file is missing. Relink before rendering.", code="SOURCE_CHANGED")

    before = fingerprint_file(source)
    if before.token != asset["fingerprint"]:
        raise RenderError("Source file changed since import.", code="SOURCE_CHANGED")

    dest = output_path.expanduser().resolve()
    if dest.exists() and not overwrite:
        raise RenderError("Output file already exists.", code="ACCESS_DENIED")
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Rough size estimate: 2 MB per kept second.
    kept_ms = sum(int(c["sourceOutMs"]) - int(c["sourceInMs"]) for c in edl["clips"])
    _disk_preflight(dest.parent, max(10_000_000, int(kept_ms / 1000 * 2_000_000)))

    ffmpeg = detect_binary(settings.ffmpeg_path, "ffmpeg")
    ffprobe = detect_binary(settings.ffprobe_path, "ffprobe")
    if not ffmpeg.available or not ffmpeg.path or not ffprobe.available or not ffprobe.path:
        raise RenderError("ffmpeg/ffprobe are required.", code="TOOL_MISSING")
    encoder = _pick_encoder(settings)

    job_id = create_job(
        conn,
        project_id=project_id,
        job_type="render",
        input_obj={
            "revision": revision,
            "preset": preset_name,
            "output": str(dest),
            "encoder": encoder,
        },
    )
    cas_job_status(conn, job_id, ("queued",), "running", phase="encode", progress=0.0)

    job_tmp = settings.workspace_dir / "tmp" / job_id
    job_tmp.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".partial.mp4")
    if partial.exists():
        partial.unlink()

    def cancelled() -> bool:
        if should_cancel and should_cancel():
            return True
        row = get_job(conn, job_id)
        return row["status"] == "cancel_requested"

    try:
        probe = probe_media(ffprobe.path, source)
        has_audio = probe.has_audio and asset["audio_stream_index"] is not None
        chunks: list[Path] = []
        clips = edl["clips"]
        width = int(edl.get("output", {}).get("width", preset["width"]))
        height = int(edl.get("output", {}).get("height", preset["height"]))
        fps = int(edl.get("output", {}).get("fps", preset["fps"]))

        for index, clip in enumerate(clips):
            if cancelled():
                raise RenderError("Render cancelled.", code="CANCELLED")
            start = int(clip["sourceInMs"])
            end = int(clip["sourceOutMs"])
            chunk = job_tmp / f"chunk_{index:04d}.mp4"
            argv = _build_chunk_argv(
                ffmpeg_path=ffmpeg.path,
                source=source,
                start_ms=start,
                duration_ms=end - start,
                encoder=encoder,
                has_audio=has_audio,
                audio_stream_index=asset["audio_stream_index"],
                output=chunk,
                width=width,
                height=height,
                fps=fps,
            )
            proc = _run_ffmpeg_cancellable(argv, should_cancel=cancelled)
            if proc.returncode != 0 or not chunk.is_file():
                detail = (proc.stderr or proc.stdout or "").strip()
                raise RenderError(f"Chunk encode failed: {detail or 'unknown error'}")
            chunks.append(chunk)
            progress = (index + 1) / (len(clips) + 1)
            cas_job_status(
                conn,
                job_id,
                ("running", "cancel_requested"),
                "running",
                phase="encode",
                progress=min(progress, 0.95),
            )
            if on_progress:
                on_progress(min(progress, 0.95), "encode")

        if cancelled():
            raise RenderError("Render cancelled.", code="CANCELLED")

        cas_job_status(conn, job_id, ("running",), "running", phase="concat", progress=0.96)
        manifest = job_tmp / "concat.txt"
        _concat_chunks(
            ffmpeg_path=ffmpeg.path,
            chunk_paths=chunks,
            manifest_path=manifest,
            output_path=partial,
        )

        out_probe = probe_media(ffprobe.path, partial)
        expected_ms = kept_ms
        delta = abs(out_probe.duration_ms - expected_ms)
        # Tolerance: max(2 frames at 30fps ≈ 67ms, 250ms) for full concat.
        if delta > max(67, 250):
            raise RenderError(
                f"Output duration {out_probe.duration_ms}ms differs from expected {expected_ms}ms.",
                code="RENDER_FAILED",
            )

        after = fingerprint_file(source)
        if after.token != before.token:
            raise RenderError("Source file changed during render.", code="SOURCE_CHANGED")

        if dest.exists():
            dest.unlink()
        partial.replace(dest)

        export_id = new_id()
        conn.execute(
            """
            INSERT INTO exports(
              id, project_id, revision, job_id, destination_path, preset_json, output_probe_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                export_id,
                project_id,
                revision,
                job_id,
                str(dest),
                json.dumps({"name": preset_name, **preset, "encoder": encoder}),
                json.dumps(out_probe.raw),
                utc_now_iso(),
            ),
        )
        conn.commit()
        cas_job_status(
            conn,
            job_id,
            ("running",),
            "succeeded",
            phase="done",
            progress=1.0,
            result={"exportId": export_id, "output": str(dest), "durationMs": out_probe.duration_ms},
        )
        if on_progress:
            on_progress(1.0, "done")
        return job_id
    except RenderError as exc:
        if partial.exists():
            try:
                partial.unlink()
            except OSError:
                pass
        status = "cancelled" if exc.code == "CANCELLED" else "failed"
        cas_job_status(
            conn,
            job_id,
            ("running", "cancel_requested", "queued"),
            status,
            error_code=exc.code,
            error_message=str(exc),
            progress=0.0 if status == "cancelled" else None,
        )
        raise
    except Exception as exc:
        if partial.exists():
            try:
                partial.unlink()
            except OSError:
                pass
        cas_job_status(
            conn,
            job_id,
            ("running", "cancel_requested", "queued"),
            "failed",
            error_code="RENDER_FAILED",
            error_message=str(exc),
        )
        raise
    finally:
        shutil.rmtree(job_tmp, ignore_errors=True)
