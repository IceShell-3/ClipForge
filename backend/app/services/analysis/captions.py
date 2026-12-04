"""TikTok-style captions from word timestamps.

Captions are generated only when the source has no subtitle stream and no
sidecar caption file, and the clip actually contains words.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

CAPTION_EXTENSIONS = (".srt", ".vtt", ".ass", ".ssa")
MAX_WORDS = 3
MAX_CHARS = 18


def source_has_captions(streams: list[dict[str, Any]], source_path: Path) -> bool:
    if any(stream.get("codec_type") == "subtitle" for stream in streams):
        return True
    return any(source_path.with_suffix(ext).is_file() for ext in CAPTION_EXTENSIONS)


def ffmpeg_subtitles_filter(path: Path) -> str:
    absolute = path if path.is_absolute() else path.resolve()
    text = absolute.as_posix()
    escaped = text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return f"subtitles='{escaped}'"


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, int(round(seconds * 100)))
    cs = centiseconds % 100
    total_seconds = centiseconds // 100
    seconds_part = total_seconds % 60
    minutes = (total_seconds // 60) % 60
    hours = total_seconds // 3600
    return f"{hours}:{minutes:02d}:{seconds_part:02d}.{cs:02d}"


def _group_words(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    length = 0
    for word in words:
        token = str(word["text"]).strip()
        if not token:
            continue
        extra = len(token) if not current else len(token) + 1
        if current and (len(current) >= MAX_WORDS or length + extra > MAX_CHARS):
            groups.append(current)
            current = []
            length = 0
            extra = len(token)
        current.append({**word, "text": token})
        length += extra
    if current:
        groups.append(current)
    return groups


def _line(group: list[dict[str, Any]], shift: float) -> dict[str, Any]:
    words = [
        {
            "text": word["text"],
            "start": round(float(word["start"]) - shift, 3),
            "end": round(float(word["end"]) - shift, 3),
        }
        for word in group
    ]
    return {"start": words[0]["start"], "end": words[-1]["end"], "words": words}


def _karaoke(group: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for word in group:
        centiseconds = max(1, int(round((float(word["end"]) - float(word["start"])) * 100)))
        parts.append(f"{{\\kf{centiseconds}}}{str(word['text']).upper()}")
    return " ".join(parts)


def build_tiktok_captions(
    *,
    words: list[dict[str, Any]],
    clip_start: float,
    clip_end: float,
    width: int,
    height: int,
    streams: list[dict[str, Any]],
    source_path: Path,
    burned_in_captions: bool = False,
) -> dict[str, Any] | None:
    if burned_in_captions or source_has_captions(streams, source_path):
        return None
    inside = [
        word
        for word in words
        if float(word["end"]) > clip_start and float(word["start"]) < clip_end and str(word["text"]).strip()
    ]
    if not inside:
        return None

    groups = _group_words(inside)
    preview_lines = [_line(group, 0.0) for group in groups]
    lines = [_line(group, clip_start) for group in groups]
    font_size = max(28, round(width * 0.072))
    style = (
        f"Style: TikTok,Arial,{font_size},&H0000FFFF,&H00FFFFFF,&H00000000,&H64000000,"
        f"-1,0,0,0,100,100,0,0,1,8,0,5,60,60,0,1"
    )
    events = []
    for group, line in zip(groups, lines):
        events.append(
            "Dialogue: 0,"
            f"{_ass_time(line['start'])},{_ass_time(line['end'])},"
            f"TikTok,,0,0,0,,{_karaoke(group)}"
        )
    ass = "\n".join(
        [
            "[Script Info]",
            "ScriptType: v4.00+",
            f"PlayResX: {width}",
            f"PlayResY: {height}",
            "WrapStyle: 0",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            style,
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            *events,
            "",
        ]
    )
    return {"generated": True, "ass": ass, "lines": lines, "preview_lines": preview_lines}
