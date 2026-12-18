from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


MIN_CUE_MS = 120


@dataclass(frozen=True)
class TimelineCue:
    id: str
    start_ms: int
    end_ms: int
    text: str


def map_source_cues_to_timeline(
    clips: list[dict[str, Any]],
    source_cues: list[dict[str, Any]],
) -> list[TimelineCue]:
    """Map source-time cues onto kept clips. Half-open intervals. Drop fragments < MIN_CUE_MS."""
    mapped: list[TimelineCue] = []
    timeline_cursor = 0
    for clip in clips:
        clip_in = int(clip["sourceInMs"])
        clip_out = int(clip["sourceOutMs"])
        clip_len = clip_out - clip_in
        for cue in source_cues:
            cue_start = int(cue["sourceStartMs"])
            cue_end = int(cue["sourceEndMs"])
            text = str(cue.get("text") or "").strip()
            if not text:
                continue
            overlap_start = max(clip_in, cue_start)
            overlap_end = min(clip_out, cue_end)
            if overlap_end <= overlap_start:
                continue
            frag_start = timeline_cursor + (overlap_start - clip_in)
            frag_end = timeline_cursor + (overlap_end - clip_in)
            if frag_end - frag_start < MIN_CUE_MS:
                continue
            mapped.append(
                TimelineCue(
                    id=f"{cue.get('id', 'cue')}-{clip['id']}-{frag_start}",
                    start_ms=frag_start,
                    end_ms=frag_end,
                    text=text,
                )
            )
        timeline_cursor += clip_len
    # Resolve overlaps by keeping earlier cue and trimming the later start.
    mapped.sort(key=lambda c: (c.start_ms, c.end_ms, c.id))
    resolved: list[TimelineCue] = []
    for cue in mapped:
        if not resolved:
            resolved.append(cue)
            continue
        prev = resolved[-1]
        if cue.start_ms < prev.end_ms:
            if cue.end_ms <= prev.end_ms:
                continue
            trimmed = TimelineCue(cue.id, prev.end_ms, cue.end_ms, cue.text)
            if trimmed.end_ms - trimmed.start_ms >= MIN_CUE_MS:
                resolved.append(trimmed)
        else:
            resolved.append(cue)
    return resolved


def _srt_timestamp(ms: int) -> str:
    if ms < 0:
        ms = 0
    hours = ms // 3_600_000
    ms %= 3_600_000
    minutes = ms // 60_000
    ms %= 60_000
    seconds = ms // 1000
    millis = ms % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def escape_srt_text(text: str) -> str:
    # Plain text only — strip angle-bracket tags that could act as markup.
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    cleaned = cleaned.replace("<", "").replace(">", "")
    return cleaned


def write_srt(cues: list[TimelineCue], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for index, cue in enumerate(cues, start=1):
        lines.append(str(index))
        lines.append(f"{_srt_timestamp(cue.start_ms)} --> {_srt_timestamp(cue.end_ms)}")
        lines.append(escape_srt_text(cue.text))
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def cues_from_transcript(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": seg.get("id") or f"t{i}",
            "sourceStartMs": int(seg["start_ms"]),
            "sourceEndMs": int(seg["end_ms"]),
            "text": seg.get("text") or "",
        }
        for i, seg in enumerate(segments)
    ]
