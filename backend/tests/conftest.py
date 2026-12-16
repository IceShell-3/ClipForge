from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    data_dir = tmp_path / "data"
    db_file = data_dir / "test_clipforge.db"
    monkeypatch.setenv("CLIPFORGE_EXTERNAL_AI_CONSENT", "false")
    monkeypatch.setenv("CLIPFORGE_GEMINI_API_KEY", "")
    monkeypatch.setenv("CLIPFORGE_DATA_DIR", str(data_dir))
    monkeypatch.setenv("CLIPFORGE_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    get_settings.cache_clear()
    cfg = Settings(
        env="test",
        data_dir=str(data_dir),
        database_url=f"sqlite:///{db_file.as_posix()}",
        external_ai_consent=False,
        gemini_api_key="",
    )
    cfg.ensure_directories()
    get_settings.cache_clear()
    return cfg


@pytest.fixture()
def client(test_settings: Settings):
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()
