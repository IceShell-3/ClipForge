from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from clipforge.config import EngineSettings
from clipforge.editing.edl import EdlError, load_edl_file, validate_edl
from clipforge.media.fingerprint import fingerprint_file
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.probe import ProbeError, assert_local_media_path, probe_media
from clipforge.util import new_id, utc_now_iso


class ProjectError(ValueError):
    """Domain error for project/asset/job operations."""


def create_project(conn: sqlite3.Connection, name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise ProjectError("Project name is required.")
    project_id = new_id()
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO projects(id, name, created_at, updated_at, active_revision, settings_json)
        VALUES (?, ?, ?, ?, NULL, '{}')
        """,
        (project_id, cleaned, now, now),
    )
    conn.commit()
    return project_id


def get_project(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise ProjectError("Project not found.")
    return row


def get_asset_for_project(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM assets WHERE project_id = ?", (project_id,)).fetchone()


def import_asset(
    conn: sqlite3.Connection,
    settings: EngineSettings,
    project_id: str,
    source_path: str | Path,
    audio_stream_index: int | None = None,
) -> str:
    get_project(conn, project_id)
    existing = get_asset_for_project(conn, project_id)
    if existing is not None:
        raise ProjectError("This project already has an imported asset.")

    path = assert_local_media_path(Path(source_path))
    before = fingerprint_file(path)

    ffprobe = detect_binary(settings.ffprobe_path, "ffprobe")
    if not ffprobe.available or not ffprobe.path:
        raise ProjectError("ffprobe is not available.")
    try:
        probe = probe_media(ffprobe.path, path)
    except ProbeError as exc:
        raise ProjectError(str(exc)) from exc

    after = fingerprint_file(path)
    if after.token != before.token:
        raise ProjectError("Source file changed during import.")

    chosen_audio = audio_stream_index if audio_stream_index is not None else probe.audio_stream_index
    asset_id = new_id()
    conn.execute(
        """
        INSERT INTO assets(
          id, project_id, source_path, fingerprint, size_bytes, mtime_ns,
          duration_ms, probe_json, audio_stream_index, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            asset_id,
            project_id,
            str(path),
            before.token,
            before.size_bytes,
            before.mtime_ns,
            probe.duration_ms,
            json.dumps(probe.raw),
            chosen_audio,
            utc_now_iso(),
        ),
    )
    conn.execute(
        "UPDATE projects SET updated_at = ? WHERE id = ?",
        (utc_now_iso(), project_id),
    )
    conn.commit()
    return asset_id


def commit_edl(
    conn: sqlite3.Connection,
    project_id: str,
    edl_data: dict[str, Any],
    reason: str,
    *,
    base_revision: int | None = None,
) -> int:
    project = get_project(conn, project_id)
    asset = get_asset_for_project(conn, project_id)
    if asset is None:
        raise ProjectError("Import an asset before committing an EDL.")

    try:
        edl = validate_edl(
            edl_data,
            project_id=project_id,
            asset_id=asset["id"],
            fingerprint=asset["fingerprint"],
            duration_ms=int(asset["duration_ms"]),
        )
    except EdlError as exc:
        raise ProjectError(str(exc)) from exc

    row = conn.execute(
        "SELECT COALESCE(MAX(revision), 0) AS m FROM edl_revisions WHERE project_id = ?",
        (project_id,),
    ).fetchone()
    next_revision = int(row["m"]) + 1
    parent = base_revision
    if parent is None and next_revision > 1:
        parent = int(project["active_revision"] or next_revision - 1)
    if parent is not None:
        parent_row = conn.execute(
            "SELECT 1 FROM edl_revisions WHERE project_id = ? AND revision = ?",
            (project_id, parent),
        ).fetchone()
        if parent_row is None:
            raise ProjectError("base_revision does not exist.")

    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO edl_revisions(
          project_id, revision, parent_revision, schema_version, edl_json, reason, created_at
        ) VALUES (?, ?, ?, 1, ?, ?, ?)
        """,
        (project_id, next_revision, parent, json.dumps(edl), reason.strip() or "manual", now),
    )
    conn.execute(
        "UPDATE projects SET active_revision = ?, updated_at = ? WHERE id = ?",
        (next_revision, now, project_id),
    )
    conn.commit()
    return next_revision


def commit_edl_file(
    conn: sqlite3.Connection,
    project_id: str,
    edl_path: Path,
    reason: str = "manual",
) -> int:
    try:
        data = load_edl_file(edl_path)
    except EdlError as exc:
        raise ProjectError(str(exc)) from exc
    return commit_edl(conn, project_id, data, reason)


def get_edl(conn: sqlite3.Connection, project_id: str, revision: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT edl_json FROM edl_revisions WHERE project_id = ? AND revision = ?",
        (project_id, revision),
    ).fetchone()
    if row is None:
        raise ProjectError("EDL revision not found.")
    return json.loads(row["edl_json"])


def create_job(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    job_type: str,
    input_obj: dict[str, Any],
) -> str:
    get_project(conn, project_id)
    job_id = new_id()
    conn.execute(
        """
        INSERT INTO jobs(
          id, project_id, type, status, phase, progress, input_json, created_at
        ) VALUES (?, ?, ?, 'queued', NULL, 0, ?, ?)
        """,
        (job_id, project_id, job_type, json.dumps(input_obj), utc_now_iso()),
    )
    conn.commit()
    return job_id


def get_job(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        raise ProjectError("Job not found.")
    return row


def cas_job_status(
    conn: sqlite3.Connection,
    job_id: str,
    expected: tuple[str, ...],
    new_status: str,
    *,
    phase: str | None = None,
    progress: float | None = None,
    result: dict[str, Any] | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> bool:
    fields = ["status = ?"]
    values: list[Any] = [new_status]
    if phase is not None:
        fields.append("phase = ?")
        values.append(phase)
    if progress is not None:
        fields.append("progress = ?")
        values.append(progress)
    if result is not None:
        fields.append("result_json = ?")
        values.append(json.dumps(result))
    if error_code is not None:
        fields.append("error_code = ?")
        values.append(error_code)
    if error_message is not None:
        fields.append("error_message = ?")
        values.append(error_message)
    if new_status == "running":
        fields.append("started_at = COALESCE(started_at, ?)")
        values.append(utc_now_iso())
    if new_status in {"succeeded", "failed", "cancelled", "interrupted"}:
        fields.append("ended_at = ?")
        values.append(utc_now_iso())
    placeholders = ",".join("?" for _ in expected)
    values.extend([job_id, *expected])
    cur = conn.execute(
        f"UPDATE jobs SET {', '.join(fields)} WHERE id = ? AND status IN ({placeholders})",
        values,
    )
    conn.commit()
    return cur.rowcount == 1


def activate_revision(
    conn: sqlite3.Connection,
    project_id: str,
    target_revision: int,
    *,
    expected_active_revision: int | None = None,
) -> int:
    project = get_project(conn, project_id)
    if expected_active_revision is not None and project["active_revision"] != expected_active_revision:
        raise ProjectError("CONFLICT: active revision changed.")
    row = conn.execute(
        "SELECT 1 FROM edl_revisions WHERE project_id = ? AND revision = ?",
        (project_id, target_revision),
    ).fetchone()
    if row is None:
        raise ProjectError("EDL revision not found.")
    conn.execute(
        "UPDATE projects SET active_revision = ?, updated_at = ? WHERE id = ?",
        (target_revision, utc_now_iso(), project_id),
    )
    conn.commit()
    return target_revision


def commit_edited_edl(
    conn: sqlite3.Connection,
    project_id: str,
    edl_data: dict[str, Any],
    reason: str,
    *,
    base_revision: int,
) -> int:
    """Commit a new revision from an edited EDL with optimistic concurrency on base."""
    project = get_project(conn, project_id)
    if project["active_revision"] != base_revision:
        raise ProjectError("CONFLICT: active revision changed.")
    return commit_edl(conn, project_id, edl_data, reason, base_revision=base_revision)


def export_edl_json(conn: sqlite3.Connection, project_id: str, revision: int, path: Path) -> Path:
    edl = get_edl(conn, project_id, revision)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(edl, indent=2), encoding="utf-8")
    return path


def request_cancel(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
    job = get_job(conn, job_id)
    if job["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
        raise ProjectError("This job is already finished.")
    if job["status"] == "queued":
        cas_job_status(conn, job_id, ("queued",), "cancelled")
    else:
        cas_job_status(conn, job_id, ("running", "cancel_requested"), "cancel_requested")
    return get_job(conn, job_id)


def mark_interrupted_jobs(conn: sqlite3.Connection) -> int:
    """On worker/host start, mark leftover running jobs interrupted without touching exports/sources."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE jobs
        SET status = 'interrupted',
            ended_at = ?,
            error_code = COALESCE(error_code, 'WORKER_EXITED'),
            error_message = COALESCE(error_message, 'Recovered after unexpected worker stop')
        WHERE status IN ('running', 'cancel_requested')
        """,
        (now,),
    )
    conn.commit()
    return int(cur.rowcount)
