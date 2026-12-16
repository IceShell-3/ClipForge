from __future__ import annotations

import shutil
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.security import SecurityValidationError, ensure_within_directory, sanitize_filename
from app.db.models import Clip, MediaAsset, RenderJob
from app.services.activity import record_activity
from app.services.analysis.captions import ffmpeg_subtitles_filter
from app.services.edl import ASPECT_RATIO_DIMENSIONS, build_edl_v1, persist_edl_file
from app.services.ffmpeg import get_ffmpeg_info
from app.services.reframe.ffmpeg_crop import build_follow_subject_vf
from app.services.reframe.track import load_track_file
from app.services.remotion_captions import (
    remotion_render_argv,
    run_remotion_render,
    shift_caption_cues,
    write_remotion_props,
)
from app.services.system import get_system_capabilities


def _resolve_follow_subject_track(clip: Clip, settings: Settings) -> dict | None:
    """Load a ready subject track for export, or None to fall back to center crop."""
    status = getattr(clip, "reframe_track_status", None)
    if status is not None and status != "ready":
        return None

    base = settings.reframe_dir
    path_candidates: list[Path] = []
    track_path = getattr(clip, "reframe_track_path", None)
    if track_path:
        path_candidates.append(Path(track_path))
    path_candidates.append(base / f"{clip.id}.json")

    seen: set[str] = set()
    for path in path_candidates:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        try:
            path = ensure_within_directory(base, path)
        except SecurityValidationError:
            continue
        if not path.is_file():
            continue
        try:
            track = load_track_file(path)
        except (OSError, ValueError):
            continue
        if track.get("points"):
            return track
    return None


def _build_video_filter(
    aspect_ratio: str,
    reframe_mode: str,
    caption_ass: Path | None = None,
    *,
    follow_track: dict | None = None,
    reframe_dir: Path | None = None,
    follow_clip_id: str | None = None,
) -> tuple[str, str]:
    """Return (flag, filter_spec) using safe validated dimensions."""
    w, h = ASPECT_RATIO_DIMENSIONS.get(aspect_ratio, (1080, 1920))
    captions = ffmpeg_subtitles_filter(caption_ass) if caption_ass else None
    if reframe_mode == "follow_subject" and follow_track and follow_clip_id:
        return build_follow_subject_vf(
            track=follow_track,
            aspect_ratio=aspect_ratio,
            caption_ass=caption_ass,
            reframe_dir=reframe_dir,
            clip_id=follow_clip_id,
        )
    if reframe_mode == "blur_pad":
        fc = (
            f"[0:v]split=2[bg][fg];"
            f"[bg]scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},boxblur=24:6,setsar=1[bg2];"
            f"[fg]scale={w}:{h}:force_original_aspect_ratio=decrease,setsar=1[fg2];"
            f"[bg2][fg2]overlay=(W-w)/2:(H-h)/2:shortest=1[vout]"
        )
        if captions:
            fc += f";[vout]{captions}[vcap]"
        return ("-filter_complex", fc)
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if captions:
        vf = f"{vf},{captions}"
    return ("-vf", vf)


def _encoder_args(encoder: str) -> list[str]:
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21", "-b:v", "0", "-pix_fmt", "yuv420p"]
    if encoder == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "21", "-qp_p", "22", "-pix_fmt", "yuv420p"]
    if encoder == "h264_qsv":
        return ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", "22", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"]


def _build_ffmpeg_argv(
    *,
    ffmpeg_path: str,
    source_path: Path,
    output_path: Path,
    start_time: float,
    duration: float,
    aspect_ratio: str,
    reframe_mode: str,
    encoder: str,
    has_audio: bool,
    caption_ass: Path | None = None,
    follow_track: dict | None = None,
    reframe_dir: Path | None = None,
    follow_clip_id: str | None = None,
) -> list[str]:
    flag, filter_spec = _build_video_filter(
        aspect_ratio,
        reframe_mode,
        caption_ass,
        follow_track=follow_track,
        reframe_dir=reframe_dir,
        follow_clip_id=follow_clip_id,
    )
    map_label = "[vcap]" if caption_ass and flag == "-filter_complex" else "[vout]"
    argv: list[str] = [
        ffmpeg_path,
        "-hide_banner",
        "-y",
        "-ss",
        f"{start_time:.3f}",
        "-i",
        str(source_path),
        "-t",
        f"{duration:.3f}",
        flag,
        filter_spec,
    ]
    if flag == "-filter_complex":
        argv.extend(["-map", map_label])
        if has_audio:
            argv.extend(["-map", "0:a?"])

    argv.extend(_encoder_args(encoder))
    if has_audio:
        argv.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000"])
    else:
        argv.append("-an")

    argv.extend(
        [
            "-movflags",
            "+faststart",
            "-progress",
            "pipe:1",
            "-nostats",
            str(output_path),
        ]
    )
    return argv


class RenderQueueManager:
    """Thread-backed local render queue with progress, cancellation, logs, and recovery."""

    def __init__(self, session_factory: sessionmaker[Session], settings: Settings) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._executor: ThreadPoolExecutor | None = None
        self._lock = threading.Lock()
        self._active_procs: dict[str, subprocess.Popen[str]] = {}
        self._cancelled_ids: set[str] = set()

    def start(self) -> None:
        self._settings.ensure_directories()
        self._executor = ThreadPoolExecutor(
            max_workers=self._settings.max_concurrent_renders,
            thread_name_prefix="clipforge-render",
        )
        self.recover_interrupted_jobs()

    def shutdown(self) -> None:
        with self._lock:
            for job_id, proc in list(self._active_procs.items()):
                self._cancelled_ids.add(job_id)
                try:
                    proc.terminate()
                except Exception:
                    pass
        if self._executor is not None:
            self._executor.shutdown(wait=True, cancel_futures=True)
            self._executor = None

    def recover_interrupted_jobs(self) -> dict[str, int]:
        """Mark stale 'running' jobs as retryable failures and re-enqueue 'queued' jobs."""
        recovered_failed = 0
        requeued = 0
        with self._session_factory() as db:
            running = list(db.scalars(select(RenderJob).where(RenderJob.status == "running")).all())
            for job in running:
                job.status = "failed"
                job.error_message = "Interrupted by application restart — click Retry to re-run."
                job.completed_at = datetime.now(timezone.utc)
                recovered_failed += 1

            queued = list(db.scalars(select(RenderJob).where(RenderJob.status == "queued")).all())
            queued_ids = [j.id for j in queued]
            db.commit()

        for jid in queued_ids:
            if self._executor is not None:
                self._executor.submit(self._run_job, jid)
                requeued += 1
        return {"interrupted_marked_failed": recovered_failed, "requeued": requeued}

    def enqueue(self, db: Session, *, clip: Clip, encoder_requested: str = "auto") -> RenderJob:
        source_asset = db.get(MediaAsset, clip.source_asset_id)
        if source_asset is None:
            raise ValueError("Source media asset not found")

        edl_payload = build_edl_v1(
            clip=clip,
            source_asset=source_asset,
            encoder_requested=encoder_requested,
        )
        clip.edl_json = edl_payload
        persist_edl_file(clip.id, clip.edl_version, edl_payload, self._settings)

        job = RenderJob(
            project_id=clip.project_id,
            clip_id=clip.id,
            status="queued",
            progress_pct=0.0,
            encoder_requested=encoder_requested,
            edl_version=clip.edl_version,
            edl_snapshot_json=edl_payload,
        )
        db.add(job)
        record_activity(
            db,
            event_type="render.queued",
            entity_type="render_job",
            entity_id=job.id,
            message=f"Queued vertical export for clip '{clip.title}' ({clip.aspect_ratio})",
            details={"clip_id": clip.id, "encoder_requested": encoder_requested},
        )
        db.commit()
        db.refresh(job)

        if self._executor is not None:
            self._executor.submit(self._run_job, job.id)
        return job

    def cancel(self, db: Session, job_id: str) -> RenderJob | None:
        job = db.get(RenderJob, job_id)
        if job is None:
            return None
        if job.status in ("completed", "failed", "cancelled"):
            return job

        with self._lock:
            self._cancelled_ids.add(job_id)
            proc = self._active_procs.get(job_id)
            if proc is not None:
                try:
                    proc.terminate()
                except Exception:
                    pass

        job.status = "cancelled"
        job.completed_at = datetime.now(timezone.utc)
        job.error_message = "Cancelled by user"
        record_activity(
            db,
            event_type="render.cancelled",
            entity_type="render_job",
            entity_id=job.id,
            message=f"Cancelled render job {job.id[:8]}",
        )
        db.commit()
        db.refresh(job)
        return job

    def retry(self, db: Session, job_id: str) -> RenderJob | None:
        job = db.get(RenderJob, job_id)
        if job is None:
            return None
        clip = db.get(Clip, job.clip_id)
        if clip is None:
            return None
        return self.enqueue(db, clip=clip, encoder_requested=job.encoder_requested)

    def _resolve_encoder_chain(self, requested: str) -> list[str]:
        caps = get_system_capabilities(self._settings)
        recommended = caps["encoders"]["recommended"]
        usable = set(caps["encoders"]["usable"])

        if requested == "auto":
            primary = recommended
        elif requested in usable or requested == "libx264":
            primary = requested
        else:
            primary = recommended

        chain = [primary]
        if primary != "libx264":
            chain.append("libx264")
        return chain

    def _run_job(self, job_id: str) -> None:
        with self._lock:
            if job_id in self._cancelled_ids:
                return

        with self._session_factory() as db:
            job = db.get(RenderJob, job_id)
            if job is None or job.status == "cancelled":
                return
            clip = db.get(Clip, job.clip_id)
            if clip is None:
                job.status = "failed"
                job.error_message = "Associated clip not found"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return
            asset = db.get(MediaAsset, clip.source_asset_id)
            if asset is None or not Path(asset.source_path).is_file():
                job.status = "failed"
                job.error_message = "Source media file missing on disk"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            ffmpeg_info = get_ffmpeg_info(self._settings)
            if not ffmpeg_info.available or not ffmpeg_info.path:
                job.status = "failed"
                job.error_message = "FFmpeg binary not available"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return

            safe_title = sanitize_filename(clip.title, fallback="clip")
            out_path = ensure_within_directory(
                self._settings.exports_dir,
                self._settings.exports_dir / f"{safe_title}_{job.id[:8]}.mp4",
            )
            log_path = ensure_within_directory(
                self._settings.logs_dir,
                self._settings.logs_dir / f"{job.id}.log",
            )

            job.status = "running"
            job.started_at = datetime.now(timezone.utc)
            job.log_path = str(log_path)
            job.output_path = str(out_path)
            db.commit()

            source_path = Path(asset.source_path)
            has_audio = asset.has_audio
            caption_ass = Path(clip.caption_ass_path) if clip.caption_ass_path else None
            if caption_ass is not None and not caption_ass.is_file():
                caption_ass = None
            caption_cues_json = clip.caption_cues_json
            has_generated_cues = bool(
                caption_cues_json and caption_cues_json.get("generated") is True
            )
            start_time = clip.start_time
            duration = max(0.1, clip.end_time - clip.start_time)
            aspect_ratio = clip.aspect_ratio
            reframe_mode = clip.reframe_mode
            encoder_requested = job.encoder_requested
            clip_id = clip.id
            clip_title = clip.title
            follow_track = _resolve_follow_subject_track(clip, self._settings)
            reframe_dir = self._settings.reframe_dir

        encoder_chain = self._resolve_encoder_chain(encoder_requested)
        log_lines: list[str] = []
        success = False
        used_encoder: str | None = None
        last_error = ""

        for encoder in encoder_chain:
            with self._lock:
                if job_id in self._cancelled_ids:
                    return

            argv = _build_ffmpeg_argv(
                ffmpeg_path=ffmpeg_info.path,
                source_path=source_path,
                output_path=out_path,
                start_time=start_time,
                duration=duration,
                aspect_ratio=aspect_ratio,
                reframe_mode=reframe_mode,
                encoder=encoder,
                has_audio=has_audio,
                caption_ass=None if has_generated_cues else caption_ass,
                follow_track=follow_track,
                reframe_dir=reframe_dir,
                follow_clip_id=clip_id,
            )
            log_lines.append(f"=== Attempt with encoder={encoder} ===")
            log_lines.append("CMD: " + " ".join(argv))

            t0 = time.monotonic()
            proc = subprocess.Popen(
                argv,
                shell=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            with self._lock:
                self._active_procs[job_id] = proc

            stderr_buf: list[str] = []

            def _drain_stderr():
                assert proc.stderr is not None
                for line in proc.stderr:
                    stderr_buf.append(line.rstrip("\r\n"))

            stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
            stderr_thread.start()

            last_db_update = 0.0
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if line.startswith("out_time_us="):
                    val = line.split("=", 1)[1]
                    if val.isdigit():
                        elapsed_media = int(val) / 1_000_000.0
                        pct = min(99.0, max(0.0, (elapsed_media / duration) * 100.0))
                        now = time.monotonic()
                        if now - last_db_update >= 0.25:
                            elapsed_wall = max(0.05, now - t0)
                            eta = (
                                round((elapsed_wall / (pct / 100.0)) - elapsed_wall, 1)
                                if pct > 2.0
                                else None
                            )
                            self._update_progress(job_id, round(pct, 1), eta, encoder)
                            last_db_update = now

            returncode = proc.wait()
            stderr_thread.join(timeout=5.0)
            with self._lock:
                self._active_procs.pop(job_id, None)
                was_cancelled = job_id in self._cancelled_ids

            log_lines.extend(stderr_buf[-80:])
            log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

            if was_cancelled:
                out_path.unlink(missing_ok=True)
                return

            if returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0:
                success = True
                used_encoder = encoder
                break

            last_error = f"FFmpeg exited with code {returncode} using {encoder}"
            if stderr_buf:
                last_error += f": {stderr_buf[-1]}"
            log_lines.append(f"FAILED: {last_error}")

        if success:
            caption_token = "captions=none"
            try:
                if has_generated_cues and caption_cues_json is not None:
                    caption_token = self._burn_captions_after_ffmpeg(
                        job_id=job_id,
                        log_lines=log_lines,
                        caption_cues_json=caption_cues_json,
                        clip_start_time=start_time,
                        out_path=out_path,
                        caption_ass=caption_ass,
                        ffmpeg_path=ffmpeg_info.path,
                        source_path=source_path,
                        duration=duration,
                        aspect_ratio=aspect_ratio,
                        reframe_mode=reframe_mode,
                        used_encoder=used_encoder,
                        has_audio=has_audio,
                        follow_track=follow_track,
                        reframe_dir=reframe_dir,
                        clip_id=clip_id,
                    )
                else:
                    caption_token = "captions=ass" if caption_ass else "captions=none"
            except Exception as exc:
                log_lines.append(f"Caption pipeline error: {exc}")
                try:
                    caption_token = self._ass_caption_fallback_or_none(
                        job_id=job_id,
                        log_lines=log_lines,
                        out_path=out_path,
                        caption_ass=caption_ass,
                        ffmpeg_path=ffmpeg_info.path,
                        source_path=source_path,
                        start_time=start_time,
                        duration=duration,
                        aspect_ratio=aspect_ratio,
                        reframe_mode=reframe_mode,
                        used_encoder=used_encoder,
                        has_audio=has_audio,
                        follow_track=follow_track,
                        reframe_dir=reframe_dir,
                        clip_id=clip_id,
                    )
                except Exception:
                    caption_token = "captions=none"
            log_lines.append(caption_token)
            log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

        with self._session_factory() as db:
            job = db.get(RenderJob, job_id)
            clip = db.get(Clip, clip_id)
            if job is None:
                return
            if job.status == "cancelled":
                return

            if success:
                job.status = "completed"
                job.progress_pct = 100.0
                job.eta_seconds = 0.0
                job.encoder_used = used_encoder
                job.output_path = str(out_path)
                job.error_message = None
                job.completed_at = datetime.now(timezone.utc)
                if clip is not None:
                    clip.status = "rendered"
                    clip.output_path = str(out_path)
                record_activity(
                    db,
                    event_type="render.completed",
                    entity_type="render_job",
                    entity_id=job.id,
                    message=f"Exported '{clip_title}' ({aspect_ratio}) using {used_encoder}",
                    details={"output_path": str(out_path), "encoder": used_encoder},
                )
            else:
                job.status = "failed"
                job.error_message = last_error or "Unknown FFmpeg render error"
                job.completed_at = datetime.now(timezone.utc)
                out_path.unlink(missing_ok=True)
                record_activity(
                    db,
                    event_type="render.failed",
                    entity_type="render_job",
                    entity_id=job.id,
                    message=f"Render failed for '{clip_title}': {job.error_message}",
                )
            db.commit()

    def _run_interruptible_argv(
        self,
        job_id: str,
        argv: list[str],
        *,
        stderr_tail: int = 80,
    ) -> tuple[int, list[str]]:
        proc = subprocess.Popen(
            argv,
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        with self._lock:
            self._active_procs[job_id] = proc

        stderr_buf: list[str] = []

        def _drain_stderr() -> None:
            assert proc.stderr is not None
            for line in proc.stderr:
                stderr_buf.append(line.rstrip("\r\n"))

        stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
        stderr_thread.start()
        if proc.stdout is not None:
            proc.stdout.read()

        returncode = proc.wait()
        stderr_thread.join(timeout=5.0)
        with self._lock:
            self._active_procs.pop(job_id, None)
        return returncode, stderr_buf[-stderr_tail:]

    def _burn_captions_after_ffmpeg(
        self,
        *,
        job_id: str,
        log_lines: list[str],
        caption_cues_json: dict[str, Any],
        clip_start_time: float,
        out_path: Path,
        caption_ass: Path | None,
        ffmpeg_path: str,
        source_path: Path,
        duration: float,
        aspect_ratio: str,
        reframe_mode: str,
        used_encoder: str | None,
        has_audio: bool,
        follow_track: dict | None,
        reframe_dir: Path,
        clip_id: str,
    ) -> str:
        repo_root = Path(__file__).resolve().parents[3]
        frontend_dir = repo_root / "frontend"
        width, height = ASPECT_RATIO_DIMENSIONS.get(aspect_ratio, (1080, 1920))
        shifted_cues = shift_caption_cues(caption_cues_json, clip_start_time)

        try:
            props_path = write_remotion_props(
                captions_dir=self._settings.captions_dir,
                job_id=job_id,
                cues=shifted_cues,
                clip_src=out_path,
                duration_seconds=duration,
                width=width,
                height=height,
            )
        except SecurityValidationError:
            log_lines.append("Remotion props path rejected; falling back")
            return self._ass_caption_fallback_or_none(
                job_id=job_id,
                log_lines=log_lines,
                out_path=out_path,
                caption_ass=caption_ass,
                ffmpeg_path=ffmpeg_path,
                source_path=source_path,
                start_time=clip_start_time,
                duration=duration,
                aspect_ratio=aspect_ratio,
                reframe_mode=reframe_mode,
                used_encoder=used_encoder,
                has_audio=has_audio,
                follow_track=follow_track,
                reframe_dir=reframe_dir,
                clip_id=clip_id,
            )

        remotion_out = ensure_within_directory(
            self._settings.exports_dir,
            out_path.with_name(f"{out_path.stem}.remotion.mp4"),
        )
        remotion_argv = remotion_render_argv(
            frontend_dir=frontend_dir,
            props_path=props_path,
            output_path=remotion_out,
            public_dir=out_path.parent,
        )
        if remotion_argv is None:
            log_lines.append("Remotion CLI unavailable (node or remotion-cli.js missing)")
        else:
            log_lines.append("CMD: " + " ".join(remotion_argv))
            remotion_ok, remotion_stderr = run_remotion_render(
                frontend_dir=frontend_dir,
                props_path=props_path,
                output_path=remotion_out,
                public_dir=out_path.parent,
                active_procs=self._active_procs,
                job_id=job_id,
                cancelled_ids=self._cancelled_ids,
            )
            if remotion_stderr:
                log_lines.append("=== Remotion stderr (tail) ===")
                log_lines.extend(remotion_stderr)
            if remotion_ok:
                out_path.unlink(missing_ok=True)
                shutil.move(str(remotion_out), str(out_path))
                return "captions=remotion"

        return self._ass_caption_fallback_or_none(
            job_id=job_id,
            log_lines=log_lines,
            out_path=out_path,
            caption_ass=caption_ass,
            ffmpeg_path=ffmpeg_path,
            source_path=source_path,
            start_time=clip_start_time,
            duration=duration,
            aspect_ratio=aspect_ratio,
            reframe_mode=reframe_mode,
            used_encoder=used_encoder,
            has_audio=has_audio,
            follow_track=follow_track,
            reframe_dir=reframe_dir,
            clip_id=clip_id,
        )

    def _ass_caption_fallback_or_none(
        self,
        *,
        job_id: str,
        log_lines: list[str],
        out_path: Path,
        caption_ass: Path | None,
        ffmpeg_path: str,
        source_path: Path,
        start_time: float,
        duration: float,
        aspect_ratio: str,
        reframe_mode: str,
        used_encoder: str | None,
        has_audio: bool,
        follow_track: dict | None,
        reframe_dir: Path,
        clip_id: str,
    ) -> str:
        if caption_ass is None:
            return "captions=none"
        ass_out = ensure_within_directory(
            self._settings.exports_dir,
            out_path.with_name(f"{out_path.stem}.assburn.mp4"),
        )
        ass_argv = _build_ffmpeg_argv(
            ffmpeg_path=ffmpeg_path,
            source_path=source_path,
            output_path=ass_out,
            start_time=start_time,
            duration=duration,
            aspect_ratio=aspect_ratio,
            reframe_mode=reframe_mode,
            encoder=used_encoder or "libx264",
            has_audio=has_audio,
            caption_ass=caption_ass,
            follow_track=follow_track,
            reframe_dir=reframe_dir,
            follow_clip_id=clip_id,
        )
        log_lines.append("=== ASS caption fallback ===")
        log_lines.append("CMD: " + " ".join(ass_argv))
        returncode, stderr_tail = self._run_interruptible_argv(job_id, ass_argv)
        if stderr_tail:
            log_lines.extend(stderr_tail)
        if returncode == 0 and ass_out.is_file() and ass_out.stat().st_size > 0:
            out_path.unlink(missing_ok=True)
            shutil.move(str(ass_out), str(out_path))
            return "captions=ass"
        ass_out.unlink(missing_ok=True)
        return "captions=none"

    def _update_progress(
        self, job_id: str, progress_pct: float, eta_seconds: float | None, encoder: str
    ) -> None:
        with self._session_factory() as db:
            job = db.get(RenderJob, job_id)
            if job is not None and job.status == "running":
                job.progress_pct = progress_pct
                job.eta_seconds = eta_seconds
                job.encoder_used = encoder
                db.commit()
