from __future__ import annotations

import shutil
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import get_db
from app.db.models import ActivityLog, Campaign, Clip, MediaAsset, Project, RenderJob
from app.services.system import calculate_directory_size_bytes

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return strictly real, persisted workspace statistics — never fabricated values."""
    cfg = get_settings()
    cfg.ensure_directories()

    total_projects = db.scalar(select(func.count(Project.id))) or 0
    total_media_assets = db.scalar(select(func.count(MediaAsset.id))) or 0
    generated_clips = db.scalar(select(func.count(Clip.id))) or 0
    approved_clips = (
        db.scalar(select(func.count(Clip.id)).where(Clip.status == "approved")) or 0
    )
    rejected_clips = (
        db.scalar(select(func.count(Clip.id)).where(Clip.status == "rejected")) or 0
    )
    processing_jobs = (
        db.scalar(
            select(func.count(RenderJob.id)).where(RenderJob.status.in_(["queued", "running"]))
        )
        or 0
    )
    completed_renders = (
        db.scalar(select(func.count(RenderJob.id)).where(RenderJob.status == "completed")) or 0
    )
    active_campaigns = (
        db.scalar(select(func.count(Campaign.id)).where(Campaign.status == "active")) or 0
    )

    recent_rows = list(
        db.scalars(select(ActivityLog).order_by(desc(ActivityLog.created_at)).limit(15)).all()
    )

    disk = shutil.disk_usage(cfg.data_path)
    app_data_bytes = calculate_directory_size_bytes(cfg.data_path)
    exports_bytes = calculate_directory_size_bytes(cfg.exports_dir)
    thumbnails_bytes = calculate_directory_size_bytes(cfg.thumbnails_dir)

    return {
        "metrics": {
            "total_projects": total_projects,
            "total_media_assets": total_media_assets,
            "generated_clips": generated_clips,
            "approved_clips": approved_clips,
            "rejected_clips": rejected_clips,
            "processing_jobs": processing_jobs,
            "completed_renders": completed_renders,
            "active_campaigns": active_campaigns,
            # Phase 5 analytics/earnings are explicitly zero until real tracking entries exist
            "total_views": 0,
            "estimated_earnings_usd": 0.0,
            "confirmed_earnings_usd": 0.0,
        },
        "storage": {
            "data_dir": str(cfg.data_path),
            "app_data_bytes": app_data_bytes,
            "exports_bytes": exports_bytes,
            "thumbnails_bytes": thumbnails_bytes,
            "disk_free_gb": round(disk.free / (1024**3), 2),
            "disk_total_gb": round(disk.total / (1024**3), 2),
        },
        "recent_activity": [
            {
                "id": row.id,
                "event_type": row.event_type,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "message": row.message,
                "created_at": row.created_at.isoformat(),
            }
            for row in recent_rows
        ],
    }
