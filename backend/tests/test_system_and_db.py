from __future__ import annotations

from pathlib import Path
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.core.config import Settings
from app.core.security import (
    SecurityValidationError,
    classify_extension,
    ensure_within_directory,
)
from app.db.base import create_db_engine
from app.services.ffmpeg import run_safe_subprocess


def test_alembic_upgrade_creates_all_core_tables(tmp_path: Path):
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_db_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {
        "campaigns",
        "media_assets",
        "projects",
        "clips",
        "render_jobs",
        "activity_logs",
        "analysis_jobs",
        "analysis_suggestions",
    }.issubset(tables)
    clip_columns = {column["name"] for column in inspect(engine).get_columns("clips")}
    assert "caption_cues_json" in clip_columns
    assert "caption_ass_path" in clip_columns
    engine.dispose()


def test_security_path_containment_blocks_traversal(tmp_path: Path):
    base = tmp_path / "safe"
    base.mkdir()
    inside = base / "clip.mp4"
    assert ensure_within_directory(base, inside) == inside.resolve()

    escaped = base / ".." / "outside.mp4"
    with pytest.raises(SecurityValidationError):
        ensure_within_directory(base, escaped)


def test_security_rejects_unsupported_extensions(tmp_path: Path):
    with pytest.raises(SecurityValidationError):
        classify_extension(tmp_path / "script.exe")
    assert classify_extension(tmp_path / "clip.mp4") == "video"
    assert classify_extension(tmp_path / "logo.png", requested_type="logo") == "logo"


def test_safe_subprocess_rejects_non_list():
    with pytest.raises(ValueError):
        run_safe_subprocess("ffmpeg -version")  # type: ignore[arg-type]


def test_health_and_system_capabilities_endpoint(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    caps_res = client.get("/api/system/capabilities")
    assert caps_res.status_code == 200
    caps = caps_res.json()

    assert caps["cpu"]["logical_cores"] >= 1
    assert caps["memory"]["total_gb"] > 0
    assert caps["ffmpeg"]["available"] is True
    assert caps["ffprobe"]["available"] is True
    assert caps["encoders"]["recommended"] in (
        "h264_nvenc",
        "h264_amf",
        "h264_qsv",
        "libx264",
    )
    assert caps["encoders"]["cpu_fallback"] is True


def test_editing_profiles_loaded_from_config(client):
    res = client.get("/api/system/profiles")
    assert res.status_code == 200
    ids = {p["id"] for p in res.json()["profiles"]}
    assert {
        "gaming",
        "podcasts",
        "comedy",
        "educational",
        "action_sports",
        "technology",
        "campaign_advertising",
    }.issubset(ids)


def test_cors_allows_electron_file_origin_null(client):
    """Electron loadFile() sends Origin: null on fetch requests to 127.0.0.1."""
    res = client.get("/api/dashboard", headers={"Origin": "null"})
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "null"

    preflight = client.options(
        "/api/media/import",
        headers={
            "Origin": "null",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "null"

    # Also verify arbitrary local loopback origins (Chrome/Edge/Firefox/Safari dev ports)
    for origin in ("http://localhost:8765", "http://127.0.0.1:8765", "http://localhost:3000"):
        loop_res = client.get("/api/dashboard", headers={"Origin": origin})
        assert loop_res.status_code == 200
        assert loop_res.headers.get("access-control-allow-origin") == origin
