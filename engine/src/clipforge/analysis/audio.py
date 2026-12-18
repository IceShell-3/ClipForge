from __future__ import annotations

import math
import struct
import subprocess
from collections.abc import Callable
from pathlib import Path

from clipforge.analysis import WINDOW_MS

SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2  # s16le mono


def _rms_peak(samples: list[float]) -> tuple[float, float]:
    if not samples:
        return 0.0, 0.0
    peak = max(abs(s) for s in samples)
    mean_sq = sum(s * s for s in samples) / len(samples)
    return math.sqrt(mean_sq), peak


def extract_audio_windows(
    *,
    ffmpeg_path: str,
    source: Path,
    duration_ms: int,
    audio_stream_index: int | None,
    should_cancel: Callable[[], bool] | None = None,
) -> list[dict]:
    """Return per-window raw rms/peak for mono 16 kHz PCM. Empty list if no audio."""
    if audio_stream_index is None:
        return []

    argv = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source),
        "-map",
        f"0:{audio_stream_index}",
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-f",
        "s16le",
        "pipe:1",
    ]
    proc = subprocess.Popen(
        argv,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None

    window_samples = int(SAMPLE_RATE * (WINDOW_MS / 1000.0))
    window_bytes = window_samples * BYTES_PER_SAMPLE
    buf = b""
    windows: list[dict] = []
    start_ms = 0
    try:
        while True:
            if should_cancel and should_cancel():
                proc.kill()
                raise RuntimeError("CANCELLED")
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            buf += chunk
            while len(buf) >= window_bytes:
                block = buf[:window_bytes]
                buf = buf[window_bytes:]
                count = len(block) // BYTES_PER_SAMPLE
                samples = [v / 32768.0 for v in struct.unpack("<" + "h" * count, block)]
                rms, peak = _rms_peak(samples)
                end_ms = min(start_ms + WINDOW_MS, duration_ms)
                if end_ms > start_ms:
                    windows.append(
                        {
                            "start_ms": start_ms,
                            "end_ms": end_ms,
                            "rms": rms,
                            "peak": peak,
                            "missing_audio": False,
                        }
                    )
                start_ms = end_ms
                if start_ms >= duration_ms:
                    proc.kill()
                    return windows
        if buf and start_ms < duration_ms:
            count = len(buf) // BYTES_PER_SAMPLE
            if count:
                samples = [v / 32768.0 for v in struct.unpack("<" + "h" * count, buf[: count * 2])]
                rms, peak = _rms_peak(samples)
                windows.append(
                    {
                        "start_ms": start_ms,
                        "end_ms": duration_ms,
                        "rms": rms,
                        "peak": peak,
                        "missing_audio": False,
                    }
                )
    finally:
        try:
            proc.kill()
        except Exception:
            pass
        proc.wait(timeout=5)
    return windows
