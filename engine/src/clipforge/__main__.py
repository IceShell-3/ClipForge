from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from clipforge import __version__
from clipforge.config import EngineSettings
from clipforge.db import connect, migrate
from clipforge.doctor import format_doctor_text, run_doctor, write_doctor_report
from clipforge.media.ffmpeg import detect_binary
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.media.render import RenderError, render_revision
from clipforge.analysis.pipeline import (
    get_analysis_run,
    list_feature_windows,
    list_transcript_segments,
    start_analysis,
)
from clipforge.analysis.speech import register_local_model
from clipforge.editing.captions import map_source_cues_to_timeline, write_srt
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
from clipforge.projects import (
    ProjectError,
    activate_revision,
    commit_edited_edl,
    commit_edl_file,
    create_project,
    export_edl_json,
    get_asset_for_project,
    get_edl,
    get_job,
    get_project,
    import_asset,
    request_cancel,
)
from clipforge.protocol import PROTOCOL_VERSION


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clipforge", description="ClipForge local media engine")
    parser.add_argument("--version", action="version", version=f"clipforge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="Report local tools, disk, encoders, and setup gaps")
    doctor.add_argument("--json", action="store_true")
    doctor.add_argument("--write", metavar="PATH")

    fixture = sub.add_parser("fixture", help="Write a tiny synthetic MP4 for tests")
    fixture.add_argument("--output", required=True)
    fixture.add_argument("--duration", type=float, default=1.0)

    sub.add_parser("protocol-version", help="Print the host/worker protocol version")
    sub.add_parser(
        "worker",
        help="Run the private host↔worker NDJSON protocol on stdin/stdout (Phase 4)",
    )

    ws = sub.add_parser("workspace", help="Workspace helpers")
    ws_sub = ws.add_subparsers(dest="workspace_command", required=True)
    ws_sub.add_parser("init", help="Create workspace directories and migrate the SQLite database")

    project = sub.add_parser("project", help="Project commands")
    project_sub = project.add_subparsers(dest="project_command", required=True)
    create = project_sub.add_parser("create", help="Create a project")
    create.add_argument("--name", required=True)

    asset = sub.add_parser("asset", help="Asset commands")
    asset_sub = asset.add_subparsers(dest="asset_command", required=True)
    imp = asset_sub.add_parser("import", help="Import one local MP4/MKV (read-only reference)")
    imp.add_argument("--project-id", required=True)
    imp.add_argument("--path", required=True)
    imp.add_argument("--audio-stream-index", type=int, default=None)

    edl = sub.add_parser("edl", help="EDL commands")
    edl_sub = edl.add_subparsers(dest="edl_command", required=True)
    commit = edl_sub.add_parser("commit", help="Validate and commit an EDL revision")
    commit.add_argument("--project-id", required=True)
    commit.add_argument("--edl", required=True)
    commit.add_argument("--reason", default="manual")
    activate = edl_sub.add_parser("activate", help="Point active revision (undo/redo)")
    activate.add_argument("--project-id", required=True)
    activate.add_argument("--revision", type=int, required=True)
    activate.add_argument("--expected-active", type=int, default=None)
    export = edl_sub.add_parser("export", help="Write EDL JSON to a file")
    export.add_argument("--project-id", required=True)
    export.add_argument("--revision", type=int, required=True)
    export.add_argument("--output", required=True)
    split = edl_sub.add_parser("split", help="Split a clip and commit a new revision")
    split.add_argument("--project-id", required=True)
    split.add_argument("--clip-id", required=True)
    split.add_argument("--at-ms", type=int, required=True)
    trim = edl_sub.add_parser("trim", help="Trim a clip and commit a new revision")
    trim.add_argument("--project-id", required=True)
    trim.add_argument("--clip-id", required=True)
    trim.add_argument("--in-ms", type=int, default=None)
    trim.add_argument("--out-ms", type=int, default=None)
    remove = edl_sub.add_parser("remove", help="Remove a clip and commit a new revision")
    remove.add_argument("--project-id", required=True)
    remove.add_argument("--clip-id", required=True)
    restore = edl_sub.add_parser("restore", help="Restore a source interval")
    restore.add_argument("--project-id", required=True)
    restore.add_argument("--in-ms", type=int, required=True)
    restore.add_argument("--out-ms", type=int, required=True)
    reorder = edl_sub.add_parser("reorder", help="Reorder clips by id list")
    reorder.add_argument("--project-id", required=True)
    reorder.add_argument("--ids", required=True, help="Comma-separated clip ids")
    lock = edl_sub.add_parser("lock", help="Lock or unlock a clip")
    lock.add_argument("--project-id", required=True)
    lock.add_argument("--clip-id", required=True)
    lock.add_argument("--locked", choices=["true", "false"], required=True)

    draft = sub.add_parser("draft", help="Deterministic draft from an analysis run")
    draft_sub = draft.add_subparsers(dest="draft_command", required=True)
    d_start = draft_sub.add_parser("start", help="Create a draft EDL revision")
    d_start.add_argument("--project-id", required=True)
    d_start.add_argument("--run-id", required=True)
    d_start.add_argument("--preset", default="balanced")
    d_start.add_argument("--target-min-ms", type=int, default=None)
    d_start.add_argument("--target-max-ms", type=int, default=None)

    captions = sub.add_parser("captions", help="Caption mapping helpers")
    captions_sub = captions.add_subparsers(dest="captions_command", required=True)
    srt = captions_sub.add_parser("srt", help="Map EDL source cues to timeline and write SRT")
    srt.add_argument("--project-id", required=True)
    srt.add_argument("--revision", type=int, required=True)
    srt.add_argument("--output", required=True)

    render = sub.add_parser("render", help="Render a pinned EDL revision")
    render.add_argument("--project-id", required=True)
    render.add_argument("--revision", type=int, required=True)
    render.add_argument("--preset", default="1080p30")
    render.add_argument("--output", required=True)
    render.add_argument("--overwrite", action="store_true")

    job = sub.add_parser("job", help="Job commands")
    job_sub = job.add_subparsers(dest="job_command", required=True)
    job_get = job_sub.add_parser("get", help="Show job status")
    job_get.add_argument("--job-id", required=True)
    job_cancel = job_sub.add_parser("cancel", help="Request job cancellation")
    job_cancel.add_argument("--job-id", required=True)

    analysis = sub.add_parser("analysis", help="Local analysis commands")
    analysis_sub = analysis.add_subparsers(dest="analysis_command", required=True)
    a_start = analysis_sub.add_parser("start", help="Run or reuse local feature analysis")
    a_start.add_argument("--project-id", required=True)
    a_start.add_argument(
        "--speech",
        action="store_true",
        help="Attempt speech if a local model is registered and faster-whisper is installed",
    )
    a_get = analysis_sub.add_parser("get", help="Show analysis run windows/transcript summary")
    a_get.add_argument("--run-id", required=True)

    model = sub.add_parser("model", help="Local model registry (no download)")
    model_sub = model.add_subparsers(dest="model_command", required=True)
    m_reg = model_sub.add_parser(
        "register",
        help="Register an already-downloaded local faster-whisper model directory",
    )
    m_reg.add_argument("--kind", default="faster-whisper")
    m_reg.add_argument("--revision", required=True)
    m_reg.add_argument("--path", required=True)

    billing = sub.add_parser("billing", help="Stripe TEST-mode helpers (no live keys)")
    billing_sub = billing.add_subparsers(dest="billing_command", required=True)
    billing_sub.add_parser("stripe-status", help="Show Stripe TEST configuration status")
    billing_sub.add_parser(
        "stripe-verify",
        help="Verify TEST price metadata ($15/mo Creator) without printing secrets",
    )
    billing_sub.add_parser(
        "stripe-checkout",
        help="Create a Stripe TEST Checkout Session (subscription or payment; no live keys)",
    )
    wh = billing_sub.add_parser(
        "webhook-test",
        help="Listen for Stripe TEST webhooks on 127.0.0.1 (requires STRIPE_WEBHOOK_SECRET)",
    )
    wh.add_argument("--host", default="127.0.0.1")
    wh.add_argument("--port", type=int, default=8787)

    return parser


def _open_db(settings: EngineSettings):
    from clipforge.projects import mark_interrupted_jobs

    settings.ensure_directories()
    conn = connect(settings.db_path)
    migrate(conn, db_path=settings.db_path)
    mark_interrupted_jobs(conn)
    return conn


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = EngineSettings.load()
    settings.ensure_directories()

    try:
        if args.command == "doctor":
            report = run_doctor(settings)
            if args.write:
                write_doctor_report(report, Path(args.write))
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                print(format_doctor_text(report))
            return 0 if report["ok"] else 1

        if args.command == "fixture":
            ffmpeg = detect_binary(settings.ffmpeg_path, "ffmpeg")
            if not ffmpeg.available or not ffmpeg.path:
                print("ffmpeg is not available.", file=sys.stderr)
                return 1
            requested = Path(args.output)
            if requested.is_absolute():
                out = requested
                allowed = out.parent
            else:
                out = settings.cache_dir / "fixtures" / requested.name
                allowed = settings.cache_dir
            path = write_synthetic_color_clip(
                ffmpeg_path=ffmpeg.path,
                output_path=out,
                allowed_root=allowed,
                duration_seconds=args.duration,
            )
            print(path)
            return 0

        if args.command == "protocol-version":
            print(PROTOCOL_VERSION)
            return 0

        if args.command == "worker":
            from clipforge.worker import run_worker

            return run_worker(settings=settings)

        if args.command == "workspace" and args.workspace_command == "init":
            conn = _open_db(settings)
            conn.close()
            print(settings.workspace_dir)
            print(settings.db_path)
            return 0

        if args.command == "project" and args.project_command == "create":
            conn = _open_db(settings)
            project_id = create_project(conn, args.name)
            conn.close()
            print(project_id)
            return 0

        if args.command == "asset" and args.asset_command == "import":
            conn = _open_db(settings)
            asset_id = import_asset(
                conn,
                settings,
                args.project_id,
                args.path,
                audio_stream_index=args.audio_stream_index,
            )
            conn.close()
            print(asset_id)
            return 0

        if args.command == "edl" and args.edl_command == "commit":
            conn = _open_db(settings)
            revision = commit_edl_file(conn, args.project_id, Path(args.edl), args.reason)
            conn.close()
            print(revision)
            return 0

        if args.command == "edl" and args.edl_command == "activate":
            conn = _open_db(settings)
            rev = activate_revision(
                conn,
                args.project_id,
                args.revision,
                expected_active_revision=args.expected_active,
            )
            conn.close()
            print(rev)
            return 0

        if args.command == "edl" and args.edl_command == "export":
            conn = _open_db(settings)
            path = export_edl_json(conn, args.project_id, args.revision, Path(args.output))
            conn.close()
            print(path)
            return 0

        if args.command == "edl" and args.edl_command in {
            "split",
            "trim",
            "remove",
            "restore",
            "reorder",
            "lock",
        }:
            conn = _open_db(settings)
            project = get_project(conn, args.project_id)
            if not project["active_revision"]:
                raise ProjectError("No active EDL revision.")
            base = int(project["active_revision"])
            asset = get_asset_for_project(conn, args.project_id)
            if asset is None:
                raise ProjectError("Import an asset first.")
            edl = get_edl(conn, args.project_id, base)
            kwargs = {
                "project_id": args.project_id,
                "asset_id": asset["id"],
                "fingerprint": asset["fingerprint"],
                "duration_ms": int(asset["duration_ms"]),
            }
            if args.edl_command == "split":
                edited = split_clip(edl, args.clip_id, args.at_ms, **kwargs)
                reason = "split"
            elif args.edl_command == "trim":
                edited = trim_clip(
                    edl,
                    args.clip_id,
                    source_in_ms=args.in_ms,
                    source_out_ms=args.out_ms,
                    **kwargs,
                )
                reason = "trim"
            elif args.edl_command == "remove":
                edited = remove_clip(edl, args.clip_id, **kwargs)
                reason = "remove"
            elif args.edl_command == "restore":
                edited = restore_interval(
                    edl,
                    source_in_ms=args.in_ms,
                    source_out_ms=args.out_ms,
                    **kwargs,
                )
                reason = "restore"
            elif args.edl_command == "reorder":
                ids = [part.strip() for part in args.ids.split(",") if part.strip()]
                edited = reorder_clips(edl, ids, **kwargs)
                reason = "reorder"
            else:
                edited = set_lock(
                    edl,
                    args.clip_id,
                    locked=(args.locked == "true"),
                    **kwargs,
                )
                reason = "lock"
            revision = commit_edited_edl(conn, args.project_id, edited, reason, base_revision=base)
            conn.close()
            print(revision)
            return 0

        if args.command == "draft" and args.draft_command == "start":
            conn = _open_db(settings)
            result = create_draft(
                conn,
                args.project_id,
                run_id=args.run_id,
                preset=args.preset,
                target_min_ms=args.target_min_ms,
                target_max_ms=args.target_max_ms,
                settings=settings,
            )
            print(json.dumps({k: result[k] for k in ("jobId", "revision", "clipCount", "warning")}, indent=2))
            conn.close()
            return 0

        if args.command == "captions" and args.captions_command == "srt":
            conn = _open_db(settings)
            edl = get_edl(conn, args.project_id, args.revision)
            cues = (edl.get("captions") or {}).get("cues") or []
            mapped = map_source_cues_to_timeline(edl["clips"], cues)
            path = write_srt(mapped, Path(args.output))
            conn.close()
            print(path)
            return 0

        if args.command == "render":
            conn = _open_db(settings)
            job_id = render_revision(
                conn,
                settings,
                args.project_id,
                args.revision,
                args.preset,
                Path(args.output),
                overwrite=args.overwrite,
            )
            conn.close()
            print(job_id)
            return 0

        if args.command == "job" and args.job_command == "get":
            conn = _open_db(settings)
            job = get_job(conn, args.job_id)
            print(
                json.dumps(
                    {
                        "id": job["id"],
                        "type": job["type"],
                        "status": job["status"],
                        "phase": job["phase"],
                        "progress": job["progress"],
                        "error_code": job["error_code"],
                        "error_message": job["error_message"],
                        "result_json": job["result_json"],
                    },
                    indent=2,
                )
            )
            conn.close()
            return 0

        if args.command == "job" and args.job_command == "cancel":
            conn = _open_db(settings)
            job = request_cancel(conn, args.job_id)
            print(job["status"])
            conn.close()
            return 0

        if args.command == "analysis" and args.analysis_command == "start":
            conn = _open_db(settings)
            result = start_analysis(conn, settings, args.project_id, speech=args.speech)
            print(json.dumps(result, indent=2))
            conn.close()
            return 0

        if args.command == "analysis" and args.analysis_command == "get":
            conn = _open_db(settings)
            run = get_analysis_run(conn, args.run_id)
            windows = list_feature_windows(conn, args.run_id)
            transcript = list_transcript_segments(conn, args.run_id)
            print(
                json.dumps(
                    {
                        "id": run["id"],
                        "status": run["status"],
                        "config_hash": run["config_hash"],
                        "feature_schema_version": run["feature_schema_version"],
                        "window_count": len(windows),
                        "transcript_count": len(transcript),
                        "windows_preview": windows[:5],
                        "transcript_preview": transcript[:5],
                    },
                    indent=2,
                )
            )
            conn.close()
            return 0

        if args.command == "model" and args.model_command == "register":
            conn = _open_db(settings)
            model_id = register_local_model(
                conn,
                kind=args.kind,
                revision=args.revision,
                local_path=Path(args.path),
            )
            print(model_id)
            conn.close()
            return 0

        if args.command == "billing" and args.billing_command == "stripe-status":
            from clipforge.billing.stripe_test import stripe_test_status

            print(json.dumps(stripe_test_status(), indent=2))
            return 0

        if args.command == "billing" and args.billing_command == "stripe-verify":
            from clipforge.billing.stripe_test import inspect_test_price

            print(json.dumps(inspect_test_price(), indent=2))
            return 0

        if args.command == "billing" and args.billing_command == "stripe-checkout":
            from clipforge.billing.stripe_test import create_test_checkout_session

            out = create_test_checkout_session()
            # Print session id + url for TEST checkout only; never print API keys.
            print(json.dumps(out, indent=2))
            return 0

        if args.command == "billing" and args.billing_command == "webhook-test":
            from clipforge.billing.webhook_test import run_test_webhook_server

            run_test_webhook_server(host=args.host, port=args.port)
            return 0

    except (ProjectError, RenderError, ValueError, EdlError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        # Billing helpers raise StripeTestError (not always imported at top).
        if exc.__class__.__name__ in {"StripeTestError", "EntitlementError"}:
            print(str(exc), file=sys.stderr)
            return 1
        raise

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
