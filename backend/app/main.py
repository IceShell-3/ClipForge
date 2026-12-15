from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.analysis import router as analysis_router
from app.api.dashboard import router as dashboard_router
from app.api.media import router as media_router
from app.api.projects import router as projects_router
from app.api.renders import router as renders_router
from app.api.system import router as system_router
from app.core.config import REPO_ROOT, Settings, get_settings
from app.db.base import Base, get_session_factory, init_engine
import app.db.models  # noqa: F401
from app.db.base import ensure_runtime_schema
from app.services.analysis.jobs import AnalysisQueue
from app.services.reframe.queue import ReframeQueue
from app.services.render import RenderQueueManager


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        cfg.ensure_directories()
        engine = init_engine(cfg)
        Base.metadata.create_all(bind=engine)
        ensure_runtime_schema(engine)
        queue = RenderQueueManager(get_session_factory(), cfg)
        queue.start()
        analysis = AnalysisQueue(get_session_factory(), cfg)
        analysis.start()
        reframe = ReframeQueue(get_session_factory(), cfg)
        reframe.start()
        app_instance.state.render_queue = queue
        app_instance.state.analysis_queue = analysis
        app_instance.state.reframe_queue = reframe
        try:
            yield
        finally:
            reframe.shutdown()
            analysis.shutdown()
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
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system_router)
    app.include_router(media_router)
    app.include_router(projects_router)
    app.include_router(renders_router)
    app.include_router(dashboard_router)
    app.include_router(analysis_router)

    # Serve built studio frontend on same origin (127.0.0.1:8765) for Electron & local browser
    dist_dir = REPO_ROOT / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    index_html = dist_dir / "index.html"
    if assets_dir.is_dir() and index_html.is_file():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_index():
            return FileResponse(str(index_html))

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str):
            if full_path.startswith("api/") or full_path == "api":
                raise HTTPException(status_code=404, detail="API endpoint not found")
            return FileResponse(str(index_html))

    return app


app = create_app()
