from __future__ import annotations

import json
import platform
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Any

import psutil

from app.core.config import Settings, get_settings
from app.services.ffmpeg import (
    detect_usable_encoders,
    get_ffmpeg_info,
    get_ffprobe_info,
    run_safe_subprocess,
)


def _detect_nvidia_gpus() -> list[dict[str, Any]]:
    smi = shutil.which("nvidia-smi")
    if not smi:
        return []
    try:
        proc = run_safe_subprocess(
            [
                smi,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            timeout_seconds=8.0,
        )
        if proc.returncode != 0:
            return []
        gpus: list[dict[str, Any]] = []
        for line in proc.stdout.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                try:
                    vram_mb = int(float(parts[1]))
                except ValueError:
                    vram_mb = None
                gpus.append(
                    {
                        "name": parts[0],
                        "vendor": "nvidia",
                        "vram_mb": vram_mb,
                        "driver_version": parts[2],
                    }
                )
        return gpus
    except Exception:
        return []


def _detect_windows_gpus_fallback() -> list[dict[str, Any]]:
    if platform.system() != "Windows":
        return []
    pwsh = shutil.which("powershell")
    if not pwsh:
        return []
    try:
        proc = run_safe_subprocess(
            [
                pwsh,
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion | ConvertTo-Json -Compress",
            ],
            timeout_seconds=10.0,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return []
        parsed = json.loads(proc.stdout)
        items = parsed if isinstance(parsed, list) else [parsed]
        gpus: list[dict[str, Any]] = []
        for item in items:
            name = str(item.get("Name") or "Unknown GPU")
            low = name.lower()
            vendor = (
                "nvidia"
                if "nvidia" in low
                else "amd"
                if ("amd" in low or "radeon" in low)
                else "intel"
                if "intel" in low
                else "other"
            )
            raw_ram = item.get("AdapterRAM")
            vram_mb = int(raw_ram // (1024 * 1024)) if isinstance(raw_ram, (int, float)) and raw_ram > 0 else None
            gpus.append(
                {
                    "name": name,
                    "vendor": vendor,
                    "vram_mb": vram_mb,
                    "driver_version": item.get("DriverVersion"),
                }
            )
        return gpus
    except Exception:
        return []


def detect_gpus() -> list[dict[str, Any]]:
    nvidia = _detect_nvidia_gpus()
    if nvidia:
        return nvidia
    return _detect_windows_gpus_fallback()


@lru_cache(maxsize=1)
def _cached_hardware_snapshot(ffmpeg_path: str | None) -> dict[str, Any]:
    compiled, usable, recommended = detect_usable_encoders(ffmpeg_path)
    gpus = detect_gpus()
    return {
        "gpus": gpus,
        "compiled_encoders": compiled,
        "usable_encoders": usable,
        "recommended_encoder": recommended,
    }


def get_system_capabilities(
    settings: Settings | None = None, refresh: bool = False
) -> dict[str, Any]:
    cfg = settings or get_settings()
    cfg.ensure_directories()

    ffmpeg_info = get_ffmpeg_info(cfg)
    ffprobe_info = get_ffprobe_info(cfg)

    if refresh:
        _cached_hardware_snapshot.cache_clear()
    hw = _cached_hardware_snapshot(ffmpeg_info.path)

    vm = psutil.virtual_memory()
    disk = shutil.disk_usage(cfg.data_path)

    return {
        "platform": {
            "os": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "python_version": platform.python_version(),
        },
        "cpu": {
            "processor": platform.processor() or "Unknown CPU",
            "physical_cores": psutil.cpu_count(logical=False) or 1,
            "logical_cores": psutil.cpu_count(logical=True) or 1,
        },
        "memory": {
            "total_gb": round(vm.total / (1024**3), 2),
            "available_gb": round(vm.available / (1024**3), 2),
        },
        "storage": {
            "data_dir": str(cfg.data_path),
            "total_gb": round(disk.total / (1024**3), 2),
            "free_gb": round(disk.free / (1024**3), 2),
            "used_gb": round(disk.used / (1024**3), 2),
        },
        "gpus": hw["gpus"],
        "ffmpeg": {
            "available": ffmpeg_info.available,
            "path": ffmpeg_info.path,
            "version": ffmpeg_info.version,
        },
        "ffprobe": {
            "available": ffprobe_info.available,
            "path": ffprobe_info.path,
            "version": ffprobe_info.version,
        },
        "encoders": {
            "compiled": hw["compiled_encoders"],
            "usable": hw["usable_encoders"],
            "recommended": hw["recommended_encoder"],
            "nvidia_nvenc": "h264_nvenc" in hw["usable_encoders"],
            "amd_amf": "h264_amf" in hw["usable_encoders"],
            "intel_qsv": "h264_qsv" in hw["usable_encoders"],
            "cpu_fallback": "libx264" in hw["usable_encoders"],
        },
        "limits": {
            "max_concurrent_renders": cfg.max_concurrent_renders,
            "external_ai_consent": cfg.external_ai_consent,
        },
    }


def load_editing_profiles(settings: Settings | None = None) -> list[dict[str, Any]]:
    cfg = settings or get_settings()
    profiles_dir = cfg.config_dir / "editing_profiles"
    if not profiles_dir.is_dir():
        return []
    profiles: list[dict[str, Any]] = []
    for file_path in sorted(profiles_dir.glob("*.json")):
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
            profiles.append(data)
        except Exception:
            continue
    return profiles


def calculate_directory_size_bytes(directory: Path) -> int:
    if not directory.exists():
        return 0
    total = 0
    for item in directory.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                continue
    return total
