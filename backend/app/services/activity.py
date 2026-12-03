from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.db.models import ActivityLog


def record_activity(
    db: Session,
    *,
    event_type: str,
    entity_type: str,
    entity_id: str | None,
    message: str,
    details: dict[str, Any] | None = None,
) -> ActivityLog:
    entry = ActivityLog(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        message=message,
        details_json=details or {},
    )
    db.add(entry)
    return entry
