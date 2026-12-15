from __future__ import annotations

from pathlib import Path

from app.core.config import get_settings
from app.core.security import ensure_within_directory
from app.services.analysis.captions import ffmpeg_subtitles_filter
from app.services.edl import ASPECT_RATIO_DIMENSIONS


def _ffmpeg_filter_path(path: Path) -> str:
    absolute = path if path.is_absolute() else path.resolve()
    text = absolute.as_posix()
    escaped = text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return f"'{escaped}'"


def _crop_topleft_pixels(
    cx: float,
    cy: float,
    *,
    src_w: int,
    src_h: int,
    out_w: int,
    out_h: int,
) -> tuple[int, int]:
    scale = max(out_w / src_w, out_h / src_h)
    sw = src_w * scale
    sh = src_h * scale
    crop_w, crop_h = out_w, out_h
    x = int(round(cx * sw - crop_w / 2))
    y = int(round(cy * sh - crop_h / 2))
    max_x = max(0, int(round(sw)) - crop_w)
    max_y = max(0, int(round(sh)) - crop_h)
    x = min(max(x, 0), max_x)
    y = min(max(y, 0), max_y)
    return x, y


def write_sendcmd_file(
    path: Path,
    *,
    track: dict,
    out_w: int,
    out_h: int,
) -> None:
    src_w = int(track["source_width"])
    src_h = int(track["source_height"])
    points: list[dict] = track.get("points") or []
    if not points:
        raise ValueError("track has no points")

    lines: list[str] = []
    by_time: dict[float, dict] = {}
    for pt in points:
        by_time[float(pt["t"])] = pt
    for t in sorted(by_time):
        pt = by_time[t]
        x, y = _crop_topleft_pixels(
            float(pt["cx"]),
            float(pt["cy"]),
            src_w=src_w,
            src_h=src_h,
            out_w=out_w,
            out_h=out_h,
        )
        # FFmpeg 9: one interval per line; x and y on same line, separated by ';'.
        # Trailing ';' terminates the interval when another timestamp follows.
        lines.append(f"{t:.3f} crop x {x};{t:.3f} crop y {y};")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_follow_subject_vf(
    *,
    track: dict,
    aspect_ratio: str,
    caption_ass: Path | None,
    clip_id: str,
    reframe_dir: Path | None = None,
) -> tuple[str, str]:
    """Return (-vf, filter_spec) with scale + sendcmd-driven crop into target aspect."""
    out_w, out_h = ASPECT_RATIO_DIMENSIONS.get(aspect_ratio, (1080, 1920))
    cmd_dir = reframe_dir if reframe_dir is not None else get_settings().reframe_dir
    cmd_path = ensure_within_directory(cmd_dir, cmd_dir / f"{clip_id}.cmd")

    write_sendcmd_file(cmd_path, track=track, out_w=out_w, out_h=out_h)

    points = track.get("points") or []
    first_t = min(float(pt["t"]) for pt in points)
    first = next(pt for pt in points if float(pt["t"]) == first_t)
    x0, y0 = _crop_topleft_pixels(
        float(first["cx"]),
        float(first["cy"]),
        src_w=int(track["source_width"]),
        src_h=int(track["source_height"]),
        out_w=out_w,
        out_h=out_h,
    )

    cmd_literal = _ffmpeg_filter_path(cmd_path)
    vf = (
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase,"
        f"sendcmd=f={cmd_literal},"
        f"crop={out_w}:{out_h}:{x0}:{y0},setsar=1"
    )
    if caption_ass:
        vf = f"{vf},{ffmpeg_subtitles_filter(caption_ass)}"
    return ("-vf", vf)