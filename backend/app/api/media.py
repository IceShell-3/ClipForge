from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import SecurityValidationError, ensure_within_directory
from app.db.base import get_db
from app.db.models import MediaAsset
from app.services.ffmpeg import FFmpegError
from app.services.media import (
    delete_media_asset,
    import_local_media,
    list_media_assets,
    save_uploaded_media_bytes,
)

router = APIRouter(prefix="/api/media", tags=["media"])


class MediaImportRequest(BaseModel):
    path: str = Field(..., min_length=1)
    media_type: str | None = Field(default=None)
    tags: list[str] = Field(default_factory=list)
    allow_duplicate: bool = Field(default=False)


class MediaAssetResponse(BaseModel):
    id: str
    filename: str
    media_type: str
    source_path: str
    sha256: str
    file_size_bytes: int
    mime_type: str | None
    duration_seconds: float | None
    width: int | None
    height: int | None
    fps: float | None
    video_codec: str | None
    audio_codec: str | None
    has_audio: bool
    has_thumbnail: bool
    thumbnail_url: str | None
    stream_url: str
    metadata: dict[str, Any]
    tags: list[str]
    created_at: datetime


class MediaImportResponse(BaseModel):
    asset: MediaAssetResponse
    duplicate: bool


def serialize_media_asset(asset: MediaAsset) -> MediaAssetResponse:
    has_thumb = bool(asset.thumbnail_path and Path(asset.thumbnail_path).is_file())
    return MediaAssetResponse(
        id=asset.id,
        filename=asset.filename,
        media_type=asset.media_type,
        source_path=asset.source_path,
        sha256=asset.sha256,
        file_size_bytes=asset.file_size_bytes,
        mime_type=asset.mime_type,
        duration_seconds=asset.duration_seconds,
        width=asset.width,
        height=asset.height,
        fps=asset.fps,
        video_codec=asset.video_codec,
        audio_codec=asset.audio_codec,
        has_audio=asset.has_audio,
        has_thumbnail=has_thumb,
        thumbnail_url=f"/api/media/{asset.id}/thumbnail" if has_thumb else None,
        stream_url=f"/api/media/{asset.id}/stream",
        metadata=asset.metadata_json or {},
        tags=asset.tags_json or [],
        created_at=asset.created_at,
    )


@router.get("", response_model=list[MediaAssetResponse])
def get_media_library(
    q: str | None = Query(default=None),
    media_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[MediaAssetResponse]:
    assets = list_media_assets(db, query=q, media_type=media_type)
    return [serialize_media_asset(a) for a in assets]


@router.post("/import", response_model=MediaImportResponse)
def import_media(
    payload: MediaImportRequest, db: Session = Depends(get_db)
) -> MediaImportResponse:
    try:
        asset, duplicate = import_local_media(
            db,
            raw_path=payload.path,
            requested_type=payload.media_type,
            tags=payload.tags,
            allow_duplicate=payload.allow_duplicate,
            settings=get_settings(),
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FFmpegError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return MediaImportResponse(asset=serialize_media_asset(asset), duplicate=duplicate)


@router.post("/upload", response_model=MediaImportResponse)
async def upload_media(
    file: UploadFile = File(...),
    media_type: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> MediaImportResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    try:
        asset, duplicate = save_uploaded_media_bytes(
            db,
            filename=file.filename,
            content=content,
            requested_type=media_type,
            settings=get_settings(),
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FFmpegError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MediaImportResponse(asset=serialize_media_asset(asset), duplicate=duplicate)


@router.get("/{asset_id}", response_model=MediaAssetResponse)
def get_media_asset(asset_id: str, db: Session = Depends(get_db)) -> MediaAssetResponse:
    asset = db.get(MediaAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    return serialize_media_asset(asset)


@router.get("/{asset_id}/thumbnail")
def get_media_thumbnail(asset_id: str, db: Session = Depends(get_db)):
    asset = db.get(MediaAsset, asset_id)
    if asset is None or not asset.thumbnail_path:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    cfg = get_settings()
    try:
        thumb = ensure_within_directory(cfg.thumbnails_dir, Path(asset.thumbnail_path))
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not thumb.is_file():
        raise HTTPException(status_code=404, detail="Thumbnail file missing")
    return FileResponse(str(thumb), media_type="image/jpeg")


@router.api_route("/{asset_id}/stream", methods=["GET", "HEAD"])
def stream_media_asset(asset_id: str, request: Request, db: Session = Depends(get_db)):
    asset = db.get(MediaAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    file_path = Path(asset.source_path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Source media file not found on disk")

    file_size = file_path.stat().st_size
    media_type = asset.mime_type or "application/octet-stream"
    range_header = request.headers.get("range")

    if request.method == "HEAD":
        return StreamingResponse(
            iter(()),
            status_code=200,
            media_type=media_type,
            headers={"Accept-Ranges": "bytes", "Content-Length": str(file_size)},
        )

    if not range_header:
        return FileResponse(str(file_path), media_type=media_type, headers={"Accept-Ranges": "bytes"})

    # Parse HTTP Range: bytes=start-end
    try:
        unit, raw_range = range_header.split("=", 1)
        if unit.strip().lower() != "bytes":
            raise ValueError("Unsupported range unit")
        start_str, end_str = raw_range.split("-", 1)
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1
    except ValueError as exc:
        raise HTTPException(status_code=416, detail="Invalid Range header") from exc

    if start < 0 or start >= file_size or end < start:
        raise HTTPException(status_code=416, detail="Range not satisfiable")
    end = min(end, file_size - 1)
    chunk_length = end - start + 1

    def _iter_range():
        with file_path.open("rb") as f:
            f.seek(start)
            remaining = chunk_length
            while remaining > 0:
                data = f.read(min(65536, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(chunk_length),
    }
    return StreamingResponse(_iter_range(), status_code=206, media_type=media_type, headers=headers)


@router.delete("/{asset_id}")
def remove_media_asset(asset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    deleted = delete_media_asset(db, asset_id, settings=get_settings())
    if not deleted:
        raise HTTPException(status_code=404, detail="Media asset not found")
    return {"deleted": True, "id": asset_id, "original_file_preserved": True}
