from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.security import ensure_within_directory
from app.db.models import Clip, MediaAsset

ASPECT_RATIO_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}

VALID_REFRAME_MODES: set[str] = {"center_crop", "blur_pad", "follow_subject"}


def build_edl_v1(
    *,
    clip: Clip,
    source_asset: MediaAsset,
    encoder_requested: str = "auto",
    rationale: str | None = None,
) -> dict[str, Any]:
    """Generate a structured, versioned, reproducible EDL v1 JSON payload."""
    dims = ASPECT_RATIO_DIMENSIONS.get(clip.aspect_ratio, (1080, 1920))
    duration = round(max(0.1, clip.end_time - clip.start_time), 3)

    return {
        "schema_version": "1.0",
        "edl_version": clip.edl_version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "clip_id": clip.id,
        "project_id": clip.project_id,
        "title": clip.title,
        "source": {
            "asset_id": source_asset.id,
            "filename": source_asset.filename,
            "source_path": source_asset.source_path,
            "sha256": source_asset.sha256,
            "source_start": round(clip.start_time, 3),
            "source_end": round(clip.end_time, 3),
            "output_start": 0.0,
            "output_end": duration,
            "output_duration": duration,
        },
        "video_transforms": {
            "aspect_ratio": clip.aspect_ratio,
            "target_width": dims[0],
            "target_height": dims[1],
            "reframe_mode": clip.reframe_mode,
            "fps": source_asset.fps or 30.0,
        },
        "audio_transforms": {
            "preserve_original_dialogue": True,
            "codec": "aac",
            "bitrate": "192k",
            "sample_rate": 48000,
        },
        "captions": [],
        "transitions": [],
        "overlays": [],
        "branding": {},
        "editing_rationale": rationale or clip.selection_rationale or "Manual trim and vertical reframing",
        "export_settings": {
            "container": "mp4",
            "encoder_requested": encoder_requested,
            "pixel_format": "yuv420p",
            "movflags": "+faststart",
        },
    }


def persist_edl_file(
    clip_id: str,
    edl_version: int,
    edl_payload: dict[str, Any],
    settings: Settings | None = None,
) -> Path:
    cfg = settings or get_settings()
    cfg.ensure_directories()
    edl_path = ensure_within_directory(
        cfg.edls_dir, cfg.edls_dir / f"{clip_id}_v{edl_version}.edl.json"
    )
    edl_path.write_text(json.dumps(edl_payload, indent=2), encoding="utf-8")
    return edl_path
