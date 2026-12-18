from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

from clipforge.analysis import FEATURE_SCHEMA_VERSION
from clipforge.analysis.audio import extract_audio_windows
from clipforge.analysis.features import merge_feature_windows
from clipforge.analysis.speech import get_registered_model, transcribe_optional
from clipforge.analysis.vision import extract_vision_windows
from clipforge.config import EngineSettings
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fingerprint import fingerprint_file
from clipforge.projects import (
    ProjectError,
    cas_job_status,
    create_job,
    get_asset_for_project,
    get_job,
    get_project,
)
from clipforge.util import new_id, utc_now_iso


def _config_hash(config: dict[str, Any]) -> str:
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def default_analysis_config(*, speech: bool) -> dict[str, Any]:
    return {
        "window_ms": 2000,
        "audio": {"sample_rate": 16000},
        "vision": {"fps": 1, "width": 320, "height": 180},
        "speech": {"enabled": speech, "language": "en"},
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
    }


def find_reusable_run(
    conn: sqlite3.Connection,
    *,
    asset_id: str,
    fingerprint: str,
    config_hash: str,
) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT * FROM analysis_runs
        WHERE asset_id = ?
          AND source_fingerprint = ?
          AND config_hash = ?
          AND status = 'complete'
        ORDER BY rowid DESC
        LIMIT 1
        """,
        (asset_id, fingerprint, config_hash),
    ).fetchone()


def get_analysis_run(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise ProjectError("Analysis run not found.")
    return row


def list_feature_windows(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT start_ms, end_ms, signals_json FROM feature_windows WHERE run_id = ? ORDER BY start_ms",
        (run_id,),
    ).fetchall()
    return [
        {
            "start_ms": int(r["start_ms"]),
            "end_ms": int(r["end_ms"]),
            "signals": json.loads(r["signals_json"]),
        }
        for r in rows
    ]


def list_transcript_segments(conn: sqlite3.Connection, run_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, start_ms, end_ms, text, words_json, confidence
        FROM transcript_segments WHERE run_id = ? ORDER BY start_ms
        """,
        (run_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "start_ms": int(r["start_ms"]),
            "end_ms": int(r["end_ms"]),
            "text": r["text"],
            "words": json.loads(r["words_json"]) if r["words_json"] else None,
            "confidence": r["confidence"],
        }
        for r in rows
    ]


def start_analysis(
    conn: sqlite3.Connection,
    settings: EngineSettings,
    project_id: str,
    *,
    speech: bool = False,
    should_cancel: Callable[[], bool] | None = None,
    on_progress: Callable[[float, str], None] | None = None,
) -> dict[str, Any]:
    get_project(conn, project_id)
    asset = get_asset_for_project(conn, project_id)
    if asset is None:
        raise ProjectError("Import an asset before analysis.")

    source = Path(asset["source_path"])
    if not source.is_file():
        raise ProjectError("Source file is missing. Relink before analysis.")
    fp = fingerprint_file(source)
    if fp.token != asset["fingerprint"]:
        raise ProjectError("Source file changed since import.")

    config = default_analysis_config(speech=speech)
    model_row = get_registered_model(conn) if speech else None
    model_manifest = {
        "speech_requested": speech,
        "speech_model_path": model_row["local_path"] if model_row else None,
        "speech_revision": model_row["revision"] if model_row else None,
    }
    config["model_manifest"] = model_manifest
    config_hash = _config_hash(config)

    reusable = find_reusable_run(
        conn,
        asset_id=asset["id"],
        fingerprint=fp.token,
        config_hash=config_hash,
    )
    if reusable is not None:
        return {
            "runId": reusable["id"],
            "jobId": reusable["job_id"],
            "cached": True,
            "status": "complete",
        }

    ffmpeg = detect_binary(settings.ffmpeg_path, "ffmpeg")
    if not ffmpeg.available or not ffmpeg.path:
        raise ProjectError("ffmpeg is not available.")

    job_id = create_job(
        conn,
        project_id=project_id,
        job_type="analyze",
        input_obj={"speech": speech, "config_hash": config_hash},
    )
    run_id = new_id()
    conn.execute(
        """
        INSERT INTO analysis_runs(
          id, asset_id, job_id, source_fingerprint, config_hash,
          model_manifest_json, feature_schema_version, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'running')
        """,
        (
            run_id,
            asset["id"],
            job_id,
            fp.token,
            config_hash,
            json.dumps(model_manifest),
            FEATURE_SCHEMA_VERSION,
        ),
    )
    conn.commit()
    cas_job_status(conn, job_id, ("queued",), "running", phase="audio", progress=0.05)

    def cancelled() -> bool:
        if should_cancel and should_cancel():
            return True
        return get_job(conn, job_id)["status"] == "cancel_requested"

    try:
        duration_ms = int(asset["duration_ms"])
        audio_index = asset["audio_stream_index"]

        if on_progress:
            on_progress(0.1, "audio")
        audio_windows = extract_audio_windows(
            ffmpeg_path=ffmpeg.path,
            source=source,
            duration_ms=duration_ms,
            audio_stream_index=audio_index,
            should_cancel=cancelled,
        )
        cas_job_status(conn, job_id, ("running", "cancel_requested"), "running", phase="vision", progress=0.35)

        if cancelled():
            raise RuntimeError("CANCELLED")
        if on_progress:
            on_progress(0.4, "vision")
        vision_windows = extract_vision_windows(
            ffmpeg_path=ffmpeg.path,
            source=source,
            duration_ms=duration_ms,
            should_cancel=cancelled,
        )
        cas_job_status(conn, job_id, ("running", "cancel_requested"), "running", phase="speech", progress=0.65)

        transcript: list[dict[str, Any]] = []
        if speech and audio_index is not None:
            if cancelled():
                raise RuntimeError("CANCELLED")
            if on_progress:
                on_progress(0.7, "speech")
            model_path = Path(model_row["local_path"]) if model_row else None
            speech_result = transcribe_optional(
                source=source,
                model_path=model_path,
                should_cancel=cancelled,
            )
            transcript = speech_result.segments
            model_manifest["speech_detail"] = speech_result.detail
            model_manifest["speech_ran"] = speech_result.available
        else:
            model_manifest["speech_ran"] = False
            model_manifest["speech_detail"] = (
                "Speech skipped (disabled or no audio)."
                if not speech or audio_index is None
                else None
            )

        if cancelled():
            raise RuntimeError("CANCELLED")
        if on_progress:
            on_progress(0.85, "features")
        cas_job_status(conn, job_id, ("running", "cancel_requested"), "running", phase="features", progress=0.85)

        windows = merge_feature_windows(
            duration_ms=duration_ms,
            audio_windows=audio_windows,
            vision_windows=vision_windows,
            transcript_segments=transcript,
        )

        # Persist
        for seg in transcript:
            conn.execute(
                """
                INSERT INTO transcript_segments(id, run_id, start_ms, end_ms, text, words_json, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    seg["id"],
                    run_id,
                    seg["start_ms"],
                    seg["end_ms"],
                    seg["text"],
                    seg.get("words_json"),
                    seg.get("confidence"),
                ),
            )
        for win in windows:
            conn.execute(
                """
                INSERT INTO feature_windows(run_id, start_ms, end_ms, signals_json)
                VALUES (?, ?, ?, ?)
                """,
                (run_id, win["start_ms"], win["end_ms"], json.dumps(win["signals"])),
            )
        conn.execute(
            """
            UPDATE analysis_runs
            SET status = 'complete', model_manifest_json = ?
            WHERE id = ?
            """,
            (json.dumps(model_manifest), run_id),
        )
        conn.commit()
        cas_job_status(
            conn,
            job_id,
            ("running",),
            "succeeded",
            phase="done",
            progress=1.0,
            result={"runId": run_id, "windowCount": len(windows), "transcriptCount": len(transcript)},
        )
        if on_progress:
            on_progress(1.0, "done")
        return {"runId": run_id, "jobId": job_id, "cached": False, "status": "complete"}
    except Exception as exc:
        message = str(exc)
        code = "CANCELLED" if message == "CANCELLED" else "RENDER_FAILED"
        # Use ANALYSIS error code
        if message == "CANCELLED":
            code = "CANCELLED"
            status = "cancelled"
            run_status = "failed"
        else:
            code = "ANALYSIS_FAILED"
            status = "failed"
            run_status = "failed"
        conn.execute(
            "UPDATE analysis_runs SET status = ? WHERE id = ?",
            (run_status, run_id),
        )
        conn.commit()
        cas_job_status(
            conn,
            job_id,
            ("running", "cancel_requested", "queued"),
            status,
            error_code=code,
            error_message=message,
        )
        if message == "CANCELLED":
            raise ProjectError("Analysis cancelled.") from exc
        raise ProjectError(message) from exc
