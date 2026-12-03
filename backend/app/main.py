from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.media import router as media_router
from app.api.system import router as system_router
from app.core.config import Settings, get_settings
from app.db.base import Base, init_engine
import app.db.models  # noqa: F401


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        cfg.ensure_directories()
        engine = init_engine(cfg)
        Base.metadata.create_all(bind=engine)
        yield

    app = FastAPI(
        title="ClipForge AI API",
        version="0.1.0",
        description="Local-first AI video clipping studio backend (PostgreSQL/SaaS ready).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system_router)
    app.include_router(media_router)
    return app


app = create_app()
