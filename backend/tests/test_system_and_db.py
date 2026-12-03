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
    }.issubset(tables)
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
