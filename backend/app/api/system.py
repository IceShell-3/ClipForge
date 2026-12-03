from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.services.system import get_system_capabilities, load_editing_profiles

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "clipforge-api", "version": "0.1.0"}


@router.get("/system/capabilities")
def system_capabilities(refresh: bool = Query(default=False)) -> dict:
    return get_system_capabilities(get_settings(), refresh=refresh)


@router.get("/system/profiles")
def list_editing_profiles() -> dict:
    return {"profiles": load_editing_profiles(get_settings())}
