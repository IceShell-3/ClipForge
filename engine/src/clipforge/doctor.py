from __future__ import annotations

import json
import platform
import shutil
from pathlib import Path
from typing import Any

from clipforge import __version__
from clipforge.billing.stripe_test import stripe_test_status
from clipforge.config import EngineSettings
from clipforge.media.ffmpeg import detect_binary, detect_usable_encoders


def _disk_report(path: Path) -> dict[str, Any]:
    usage = shutil.disk_usage(path)
    return {
        "path": str(path.resolve()),
        "total_gb": round(usage.total / (1024**3), 2),
        "free_gb": round(usage.free / (1024**3), 2),
    }


def _speech_deps() -> dict[str, Any]:
    """Report optional speech packages without importing heavy native code if missing."""
    missing: list[str] = []
    present: list[str] = []
    for name in ("faster_whisper", "ctranslate2"):
        try:
            __import__(name)
            present.append(name)
        except Exception:
            missing.append(name)
    return {
        "present": present,
        "missing": missing,
        "models_auto_download": False,
        "note": "Phase 0 never downloads speech models automatically.",
    }


def _rust_toolchain() -> dict[str, Any]:
    rustc = shutil.which("rustc")
    cargo = shutil.which("cargo")
    return {
        "rustc_available": bool(rustc),
        "cargo_available": bool(cargo),
        "rustc_path": rustc,
        "cargo_path": cargo,
        "tauri_ready": bool(rustc and cargo),
        "note": "If Defender blocks .cargo\\bin stubs, prefer .rustup\\toolchains\\...\\bin via tools/use-rust-toolchain.ps1.",
    }


def run_doctor(settings: EngineSettings | None = None) -> dict[str, Any]:
    cfg = settings or EngineSettings.load()
    cfg.ensure_directories()

    ffmpeg = detect_binary(cfg.ffmpeg_path, "ffmpeg")
    ffprobe = detect_binary(cfg.ffprobe_path, "ffprobe")

    compiled: list[str] = []
    usable: list[str] = []
    recommended: str | None = None
    encode_ok = False
    encode_encoder: str | None = None
    encode_error: str | None = None

    if ffmpeg.available and ffmpeg.path:
        work = cfg.cache_dir / "doctor"
        compiled, usable, recommended = detect_usable_encoders(ffmpeg.path, work)
        encode_encoder = recommended
        encode_ok = recommended is not None
        if not encode_ok:
            encode_error = "No usable H.264 encoder (NVENC/AMF/QSV/libx264) succeeded."
    else:
        encode_error = "ffmpeg is not available."

    warnings: list[str] = []
    if not ffmpeg.available:
        warnings.append("TOOL_MISSING: ffmpeg")
    if not ffprobe.available:
        warnings.append("TOOL_MISSING: ffprobe")
    if ffmpeg.available and not encode_ok:
        warnings.append("ENCODER_UNAVAILABLE: no tested H.264 encode path")
    rust = _rust_toolchain()
    if not rust["tauri_ready"]:
        warnings.append("RUST_MISSING: Tauri host not buildable yet")

    speech = _speech_deps()
    if speech["missing"]:
        warnings.append("SPEECH_DEPS_MISSING: " + ", ".join(speech["missing"]))

    report = {
        "ok": ffmpeg.available and ffprobe.available and encode_ok,
        "engine_version": __version__,
        "platform": {
            "os": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
        },
        "disk": _disk_report(cfg.cache_dir),
        "ffmpeg": {
            "available": ffmpeg.available,
            "path": ffmpeg.path,
            "version": ffmpeg.version,
        },
        "ffprobe": {
            "available": ffprobe.available,
            "path": ffprobe.path,
            "version": ffprobe.version,
        },
        "encoders": {
            "compiled": compiled,
            "usable": usable,
            "recommended": recommended,
        },
        "tiny_encode": {
            "ok": encode_ok,
            "encoder": encode_encoder,
            "error": encode_error,
        },
        "speech": speech,
        "rust": rust,
        "network_required_for_doctor": False,
        "offline": {
            "default_mode": True,
            "unsolicited_network": False,
            "model_auto_download": False,
            "note": "After setup, import/analyze/edit/export stay local. Model downloads are explicit opt-in only.",
        },
        "stripe_test": stripe_test_status(),
        "warnings": warnings,
    }
    return report


def format_doctor_text(report: dict[str, Any]) -> str:
    lines = [
        f"ClipForge doctor — engine {report['engine_version']}",
        f"Overall: {'PASS' if report['ok'] else 'FAIL'}",
        f"OS: {report['platform']['os']} {report['platform']['release']} ({report['platform']['architecture']})",
        f"Python: {report['platform']['python_version']}",
        f"Disk free: {report['disk']['free_gb']} GB at {report['disk']['path']}",
        f"ffmpeg: {'yes' if report['ffmpeg']['available'] else 'NO'} ({report['ffmpeg']['path']})",
        f"ffprobe: {'yes' if report['ffprobe']['available'] else 'NO'} ({report['ffprobe']['path']})",
        f"Usable encoders: {', '.join(report['encoders']['usable']) or '(none)'}",
        f"Tiny encode: {'PASS' if report['tiny_encode']['ok'] else 'FAIL'}"
        + (f" via {report['tiny_encode']['encoder']}" if report['tiny_encode']['encoder'] else ""),
        f"Speech deps present: {', '.join(report['speech']['present']) or '(none)'}",
        f"Rust/Cargo for Tauri: {'yes' if report['rust']['tauri_ready'] else 'NO'}",
        "Network required for doctor: no",
    ]
    if report["warnings"]:
        lines.append("Warnings:")
        lines.extend(f"  - {w}" for w in report["warnings"])
    return "\n".join(lines)


def write_doctor_report(report: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path
