from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class EngineSettings:
    """Engine settings. No secrets. Paths from env or defaults."""

    ffmpeg_path: str = ""
    ffprobe_path: str = ""
    cache_dir: Path = Path()
    workspace_dir: Path = Path()

    @classmethod
    def load(cls) -> EngineSettings:
        cache = Path(os.environ.get("CLIPFORGE_ENGINE_CACHE", REPO_ROOT / "engine" / ".cache"))
        workspace = Path(
            os.environ.get("CLIPFORGE_WORKSPACE", cache / "workspace")
        )
        return cls(
            ffmpeg_path=os.environ.get("CLIPFORGE_FFMPEG_PATH", "").strip(),
            ffprobe_path=os.environ.get("CLIPFORGE_FFPROBE_PATH", "").strip(),
            cache_dir=cache,
            workspace_dir=workspace,
        )

    @property
    def db_path(self) -> Path:
        return self.workspace_dir / "projects.db"

    def ensure_directories(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "fixtures").mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "doctor").mkdir(parents=True, exist_ok=True)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        (self.workspace_dir / "projects").mkdir(parents=True, exist_ok=True)
        (self.workspace_dir / "tmp").mkdir(parents=True, exist_ok=True)
