from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import SecurityValidationError, ensure_within_directory
from app.db.base import get_db
from app.db.models import Clip, RenderJob
from app.services.render import RenderQueueManager

router = APIRouter(prefix="/api/renders", tags=["renders"])

ALLOWED_ENCODERS = {"auto", "h264_nvenc", "h264_amf", "h264_qsv", "libx264"}


class RenderCreateRequest(BaseModel):
    clip_id: str = Field(..., min_length=1)
    encoder: str = Field(default="auto")


class RenderJobResponse(BaseModel):
    id: str
    project_id: str
    clip_id: str
    clip_title: str | None
    status: str
    progress_pct: float
    eta_seconds: float | None
    encoder_requested: str
    encoder_used: str | None
    edl_version: int
    output_path: str | None
    has_output: bool
    download_url: str | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


def _get_queue(request: Request) -> RenderQueueManager:
    queue: RenderQueueManager | None = getattr(request.app.state, "render_queue", None)
    if queue is None:
        raise HTTPException(status_code=503, detail="Render queue not initialized")
    return queue


def serialize_render_job(job: RenderJob, clip_title: str | None = None) -> RenderJobResponse:
    has_out = bool(job.output_path and Path(job.output_path).is_file())
    return RenderJobResponse(
        id=job.id,
        project_id=job.project_id,
        clip_id=job.clip_id,
        clip_title=clip_title,
        status=job.status,
        progress_pct=job.progress_pct,
        eta_seconds=job.eta_seconds,
        encoder_requested=job.encoder_requested,
        encoder_used=job.encoder_used,
        edl_version=job.edl_version,
        output_path=job.output_path,
        has_output=has_out,
        download_url=f"/api/renders/{job.id}/download" if has_out else None,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
    )


@router.get("", response_model=list[RenderJobResponse])
def list_render_jobs(db: Session = Depends(get_db)) -> list[RenderJobResponse]:
    jobs = list(db.scalars(select(RenderJob).order_by(desc(RenderJob.created_at))).all())
    clip_ids = {j.clip_id for j in jobs}
    clips_map: dict[str, str] = {}
    if clip_ids:
        for c in db.scalars(select(Clip).where(Clip.id.in_(clip_ids))).all():
            clips_map[c.id] = c.title
    return [serialize_render_job(j, clips_map.get(j.clip_id)) for j in jobs]


@router.post("", response_model=RenderJobResponse, status_code=202)
def enqueue_render_job(
    payload: RenderCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> RenderJobResponse:
    if payload.encoder not in ALLOWED_ENCODERS:
        raise HTTPException(status_code=400, detail=f"Unsupported encoder: {payload.encoder}")
    clip = db.get(Clip, payload.clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    queue = _get_queue(request)
    try:
        job = queue.enqueue(db, clip=clip, encoder_requested=payload.encoder)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serialize_render_job(job, clip.title)


@router.get("/{job_id}", response_model=RenderJobResponse)
def get_render_job(job_id: str, db: Session = Depends(get_db)) -> RenderJobResponse:
    job = db.get(RenderJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    clip = db.get(Clip, job.clip_id)
    return serialize_render_job(job, clip.title if clip else None)


@router.get("/{job_id}/logs")
def get_render_logs(job_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = db.get(RenderJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    if not job.log_path:
        return {"job_id": job_id, "logs": ""}
    try:
        safe_log = ensure_within_directory(get_settings().logs_dir, Path(job.log_path))
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not safe_log.is_file():
        return {"job_id": job_id, "logs": ""}
    return {"job_id": job_id, "logs": safe_log.read_text(encoding="utf-8", errors="replace")}


@router.post("/{job_id}/cancel", response_model=RenderJobResponse)
def cancel_render_job(
    job_id: str, request: Request, db: Session = Depends(get_db)
) -> RenderJobResponse:
    queue = _get_queue(request)
    job = queue.cancel(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    clip = db.get(Clip, job.clip_id)
    return serialize_render_job(job, clip.title if clip else None)


@router.post("/{job_id}/retry", response_model=RenderJobResponse, status_code=202)
def retry_render_job(
    job_id: str, request: Request, db: Session = Depends(get_db)
) -> RenderJobResponse:
    queue = _get_queue(request)
    job = queue.retry(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Render job or clip not found")
    clip = db.get(Clip, job.clip_id)
    return serialize_render_job(job, clip.title if clip else None)


@router.get("/{job_id}/download")
def download_render_output(job_id: str, db: Session = Depends(get_db)):
    job = db.get(RenderJob, job_id)
    if job is None or not job.output_path:
        raise HTTPException(status_code=404, detail="Render output not found")
    try:
        safe_out = ensure_within_directory(get_settings().exports_dir, Path(job.output_path))
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not safe_out.is_file():
        raise HTTPException(status_code=404, detail="Rendered file missing on disk")
    return FileResponse(
        str(safe_out),
        media_type="video/mp4",
        filename=safe_out.name,
        content_disposition_type="inline",
    )
