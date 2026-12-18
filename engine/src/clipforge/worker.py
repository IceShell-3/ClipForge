from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any, Callable, TextIO

from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.doctor import run_doctor
from clipforge.editing.draft import create_draft
from clipforge.analysis.pipeline import start_analysis
from clipforge.media.render import RenderError, render_revision
from clipforge.projects import (
    ProjectError,
    create_project,
    get_job,
    get_project,
    import_asset,
    request_cancel,
)
from clipforge.protocol import PROTOCOL_VERSION

MAX_LINE_BYTES = 1_000_000

ErrorHandler = Callable[[str, dict[str, Any]], dict[str, Any]]


class ProtocolError(ValueError):
    def __init__(self, code: str, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


def _ok(req_id: str | None, result: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"v": PROTOCOL_VERSION, "ok": True, "result": result}
    if req_id is not None:
        body["id"] = req_id
    return body


def _err(req_id: str | None, code: str, message: str, *, retryable: bool = False) -> dict[str, Any]:
    body: dict[str, Any] = {
        "v": PROTOCOL_VERSION,
        "ok": False,
        "error": {"code": code, "message": message, "retryable": retryable},
    }
    if req_id is not None:
        body["id"] = req_id
    return body


def _event(name: str, seq: int, data: dict[str, Any]) -> dict[str, Any]:
    return {"v": PROTOCOL_VERSION, "event": name, "seq": seq, "data": data}


def _require_local_path(raw: str, *, label: str) -> Path:
    text = (raw or "").strip()
    if not text:
        raise ProtocolError("INVALID_INPUT", f"{label} is required.")
    lower = text.lower()
    if "://" in text and not lower.startswith("file:"):
        raise ProtocolError("ACCESS_DENIED", "Network URLs are not allowed.")
    path = Path(text).expanduser()
    # Reject path traversal attempts that escape via .. when later joined — resolve and check.
    try:
        resolved = path.resolve()
    except OSError as exc:
        raise ProtocolError("INVALID_INPUT", f"Invalid path for {label}.") from exc
    return resolved


class WorkerSession:
    def __init__(self, settings: EngineSettings | None = None):
        self.settings = settings or EngineSettings.load()
        self.settings.ensure_directories()
        self.conn = connect(self.settings.db_path)
        migrate(self.conn)
        self._seq = 0
        self._grants: dict[str, Path] = {}

    def close(self) -> None:
        self.conn.close()

    def next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def issue_read_grant(self, path: Path) -> str:
        from clipforge.util import new_id

        if not path.is_file():
            raise ProtocolError("NOT_FOUND", "File not found for read grant.")
        grant_id = new_id()
        self._grants[grant_id] = path
        return grant_id

    def resolve_grant(self, grant_id: str) -> Path:
        path = self._grants.get(grant_id)
        if path is None:
            raise ProtocolError("ACCESS_DENIED", "Unknown or expired file grant.")
        return path

    def handle(self, message: dict[str, Any], emit: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        req_id = message.get("id")
        if not isinstance(req_id, str) or not req_id.strip():
            return _err(None, "INVALID_INPUT", "Request id is required.")
        if message.get("v") != PROTOCOL_VERSION:
            return _err(req_id, "PROTOCOL_MISMATCH", f"Unsupported protocol version {message.get('v')}.")
        method = message.get("method")
        if not isinstance(method, str) or not method.strip():
            return _err(req_id, "INVALID_INPUT", "method is required.")
        params = message.get("params") or {}
        if not isinstance(params, dict):
            return _err(req_id, "INVALID_INPUT", "params must be an object.")

        try:
            result = self._dispatch(method, params, emit)
            return _ok(req_id, result)
        except ProtocolError as exc:
            return _err(req_id, exc.code, str(exc), retryable=exc.retryable)
        except ProjectError as exc:
            code = "CONFLICT" if str(exc).startswith("CONFLICT") else "INVALID_INPUT"
            return _err(req_id, code, str(exc))
        except RenderError as exc:
            return _err(req_id, exc.code, str(exc))
        except FileNotFoundError as exc:
            return _err(req_id, "NOT_FOUND", str(exc))
        except Exception as exc:
            print(traceback.format_exc(), file=sys.stderr)
            return _err(req_id, "WORKER_EXITED", f"Internal worker error: {exc}")

    def _dispatch(
        self,
        method: str,
        params: dict[str, Any],
        emit: Callable[[dict[str, Any]], None],
    ) -> Any:
        if method == "system.doctor":
            return run_doctor(self.settings)

        if method == "project.create":
            name = str(params.get("name") or "").strip()
            if not name:
                raise ProtocolError("INVALID_INPUT", "name is required.")
            return {"projectId": create_project(self.conn, name)}

        if method == "project.get":
            project_id = str(params.get("projectId") or "")
            row = get_project(self.conn, project_id)
            return {
                "id": row["id"],
                "name": row["name"],
                "activeRevision": row["active_revision"],
                "createdAt": row["created_at"],
                "updatedAt": row["updated_at"],
            }

        if method == "project.list":
            rows = self.conn.execute(
                "SELECT id, name, active_revision, created_at, updated_at FROM projects ORDER BY updated_at DESC LIMIT 100"
            ).fetchall()
            return {
                "projects": [
                    {
                        "id": r["id"],
                        "name": r["name"],
                        "activeRevision": r["active_revision"],
                        "createdAt": r["created_at"],
                        "updatedAt": r["updated_at"],
                    }
                    for r in rows
                ]
            }

        if method == "grant.readFile":
            path = _require_local_path(str(params.get("path") or ""), label="path")
            grant_id = self.issue_read_grant(path)
            return {"readGrantId": grant_id, "path": str(path)}

        if method == "asset.import":
            project_id = str(params.get("projectId") or "")
            grant_id = str(params.get("readGrantId") or "")
            path = self.resolve_grant(grant_id)
            asset_id = import_asset(self.conn, self.settings, project_id, path)
            return {"assetId": asset_id}

        if method == "analysis.start":
            project_id = str(params.get("projectId") or "")
            speech = bool(params.get("speech", False))

            def on_progress(progress: float, phase: str) -> None:
                emit(
                    _event(
                        "job.progress",
                        self.next_seq(),
                        {"phase": phase, "progress": progress, "projectId": project_id},
                    )
                )

            result = start_analysis(
                self.conn,
                self.settings,
                project_id,
                speech=speech,
                on_progress=on_progress,
            )
            return result

        if method == "draft.start":
            project_id = str(params.get("projectId") or "")
            run_id = str(params.get("runId") or "")
            preset = str(params.get("preset") or "balanced")
            return create_draft(self.conn, project_id, run_id=run_id, preset=preset)

        if method == "job.get":
            job_id = str(params.get("jobId") or "")
            job = get_job(self.conn, job_id)
            return {
                "id": job["id"],
                "type": job["type"],
                "status": job["status"],
                "phase": job["phase"],
                "progress": job["progress"],
                "errorCode": job["error_code"],
                "errorMessage": job["error_message"],
                "resultJson": job["result_json"],
            }

        if method == "job.cancel":
            job_id = str(params.get("jobId") or "")
            job = request_cancel(self.conn, job_id)
            return {"id": job["id"], "status": job["status"]}

        if method == "render.start":
            project_id = str(params.get("projectId") or "")
            revision = int(params.get("revision"))
            preset = str(params.get("preset") or "1080p30")
            output = _require_local_path(str(params.get("outputPath") or ""), label="outputPath")
            overwrite = bool(params.get("overwrite", False))
            job_id = render_revision(
                self.conn,
                self.settings,
                project_id,
                revision,
                preset,
                output,
                overwrite=overwrite,
            )
            return {"jobId": job_id}

        raise ProtocolError("INVALID_INPUT", f"Unknown method: {method}")


def parse_line(raw: str) -> dict[str, Any]:
    if len(raw.encode("utf-8")) > MAX_LINE_BYTES:
        raise ProtocolError("INVALID_INPUT", "Payload exceeds size limit.")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ProtocolError("INVALID_INPUT", "Malformed JSON.") from exc
    if not isinstance(data, dict):
        raise ProtocolError("INVALID_INPUT", "Message must be a JSON object.")
    return data


def run_worker(
    stdin: TextIO[str] = sys.stdin,
    stdout: TextIO[str] = sys.stdout,
    settings: EngineSettings | None = None,
) -> int:
    session = WorkerSession(settings)
    def emit(message: dict[str, Any]) -> None:
        stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
        stdout.flush()

    try:
        for line in stdin:
            text = line.strip()
            if not text:
                continue
            try:
                message = parse_line(text)
            except ProtocolError as exc:
                emit(_err(None, exc.code, str(exc)))
                continue
            # Events may be emitted during handle.
            response = session.handle(message, emit)
            emit(response)
        return 0
    finally:
        session.close()
