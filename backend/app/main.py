from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dashboard import router as dashboard_router
from app.api.media import router as media_router
from app.api.projects import router as projects_router
from app.api.renders import router as renders_router
from app.api.system import router as system_router
from app.core.config import Settings, get_settings
from app.db.base import Base, get_session_factory, init_engine
import app.db.models  # noqa: F401
from app.services.render import RenderQueueManager


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        cfg.ensure_directories()
        engine = init_engine(cfg)
        Base.metadata.create_all(bind=engine)
        queue = RenderQueueManager(get_session_factory(), cfg)
        queue.start()
        app_instance.state.render_queue = queue
        try:
            yield
        finally:
            queue.shutdown()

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
    app.include_router(projects_router)
    app.include_router(renders_router)
    app.include_router(dashboard_router)
    return app


app = create_app()
