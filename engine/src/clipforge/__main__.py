from __future__ import annotations

import argparse
import json
import sys

from clipforge import __version__
from clipforge.config import EngineSettings
from clipforge.doctor import format_doctor_text, run_doctor, write_doctor_report
from clipforge.media.fixtures import write_synthetic_color_clip
from clipforge.media.ffmpeg import detect_binary
from clipforge.protocol import PROTOCOL_VERSION


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clipforge", description="ClipForge local media engine")
    parser.add_argument("--version", action="version", version=f"clipforge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="Report local tools, disk, encoders, and setup gaps")
    doctor.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    doctor.add_argument(
        "--write",
        metavar="PATH",
        help="Also write the JSON report to PATH (must stay under engine cache unless absolute under cwd)",
    )

    fixture = sub.add_parser("fixture", help="Write a tiny synthetic MP4 for tests")
    fixture.add_argument("--output", required=True, help="Output MP4 path under the engine cache or an explicit path")

    sub.add_parser("protocol-version", help="Print the host/worker protocol version")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = EngineSettings.load()
    settings.ensure_directories()

    if args.command == "doctor":
        report = run_doctor(settings)
        if args.write:
            from pathlib import Path

            write_doctor_report(report, Path(args.write))
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(format_doctor_text(report))
        return 0 if report["ok"] else 1

    if args.command == "fixture":
        from pathlib import Path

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
        )
        print(path)
        return 0

    if args.command == "protocol-version":
        print(PROTOCOL_VERSION)
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
