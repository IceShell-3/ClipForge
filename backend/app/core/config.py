from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_prefix="CLIPFORGE_",
        extra="ignore",
    )

    env: str = Field(default="development")
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8765)
    cors_origins: str = Field(
        default=(
            "http://localhost:3000,http://127.0.0.1:3000,"
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:4173,http://127.0.0.1:4173,"
            "http://localhost:8765,http://127.0.0.1:8765,null"
        )
    )

    data_dir: str = Field(default=str(REPO_ROOT / "data"))
    database_url: str | None = Field(default=None)

    ffmpeg_path: str = Field(default="")
    ffprobe_path: str = Field(default="")
    max_concurrent_renders: int = Field(default=2, ge=1, le=8)
    default_encoder: str = Field(default="auto")

    external_ai_consent: bool = Field(default=False)

    ollama_base_url: str = Field(default="http://127.0.0.1:11434")
    ollama_model: str = Field(default="llama3.2")
    ollama_hook_timeout_ms: int = Field(default=5000, ge=500, le=60000)

    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = (REPO_ROOT / p).resolve()
        return p

    @property
    def thumbnails_dir(self) -> Path:
        return self.data_path / "thumbnails"

    @property
    def exports_dir(self) -> Path:
        return self.data_path / "exports"

    @property
    def edls_dir(self) -> Path:
        return self.data_path / "edls"

    @property
    def logs_dir(self) -> Path:
        return self.data_path / "logs"

    @property
    def captions_dir(self) -> Path:
        return self.data_path / "captions"

    @property
    def models_dir(self) -> Path:
        return self.data_path / "models"

    @property
    def reframe_dir(self) -> Path:
        return self.data_path / "reframe"

    @property
    def config_dir(self) -> Path:
        return REPO_ROOT / "config"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            if self.database_url.startswith("sqlite:///./"):
                rel = self.database_url.removeprefix("sqlite:///./")
                abs_path = (REPO_ROOT / rel).resolve()
                return f"sqlite:///{abs_path.as_posix()}"
            return self.database_url
        db_file = (self.data_path / "clipforge.db").resolve()
        return f"sqlite:///{db_file.as_posix()}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_directories(self) -> None:
        for d in (
            self.data_path,
            self.thumbnails_dir,
            self.exports_dir,
            self.edls_dir,
            self.logs_dir,
            self.captions_dir,
            self.models_dir,
            self.reframe_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
