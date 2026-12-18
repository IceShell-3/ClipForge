from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path
from typing import Any, Callable, TextIO

from clipforge.analysis.pipeline import start_analysis
from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.doctor import run_doctor
from clipforge.editing.draft import create_draft
from clipforge.editing.edl import EdlError
from clipforge.editing.ops import (
    remove_clip,
    reorder_clips,
    restore_interval,
    set_lock,
    split_clip,
    trim_clip,
)
from clipforge.billing.stripe_test import (
    StripeTestError,
    create_test_checkout_session,
    redeem_test_checkout_session,
    stripe_test_status,
)
from clipforge.entitlement import (
    EntitlementError,
    activate_local_grant,
    clear_local_grant,
    load_entitlement,
)
from clipforge.media.render import RenderError, render_revision
from clipforge.projects import (
    ProjectError,
    activate_revision,
    commit_edited_edl,
    create_project,
    get_asset_for_project,
    get_edl,
    get_job,
    get_project,
    import_asset,
    mark_interrupted_jobs,
    request_cancel,
)
from clipforge.protocol import PROTOCOL_VERSION
from clipforge.security.paths import PathSecurityError, ensure_local_filesystem_path
from clipforge.security.redact import redact_text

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
        "error": {"code": code, "message": redact_text(message), "retryable": retryable},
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
    try:
        return ensure_local_filesystem_path(text, must_exist=False)
    except PathSecurityError as exc:
        raise ProtocolError("ACCESS_DENIED", str(exc)) from exc
    except OSError as exc:
        raise ProtocolError("INVALID_INPUT", f"Invalid path for {label}.") from exc


class WorkerSession:
    def __init__(self, settings: EngineSettings | None = None):
        self.settings = settings or EngineSettings.load()
        self.settings.ensure_directories()
        self.conn = connect(self.settings.db_path)
        migrate(self.conn, db_path=self.settings.db_path)
        mark_interrupted_jobs(self.conn)
        self._seq = 0
        self._read_grants: dict[str, Path] = {}
        self._write_grants: dict[str, Path] = {}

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
        self._read_grants[grant_id] = path
        return grant_id

    def issue_write_grant(self, path: Path) -> str:
        from clipforge.util import new_id

        parent = path.parent
        if not parent.exists() or not parent.is_dir():
            raise ProtocolError("NOT_FOUND", "Parent directory not found for write grant.")
        grant_id = new_id()
        self._write_grants[grant_id] = path
        return grant_id

    def resolve_read_grant(self, grant_id: str) -> Path:
        path = self._read_grants.get(grant_id)
        if path is None:
            raise ProtocolError("ACCESS_DENIED", "Unknown or expired read grant.")
        return path

    def resolve_write_grant(self, grant_id: str) -> Path:
        path = self._write_grants.get(grant_id)
        if path is None:
            raise ProtocolError("ACCESS_DENIED", "Unknown or expired write grant.")
        return path

    def _asset_context(self, project_id: str) -> tuple[Any, dict[str, Any]]:
        asset = get_asset_for_project(self.conn, project_id)
        if asset is None:
            raise ProtocolError("INVALID_INPUT", "Import an asset before editing.")
        return asset, {
            "project_id": project_id,
            "asset_id": asset["id"],
            "fingerprint": asset["fingerprint"],
            "duration_ms": int(asset["duration_ms"]),
        }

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
        except EdlError as exc:
            return _err(req_id, "INVALID_INPUT", str(exc))
        except EntitlementError as exc:
            return _err(req_id, exc.code, str(exc))
        except StripeTestError as exc:
            return _err(req_id, exc.code, str(exc))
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

        if method == "grant.writeFile":
            path = _require_local_path(str(params.get("path") or ""), label="path")
            grant_id = self.issue_write_grant(path)
            return {"writeGrantId": grant_id, "path": str(path)}

        if method == "asset.import":
            project_id = str(params.get("projectId") or "")
            grant_id = str(params.get("readGrantId") or "")
            path = self.resolve_read_grant(grant_id)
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

        if method == "entitlement.get":
            return load_entitlement(self.settings).to_dict()

        if method == "entitlement.activateLocal":
            confirmation = str(params.get("confirmation") or "")
            days = params.get("daysValid")
            return activate_local_grant(
                self.settings,
                confirmation=confirmation,
                days_valid=int(days) if days is not None else None,
            ).to_dict()

        if method == "entitlement.clearLocal":
            return clear_local_grant(self.settings).to_dict()

        if method == "entitlement.stripeTestStatus":
            return stripe_test_status()

        if method == "entitlement.createStripeTestCheckout":
            return create_test_checkout_session()

        if method == "entitlement.redeemStripeTestSession":
            session_id = str(params.get("sessionId") or "")
            return redeem_test_checkout_session(self.settings, session_id).to_dict()

        if method == "draft.start":
            project_id = str(params.get("projectId") or "")
            run_id = str(params.get("runId") or "")
            preset = str(params.get("preset") or "balanced")
            target_min = params.get("targetMinMs")
            target_max = params.get("targetMaxMs")
            return create_draft(
                self.conn,
                project_id,
                run_id=run_id,
                preset=preset,
                target_min_ms=int(target_min) if target_min is not None else None,
                target_max_ms=int(target_max) if target_max is not None else None,
                settings=self.settings,
            )

        if method == "edl.get":
            project_id = str(params.get("projectId") or "")
            project = get_project(self.conn, project_id)
            revision = params.get("revision")
            if revision is None:
                if not project["active_revision"]:
                    raise ProtocolError("NOT_FOUND", "No active EDL revision.")
                revision = int(project["active_revision"])
            else:
                revision = int(revision)
            edl = get_edl(self.conn, project_id, revision)
            return {
                "revision": revision,
                "activeRevision": project["active_revision"],
                "edl": edl,
            }

        if method == "edl.commit":
            project_id = str(params.get("projectId") or "")
            base_revision = int(params.get("baseRevision"))
            reason = str(params.get("reason") or "manual")
            edl = params.get("edl")
            if not isinstance(edl, dict):
                raise ProtocolError("INVALID_INPUT", "edl object is required.")
            revision = commit_edited_edl(
                self.conn, project_id, edl, reason, base_revision=base_revision
            )
            return {"revision": revision}

        if method == "edl.activate":
            project_id = str(params.get("projectId") or "")
            target = int(params.get("targetRevision"))
            expected = params.get("expectedActiveRevision")
            activated = activate_revision(
                self.conn,
                project_id,
                target,
                expected_active_revision=int(expected) if expected is not None else None,
            )
            return {"revision": activated}

        if method == "edl.applyOp":
            project_id = str(params.get("projectId") or "")
            base_revision = int(params.get("baseRevision"))
            op = str(params.get("op") or "")
            project = get_project(self.conn, project_id)
            if project["active_revision"] != base_revision:
                raise ProjectError("CONFLICT: active revision changed.")
            _asset, ctx = self._asset_context(project_id)
            edl = get_edl(self.conn, project_id, base_revision)
            if op == "split":
                edited = split_clip(
                    edl,
                    str(params.get("clipId") or ""),
                    int(params["atSourceMs"]),
                    **ctx,
                )
                reason = "split"
            elif op == "trim":
                edited = trim_clip(
                    edl,
                    str(params.get("clipId") or ""),
                    source_in_ms=int(params["sourceInMs"]) if "sourceInMs" in params else None,
                    source_out_ms=int(params["sourceOutMs"]) if "sourceOutMs" in params else None,
                    **ctx,
                )
                reason = "trim"
            elif op == "remove":
                edited = remove_clip(edl, str(params.get("clipId") or ""), **ctx)
                reason = "remove"
            elif op == "restore":
                edited = restore_interval(
                    edl,
                    source_in_ms=int(params["sourceInMs"]),
                    source_out_ms=int(params["sourceOutMs"]),
                    **ctx,
                )
                reason = "restore"
            elif op == "reorder":
                ids = params.get("orderedIds")
                if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
                    raise ProtocolError("INVALID_INPUT", "orderedIds string array required.")
                edited = reorder_clips(edl, ids, **ctx)
                reason = "reorder"
            elif op == "lock":
                edited = set_lock(
                    edl,
                    str(params.get("clipId") or ""),
                    bool(params.get("locked")),
                    **ctx,
                )
                reason = "lock"
            else:
                raise ProtocolError("INVALID_INPUT", f"Unknown edit op: {op}")
            revision = commit_edited_edl(
                self.conn, project_id, edited, reason, base_revision=base_revision
            )
            return {"revision": revision, "edl": get_edl(self.conn, project_id, revision)}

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
            overwrite = bool(params.get("overwriteConfirmed") or params.get("overwrite", False))
            grant_id = str(params.get("saveGrantId") or "").strip()
            if grant_id:
                output = self.resolve_write_grant(grant_id)
            else:
                # Legacy/tests may pass a resolved path; host UI must use saveGrantId.
                output = _require_local_path(str(params.get("outputPath") or ""), label="outputPath")
            job_id = render_revision(
                self.conn,
                self.settings,
                project_id,
                revision,
                preset,
                output,
                overwrite=overwrite,
            )
            return {"jobId": job_id, "outputPath": str(output)}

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
