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
from clipforge.projects import (
    ProjectError,
    commit_edl_file,
    create_project,
    get_job,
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

    return parser


def _open_db(settings: EngineSettings):
    settings.ensure_directories()
    conn = connect(settings.db_path)
    migrate(conn)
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

    except (ProjectError, RenderError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
