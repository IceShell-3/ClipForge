from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.projects import serialize_clip
from app.core.config import get_settings
from app.db.base import get_db
from app.db.models import AnalysisJob, AnalysisSuggestion, MediaAsset
from app.services.analysis.captions import build_tiktok_captions
from app.services.analysis import gemini_hook
from app.services.analysis.jobs import AnalysisQueue, accept_suggestion, nudge_suggestion

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class AnalysisCreateRequest(BaseModel):
    media_asset_id: str = Field(..., min_length=1)
    editing_profile: str = Field(..., min_length=1, max_length=64)
    source_has_captions: bool = Field(default=False)
    prompt: str | None = None


class NudgeRequest(BaseModel):
    edge: str = Field(..., pattern="^(start|end)$")


class SuggestionResponse(BaseModel):
    id: str
    rank: int
    start_time: float
    end_time: float
    score: float
    reason: str
    excerpt: str
    components: dict[str, Any]
    accepted_clip_id: str | None
    caption_lines: list[dict[str, Any]] = Field(default_factory=list)


class AnalysisJobResponse(BaseModel):
    id: str
    asset_id: str
    editing_profile: str
    status: str
    stage: str
    progress_pct: float
    error_message: str | None
    whisper_model: str
    device: str | None
    source_has_captions: bool
    duration_seconds: float | None
    hook_source: str
    ollama_model: str | None
    gemini_allowed: bool
    prompt: str | None
    match_source: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    suggestions: list[SuggestionResponse]


def _queue(request: Request) -> AnalysisQueue:
    queue = getattr(request.app.state, "analysis_queue", None)
    if queue is None:
        raise HTTPException(status_code=503, detail="Analysis queue is not running")
    return queue


def serialize_job(db: Session, job: AnalysisJob) -> AnalysisJobResponse:
    suggestions = list(
        db.scalars(
            select(AnalysisSuggestion)
            .where(AnalysisSuggestion.job_id == job.id)
            .order_by(AnalysisSuggestion.rank)
        ).all()
    )
    asset = db.get(MediaAsset, job.asset_id)
    source = Path(asset.source_path) if asset is not None else Path("missing.mp4")
    return AnalysisJobResponse(
        id=job.id,
        asset_id=job.asset_id,
        editing_profile=job.editing_profile,
        status=job.status,
        stage=job.stage,
        progress_pct=job.progress_pct,
        error_message=job.error_message,
        whisper_model=job.whisper_model,
        device=job.device,
        source_has_captions=bool(job.source_has_captions),
        duration_seconds=job.duration_seconds,
        hook_source=job.hook_source,
        ollama_model=job.ollama_model,
        gemini_allowed=gemini_hook.gemini_allowed(get_settings()),
        prompt=job.prompt,
        match_source=job.match_source,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        suggestions=[
            SuggestionResponse(
                id=item.id,
                rank=item.rank,
                start_time=item.start_time,
                end_time=item.end_time,
                score=item.score,
                reason=item.reason,
                excerpt=item.excerpt,
                components=item.components_json or {},
                accepted_clip_id=item.accepted_clip_id,
                caption_lines=_caption_lines(job, item, source),
            )
            for item in suggestions
        ],
    )


def _caption_lines(job: AnalysisJob, item: AnalysisSuggestion, source: Path) -> list[dict[str, Any]]:
    built = build_tiktok_captions(
        words=list(job.words_json or []),
        clip_start=item.start_time,
        clip_end=item.end_time,
        width=1080,
        height=1920,
        streams=list(job.streams_json or []),
        source_path=source,
        burned_in_captions=bool(job.source_has_captions),
    )
    if built is None:
        return []
    return list(built["preview_lines"])


@router.post("", response_model=AnalysisJobResponse)
def start_analysis(
    payload: AnalysisCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AnalysisJobResponse:
    asset = db.get(MediaAsset, payload.media_asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Media asset not found")
    prompt = None if payload.prompt is None else (payload.prompt.strip() or None)
    if prompt is not None and len(prompt) > 200:
        raise HTTPException(status_code=400, detail="Prompt must be 200 characters or fewer")
    try:
        job = _queue(request).enqueue(
            db,
            asset=asset,
            editing_profile=payload.editing_profile,
            source_has_captions=payload.source_has_captions,
            prompt=prompt,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return serialize_job(db, job)


@router.get("/{job_id}", response_model=AnalysisJobResponse)
def get_analysis(job_id: str, db: Session = Depends(get_db)) -> AnalysisJobResponse:
    job = db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return serialize_job(db, job)


@router.get("", response_model=AnalysisJobResponse | None)
def latest_analysis(
    media_asset_id: str = Query(...),
    db: Session = Depends(get_db),
) -> AnalysisJobResponse | None:
    job = db.scalar(
        select(AnalysisJob)
        .where(AnalysisJob.asset_id == media_asset_id)
        .order_by(AnalysisJob.created_at.desc())
    )
    if job is None:
        return None
    return serialize_job(db, job)


@router.post("/{job_id}/cancel", response_model=AnalysisJobResponse)
def cancel_analysis(job_id: str, request: Request, db: Session = Depends(get_db)) -> AnalysisJobResponse:
    job = _queue(request).cancel(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return serialize_job(db, job)


@router.post("/suggestions/{suggestion_id}/nudge", response_model=AnalysisJobResponse)
def nudge_analysis(
    suggestion_id: str,
    payload: NudgeRequest,
    db: Session = Depends(get_db),
) -> AnalysisJobResponse:
    try:
        suggestion, _message = nudge_suggestion(db, suggestion_id, payload.edge, get_settings())
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    job = db.get(AnalysisJob, suggestion.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return serialize_job(db, job)


@router.post("/suggestions/{suggestion_id}/accept")
def accept_analysis(
    suggestion_id: str, request: Request, db: Session = Depends(get_db)
) -> dict[str, Any]:
    reframe = getattr(request.app.state, "reframe_queue", None)
    try:
        project, clip = accept_suggestion(
            db, suggestion_id, get_settings(), reframe_queue=reframe
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"project_id": project.id, "clip_id": clip.id, "clip": serialize_clip(clip).model_dump(mode="json")}
