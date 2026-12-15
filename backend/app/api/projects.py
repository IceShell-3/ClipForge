from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import SecurityValidationError, ensure_within_directory
from app.db.base import get_db
from app.db.models import Clip, MediaAsset, Project
from app.services.activity import record_activity
from app.services.edl import (
    ASPECT_RATIO_DIMENSIONS,
    VALID_REFRAME_MODES,
    build_edl_v1,
    persist_edl_file,
)
from app.services.reframe.queue import ReframeQueue

router = APIRouter(prefix="/api", tags=["projects"])


def _reframe_queue(request: Request) -> ReframeQueue:
    queue = getattr(request.app.state, "reframe_queue", None)
    if queue is None:
        raise HTTPException(status_code=503, detail="Reframe queue is not running")
    return queue


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    editing_profile: str = Field(default="podcasts", max_length=64)
    target_platform: str = Field(default="tiktok", max_length=32)
    source_asset_id: str | None = Field(default=None)


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    editing_profile: str | None = Field(default=None, max_length=64)
    target_platform: str | None = Field(default=None, max_length=32)
    source_asset_id: str | None = Field(default=None)


class ClipCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    source_asset_id: str | None = Field(default=None)
    start_time: float = Field(..., ge=0.0)
    end_time: float = Field(..., gt=0.0)
    aspect_ratio: str = Field(default="9:16")
    reframe_mode: str = Field(default="center_crop")

    @model_validator(mode="after")
    def validate_clip_bounds(self) -> ClipCreateRequest:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be strictly greater than start_time")
        if self.aspect_ratio not in ASPECT_RATIO_DIMENSIONS:
            raise ValueError(f"Unsupported aspect_ratio: {self.aspect_ratio}")
        if self.reframe_mode not in VALID_REFRAME_MODES:
            raise ValueError(f"Unsupported reframe_mode: {self.reframe_mode}")
        return self


class ClipUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    start_time: float | None = Field(default=None, ge=0.0)
    end_time: float | None = Field(default=None, gt=0.0)
    aspect_ratio: str | None = Field(default=None)
    reframe_mode: str | None = Field(default=None)
    status: str | None = Field(default=None)


class ClipResponse(BaseModel):
    id: str
    project_id: str
    source_asset_id: str
    title: str
    start_time: float
    end_time: float
    duration_seconds: float
    aspect_ratio: str
    reframe_mode: str
    reframe_track_status: str
    reframe_track_path: str | None
    status: str
    ai_score: float | None
    selection_rationale: str | None
    edl_version: int
    edl: dict[str, Any]
    output_path: str | None
    has_export: bool
    export_url: str | None
    caption_cues: dict[str, Any] | None = None
    caption_ass_path: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    editing_profile: str
    target_platform: str
    source_asset_id: str | None
    clip_count: int
    created_at: datetime
    updated_at: datetime


def serialize_clip(clip: Clip) -> ClipResponse:
    has_export = bool(clip.output_path and Path(clip.output_path).is_file())
    return ClipResponse(
        id=clip.id,
        project_id=clip.project_id,
        source_asset_id=clip.source_asset_id,
        title=clip.title,
        start_time=clip.start_time,
        end_time=clip.end_time,
        duration_seconds=round(clip.end_time - clip.start_time, 3),
        aspect_ratio=clip.aspect_ratio,
        reframe_mode=clip.reframe_mode,
        reframe_track_status=clip.reframe_track_status,
        reframe_track_path=clip.reframe_track_path,
        status=clip.status,
        ai_score=clip.ai_score,
        selection_rationale=clip.selection_rationale,
        edl_version=clip.edl_version,
        edl=clip.edl_json or {},
        output_path=clip.output_path,
        has_export=has_export,
        export_url=f"/api/clips/{clip.id}/export" if has_export else None,
        caption_cues=clip.caption_cues_json,
        caption_ass_path=clip.caption_ass_path,
        created_at=clip.created_at,
        updated_at=clip.updated_at,
    )


def serialize_project(project: Project) -> ProjectResponse:
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        editing_profile=project.editing_profile,
        target_platform=project.target_platform,
        source_asset_id=project.source_asset_id,
        clip_count=len(project.clips),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("/projects", response_model=list[ProjectResponse])
def list_projects(db: Session = Depends(get_db)) -> list[ProjectResponse]:
    projects = list(db.scalars(select(Project).order_by(desc(Project.updated_at))).all())
    return [serialize_project(p) for p in projects]


@router.post("/projects", response_model=ProjectResponse, status_code=201)
def create_project(
    payload: ProjectCreateRequest, db: Session = Depends(get_db)
) -> ProjectResponse:
    if payload.source_asset_id:
        asset = db.get(MediaAsset, payload.source_asset_id)
        if asset is None:
            raise HTTPException(status_code=404, detail="Source media asset not found")

    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        editing_profile=payload.editing_profile,
        target_platform=payload.target_platform,
        source_asset_id=payload.source_asset_id,
    )
    db.add(project)
    record_activity(
        db,
        event_type="project.created",
        entity_type="project",
        entity_id=project.id,
        message=f"Created project '{project.name}'",
        details={"profile": project.editing_profile, "platform": project.target_platform},
    )
    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)) -> ProjectResponse:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return serialize_project(project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str, payload: ProjectUpdateRequest, db: Session = Depends(get_db)
) -> ProjectResponse:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    if payload.source_asset_id is not None:
        if payload.source_asset_id and db.get(MediaAsset, payload.source_asset_id) is None:
            raise HTTPException(status_code=404, detail="Source media asset not found")
        project.source_asset_id = payload.source_asset_id or None
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description.strip()
    if payload.editing_profile is not None:
        project.editing_profile = payload.editing_profile
    if payload.target_platform is not None:
        project.target_platform = payload.target_platform

    db.commit()
    db.refresh(project)
    return serialize_project(project)


@router.delete("/projects/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    cfg = get_settings()
    export_paths = [c.output_path for c in project.clips if c.output_path]
    name = project.name
    db.delete(project)
    record_activity(
        db,
        event_type="project.deleted",
        entity_type="project",
        entity_id=project_id,
        message=f"Deleted project '{name}' and derived clip exports (original media preserved)",
    )
    db.commit()

    for raw in export_paths:
        try:
            safe = ensure_within_directory(cfg.exports_dir, Path(raw))
            safe.unlink(missing_ok=True)
        except SecurityValidationError:
            pass

    return {"deleted": True, "id": project_id, "original_media_preserved": True}


@router.get("/projects/{project_id}/clips", response_model=list[ClipResponse])
def list_project_clips(project_id: str, db: Session = Depends(get_db)) -> list[ClipResponse]:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    clips = list(
        db.scalars(
            select(Clip).where(Clip.project_id == project_id).order_by(desc(Clip.created_at))
        ).all()
    )
    return [serialize_clip(c) for c in clips]


@router.post("/projects/{project_id}/clips", response_model=ClipResponse, status_code=201)
def create_clip(
    project_id: str,
    payload: ClipCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ClipResponse:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    asset_id = payload.source_asset_id or project.source_asset_id
    if not asset_id:
        raise HTTPException(status_code=400, detail="Project has no source_asset_id assigned")
    asset = db.get(MediaAsset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Source media asset not found")

    if asset.duration_seconds is not None and payload.end_time > asset.duration_seconds + 0.25:
        raise HTTPException(
            status_code=400,
            detail=f"end_time ({payload.end_time}s) exceeds video duration ({asset.duration_seconds}s)",
        )

    clip = Clip(
        project_id=project.id,
        source_asset_id=asset.id,
        title=payload.title.strip(),
        start_time=round(payload.start_time, 3),
        end_time=round(payload.end_time, 3),
        aspect_ratio=payload.aspect_ratio,
        reframe_mode=payload.reframe_mode,
        status="draft",
        edl_version=1,
    )
    db.add(clip)
    db.flush()

    edl = build_edl_v1(clip=clip, source_asset=asset)
    clip.edl_json = edl
    persist_edl_file(clip.id, clip.edl_version, edl, get_settings())

    record_activity(
        db,
        event_type="clip.created",
        entity_type="clip",
        entity_id=clip.id,
        message=f"Created clip '{clip.title}' ({clip.start_time:.1f}s–{clip.end_time:.1f}s, {clip.aspect_ratio})",
    )
    db.commit()
    db.refresh(clip)
    if clip.reframe_mode == "follow_subject":
        _reframe_queue(request).enqueue(db, clip.id)
    return serialize_clip(clip)


@router.patch("/clips/{clip_id}", response_model=ClipResponse)
def update_clip(
    clip_id: str,
    payload: ClipUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ClipResponse:
    clip = db.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    asset = db.get(MediaAsset, clip.source_asset_id)
    prev_reframe_mode = clip.reframe_mode

    new_start = payload.start_time if payload.start_time is not None else clip.start_time
    new_end = payload.end_time if payload.end_time is not None else clip.end_time
    if new_end <= new_start:
        raise HTTPException(status_code=400, detail="end_time must be greater than start_time")
    if asset and asset.duration_seconds and new_end > asset.duration_seconds + 0.25:
        raise HTTPException(status_code=400, detail="end_time exceeds video duration")

    changed_edl = False
    changed_reframe_inputs = False
    if payload.title is not None:
        clip.title = payload.title.strip()
        changed_edl = True
    if payload.start_time is not None:
        clip.start_time = round(payload.start_time, 3)
        changed_edl = True
        changed_reframe_inputs = True
    if payload.end_time is not None:
        clip.end_time = round(payload.end_time, 3)
        changed_edl = True
        changed_reframe_inputs = True
    if payload.aspect_ratio is not None:
        if payload.aspect_ratio not in ASPECT_RATIO_DIMENSIONS:
            raise HTTPException(status_code=400, detail="Unsupported aspect_ratio")
        clip.aspect_ratio = payload.aspect_ratio
        changed_edl = True
        changed_reframe_inputs = True
    if payload.reframe_mode is not None:
        if payload.reframe_mode not in VALID_REFRAME_MODES:
            raise HTTPException(status_code=400, detail="Unsupported reframe_mode")
        clip.reframe_mode = payload.reframe_mode
        changed_edl = True
        changed_reframe_inputs = True
    if payload.status is not None:
        if payload.status not in {"draft", "rendered", "approved", "rejected"}:
            raise HTTPException(status_code=400, detail="Invalid clip status")
        clip.status = payload.status

    if changed_edl and asset is not None:
        clip.edl_version += 1
        edl = build_edl_v1(clip=clip, source_asset=asset)
        clip.edl_json = edl
        persist_edl_file(clip.id, clip.edl_version, edl, get_settings())

    db.commit()
    db.refresh(clip)
    reframe = _reframe_queue(request)
    if clip.reframe_mode == "follow_subject":
        if (
            prev_reframe_mode != "follow_subject"
            or changed_reframe_inputs
            or payload.reframe_mode is not None
        ):
            reframe.enqueue(db, clip.id)
    elif prev_reframe_mode == "follow_subject":
        reframe.cancel_for_clip(db, clip.id)
    return serialize_clip(clip)


@router.get("/clips/{clip_id}/edl")
def get_clip_edl(clip_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clip = db.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    return clip.edl_json or {}


@router.get("/clips/{clip_id}/export")
def download_clip_export(clip_id: str, db: Session = Depends(get_db)):
    clip = db.get(Clip, clip_id)
    if clip is None or not clip.output_path:
        raise HTTPException(status_code=404, detail="Clip export not found")
    cfg = get_settings()
    try:
        safe_out = ensure_within_directory(cfg.exports_dir, Path(clip.output_path))
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not safe_out.is_file():
        raise HTTPException(status_code=404, detail="Export file missing on disk")
    return FileResponse(str(safe_out), media_type="video/mp4", filename=safe_out.name)


@router.delete("/clips/{clip_id}")
def delete_clip(
    clip_id: str, request: Request, db: Session = Depends(get_db)
) -> dict[str, Any]:
    clip = db.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="Clip not found")
    track_path = clip.reframe_track_path
    _reframe_queue(request).cancel_for_clip(db, clip_id)
    out_path = clip.output_path
    db.delete(clip)
    db.commit()
    cfg = get_settings()
    if out_path:
        try:
            safe = ensure_within_directory(cfg.exports_dir, Path(out_path))
            safe.unlink(missing_ok=True)
        except SecurityValidationError:
            pass
    if track_path:
        try:
            safe_track = ensure_within_directory(cfg.reframe_dir, Path(track_path))
            safe_track.unlink(missing_ok=True)
        except SecurityValidationError:
            pass
    return {"deleted": True, "id": clip_id}
