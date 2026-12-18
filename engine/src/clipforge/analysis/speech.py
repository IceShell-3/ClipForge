from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from clipforge.util import new_id, utc_now_iso


@dataclass(frozen=True)
class SpeechResult:
    available: bool
    segments: list[dict[str, Any]]
    model_id: str | None
    detail: str | None


def register_local_model(
    conn: sqlite3.Connection,
    *,
    kind: str,
    revision: str,
    local_path: Path,
) -> str:
    if kind != "faster-whisper":
        raise ValueError("Only kind=faster-whisper is supported in Phase 2.")
    path = local_path.expanduser().resolve()
    if not path.is_dir():
        raise ValueError("Model path must be an existing local directory (no download).")
    model_id = new_id()
    conn.execute(
        """
        INSERT INTO registered_models(id, kind, revision, local_path, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(kind, revision) DO UPDATE SET
          local_path = excluded.local_path,
          created_at = excluded.created_at
        """,
        (model_id, kind, revision, str(path), utc_now_iso()),
    )
    # Fetch canonical id after upsert
    row = conn.execute(
        "SELECT id FROM registered_models WHERE kind = ? AND revision = ?",
        (kind, revision),
    ).fetchone()
    conn.commit()
    return str(row["id"])


def get_registered_model(conn: sqlite3.Connection, kind: str = "faster-whisper") -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM registered_models WHERE kind = ? ORDER BY created_at DESC LIMIT 1",
        (kind,),
    ).fetchone()


def transcribe_optional(
    *,
    source: Path,
    model_path: Path | None,
    should_cancel: Callable[[], bool] | None = None,
) -> SpeechResult:
    """Run faster-whisper if installed and a local model path is registered. Never downloads."""
    if model_path is None:
        return SpeechResult(False, [], None, "No local speech model registered.")
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception:
        return SpeechResult(False, [], None, "faster-whisper is not installed.")

    if should_cancel and should_cancel():
        raise RuntimeError("CANCELLED")

    # device CPU by default for predictable Phase 2 tests; GPU if ctranslate2 supports it later.
    model = WhisperModel(str(model_path), device="cpu", compute_type="int8")
    segments_iter, _info = model.transcribe(
        str(source),
        vad_filter=True,
        word_timestamps=True,
        language="en",
    )
    segments: list[dict[str, Any]] = []
    for seg in segments_iter:
        if should_cancel and should_cancel():
            raise RuntimeError("CANCELLED")
        start_ms = max(0, int(round(float(seg.start) * 1000)))
        end_ms = max(start_ms + 1, int(round(float(seg.end) * 1000)))
        words = None
        if getattr(seg, "words", None):
            words = [
                {
                    "start_ms": int(round(float(w.start) * 1000)),
                    "end_ms": int(round(float(w.end) * 1000)),
                    "word": w.word,
                }
                for w in seg.words
                if w.start is not None and w.end is not None
            ]
        conf = None
        if getattr(seg, "avg_logprob", None) is not None:
            # Map logprob to a crude 0..1 proxy; clamp.
            conf = max(0.0, min(1.0, 1.0 + float(seg.avg_logprob) / 5.0))
        segments.append(
            {
                "id": new_id(),
                "start_ms": start_ms,
                "end_ms": end_ms,
                "text": seg.text.strip(),
                "words_json": json.dumps(words) if words is not None else None,
                "confidence": conf,
            }
        )
    return SpeechResult(True, segments, str(model_path), None)
