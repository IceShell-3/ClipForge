from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class EngineSettings:
    """Minimal Phase 0 settings. No secrets. Paths from env or defaults."""

    ffmpeg_path: str = ""
    ffprobe_path: str = ""
    cache_dir: Path = Path()

    @classmethod
    def load(cls) -> EngineSettings:
        cache = Path(os.environ.get("CLIPFORGE_ENGINE_CACHE", REPO_ROOT / "engine" / ".cache"))
        return cls(
            ffmpeg_path=os.environ.get("CLIPFORGE_FFMPEG_PATH", "").strip(),
            ffprobe_path=os.environ.get("CLIPFORGE_FFPROBE_PATH", "").strip(),
            cache_dir=cache,
        )

    def ensure_directories(self) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "fixtures").mkdir(parents=True, exist_ok=True)
        (self.cache_dir / "doctor").mkdir(parents=True, exist_ok=True)
