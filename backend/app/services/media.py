from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from typing import Any

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    SecurityValidationError,
    classify_extension,
    ensure_within_directory,
    sanitize_filename,
    validate_existing_local_file,
)
from app.db.models import MediaAsset, new_uuid
from app.services.activity import record_activity
from app.services.ffmpeg import (
    FFmpegError,
    get_ffmpeg_info,
    parse_fps,
    probe_media_file,
    run_safe_subprocess,
)


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def _extract_media_metadata(
    file_path: Path, media_type: str, settings: Settings
) -> dict[str, Any]:
    if media_type == "subtitle":
        return {"format_name": file_path.suffix.lstrip(".")}

    probe = probe_media_file(file_path, settings)
    streams = probe.get("streams", [])
    fmt = probe.get("format", {})

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration: float | None = None
    raw_duration = fmt.get("duration") or (video_stream or {}).get("duration") or (audio_stream or {}).get("duration")
    if raw_duration is not None:
        try:
            duration = round(float(raw_duration), 3)
        except ValueError:
            duration = None

    width = int(video_stream["width"]) if video_stream and video_stream.get("width") else None
    height = int(video_stream["height"]) if video_stream and video_stream.get("height") else None
    fps = (
        parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate"))
        if video_stream
        else None
    )

    return {
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": video_stream.get("codec_name") if video_stream else None,
        "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
        "has_audio": audio_stream is not None,
        "raw": {
            "format_name": fmt.get("format_name"),
            "bit_rate": fmt.get("bit_rate"),
            "nb_streams": fmt.get("nb_streams"),
            "audio_channels": audio_stream.get("channels") if audio_stream else None,
            "audio_sample_rate": audio_stream.get("sample_rate") if audio_stream else None,
        },
    }


def _generate_thumbnail(
    asset_id: str,
    file_path: Path,
    media_type: str,
    duration_seconds: float | None,
    settings: Settings,
) -> str | None:
    if media_type not in ("video", "reference", "image", "logo"):
        return None
    if file_path.suffix.lower() == ".svg":
        return None

    ffmpeg = get_ffmpeg_info(settings)
    if not ffmpeg.available or not ffmpeg.path:
        return None

    settings.ensure_directories()
    out_path = ensure_within_directory(
        settings.thumbnails_dir, settings.thumbnails_dir / f"{asset_id}.jpg"
    )

    argv: list[str] = [ffmpeg.path, "-hide_banner", "-loglevel", "error", "-y"]
    if media_type in ("video", "reference"):
        seek = min(1.0, max(0.0, (duration_seconds or 0.0) * 0.2))
        argv.extend(["-ss", f"{seek:.3f}"])
    argv.extend(
        [
            "-i",
            str(file_path),
            "-frames:v",
            "1",
            "-vf",
            "scale=480:-2:flags=lanczos",
            "-q:v",
            "4",
            str(out_path),
        ]
    )
    proc = run_safe_subprocess(argv, timeout_seconds=20.0)
    if proc.returncode == 0 and out_path.is_file():
        return str(out_path)
    return None


def import_local_media(
    db: Session,
    *,
    raw_path: str,
    requested_type: str | None = None,
    tags: list[str] | None = None,
    allow_duplicate: bool = False,
    settings: Settings | None = None,
) -> tuple[MediaAsset, bool]:
    """Import a local file without mutating the original. Returns (asset, is_duplicate)."""
    cfg = settings or get_settings()
    cfg.ensure_directories()

    resolved_path = validate_existing_local_file(raw_path)
    media_type = classify_extension(resolved_path, requested_type)
    sha256 = compute_sha256(resolved_path)

    existing = db.scalar(select(MediaAsset).where(MediaAsset.sha256 == sha256))
    if existing is not None and not allow_duplicate:
        return existing, True

    meta = _extract_media_metadata(resolved_path, media_type, cfg)
    asset_id = new_uuid()
    thumb_path = _generate_thumbnail(
        asset_id=asset_id,
        file_path=resolved_path,
        media_type=media_type,
        duration_seconds=meta.get("duration_seconds"),
        settings=cfg,
    )

    mime_type, _ = mimetypes.guess_type(str(resolved_path))
    asset = MediaAsset(
        id=asset_id,
        filename=resolved_path.name,
        media_type=media_type,
        source_path=str(resolved_path),
        sha256=sha256,
        file_size_bytes=resolved_path.stat().st_size,
        mime_type=mime_type or "application/octet-stream",
        duration_seconds=meta.get("duration_seconds"),
        width=meta.get("width"),
        height=meta.get("height"),
        fps=meta.get("fps"),
        video_codec=meta.get("video_codec"),
        audio_codec=meta.get("audio_codec"),
        has_audio=bool(meta.get("has_audio", False)),
        thumbnail_path=thumb_path,
        metadata_json=meta.get("raw", {}),
        tags_json=[t.strip() for t in (tags or []) if t.strip()],
    )
    db.add(asset)
    record_activity(
        db,
        event_type="media.imported",
        entity_type="media_asset",
        entity_id=asset.id,
        message=f"Imported {media_type} asset '{asset.filename}'",
        details={"media_type": media_type, "size_bytes": asset.file_size_bytes},
    )
    db.commit()
    db.refresh(asset)
    return asset, False


def save_uploaded_media_bytes(
    db: Session,
    *,
    filename: str,
    content: bytes,
    requested_type: str | None = None,
    tags: list[str] | None = None,
    settings: Settings | None = None,
) -> tuple[MediaAsset, bool]:
    """Persist a browser-uploaded file inside data/uploads and import it."""
    cfg = settings or get_settings()
    cfg.ensure_directories()
    uploads_dir = cfg.data_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    orig = Path(filename)
    ext = orig.suffix.lower()
    classify_extension(orig, requested_type)

    digest = hashlib.sha256(content).hexdigest()
    existing = db.scalar(select(MediaAsset).where(MediaAsset.sha256 == digest))
    if existing is not None:
        return existing, True

    safe_stem = sanitize_filename(orig.stem, fallback="upload")
    dest = ensure_within_directory(uploads_dir, uploads_dir / f"{digest[:12]}_{safe_stem}{ext}")
    dest.write_bytes(content)

    try:
        return import_local_media(
            db,
            raw_path=str(dest),
            requested_type=requested_type,
            tags=tags,
            allow_duplicate=False,
            settings=cfg,
        )
    except (FFmpegError, SecurityValidationError):
        dest.unlink(missing_ok=True)
        raise


def list_media_assets(
    db: Session, *, query: str | None = None, media_type: str | None = None
) -> list[MediaAsset]:
    stmt = select(MediaAsset).order_by(desc(MediaAsset.created_at))
    if media_type and media_type != "all":
        stmt = stmt.where(MediaAsset.media_type == media_type)
    if query:
        like_q = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                MediaAsset.filename.ilike(like_q),
                MediaAsset.source_path.ilike(like_q),
            )
        )
    return list(db.scalars(stmt).all())


def delete_media_asset(
    db: Session, asset_id: str, settings: Settings | None = None
) -> bool:
    """Remove asset metadata & generated thumbnail. Original source files are NEVER deleted."""
    cfg = settings or get_settings()
    asset = db.get(MediaAsset, asset_id)
    if asset is None:
        return False

    thumb_path = asset.thumbnail_path
    filename = asset.filename
    db.delete(asset)
    record_activity(
        db,
        event_type="media.deleted",
        entity_type="media_asset",
        entity_id=asset_id,
        message=f"Removed '{filename}' from Media Library (original file preserved)",
    )
    db.commit()

    if thumb_path:
        try:
            safe_thumb = ensure_within_directory(cfg.thumbnails_dir, Path(thumb_path))
            safe_thumb.unlink(missing_ok=True)
        except SecurityValidationError:
            pass
    return True
