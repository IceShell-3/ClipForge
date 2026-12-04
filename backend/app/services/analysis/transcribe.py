"""Local faster-whisper transcription. Media is never uploaded.

CUDA can load and still fail at inference when cuBLAS/cuDNN are missing, so
the CPU fallback covers both load-time and run-time failures.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.config import Settings

_MODEL: Any = None
_DEVICE: str | None = None


def _load_model(device: str, compute_type: str, download_root: str) -> Any:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is not installed. Re-run scripts/setup.ps1, then try Find clips again."
        ) from exc
    return WhisperModel("small", device=device, compute_type=compute_type, download_root=download_root)


def _collect_words(model: Any, path: Path) -> list[dict[str, Any]]:
    segments, _info = model.transcribe(str(path), word_timestamps=True, vad_filter=True)
    words: list[dict[str, Any]] = []
    for segment in segments:
        if segment.words:
            for word in segment.words:
                token = (word.word or "").strip()
                if token:
                    words.append({"text": token, "start": float(word.start), "end": float(word.end)})
        elif (segment.text or "").strip():
            words.append(
                {"text": segment.text.strip(), "start": float(segment.start), "end": float(segment.end)}
            )
    return words


def transcribe_media(path: Path, settings: Settings) -> tuple[list[dict[str, Any]], str]:
    global _MODEL, _DEVICE
    settings.ensure_directories()
    download_root = settings.models_dir / "whisper"
    download_root.mkdir(parents=True, exist_ok=True)
    root = str(download_root)

    if _MODEL is None:
        try:
            _MODEL = _load_model("cuda", "float16", root)
            _DEVICE = "cuda"
        except Exception:
            _MODEL = _load_model("cpu", "int8", root)
            _DEVICE = "cpu"

    try:
        return _collect_words(_MODEL, path), _DEVICE or "cpu"
    except RuntimeError:
        if _DEVICE != "cuda":
            raise
        _MODEL = _load_model("cpu", "int8", root)
        _DEVICE = "cpu"
        return _collect_words(_MODEL, path), "cpu"
