from __future__ import annotations

import re
from pathlib import Path

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    "video": {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".ts", ".mts"},
    "audio": {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus"},
    "image": {".png", ".jpg", ".jpeg", ".webp", ".bmp"},
    "logo": {".png", ".svg", ".webp", ".jpg", ".jpeg"},
    "subtitle": {".srt", ".vtt", ".ass", ".ssa"},
    "reference": {".mp4", ".mov", ".mkv", ".webm", ".avi"},
}

ALL_ALLOWED_EXTENSIONS: set[str] = set().union(*ALLOWED_EXTENSIONS.values())

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class SecurityValidationError(ValueError):
    """Raised when a path or input fails security validation."""


def ensure_within_directory(base_dir: Path, target_path: Path) -> Path:
    """Resolve target_path and guarantee it stays strictly inside base_dir."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if resolved_target != resolved_base and not resolved_target.is_relative_to(resolved_base):
        raise SecurityValidationError(
            f"Path escapes allowed directory boundary: {target_path}"
        )
    return resolved_target


def sanitize_filename(name: str, fallback: str = "clip") -> str:
    cleaned = SAFE_NAME_RE.sub("_", name.strip()).strip("._-")
    return cleaned[:80] if cleaned else fallback


def classify_extension(path: Path, requested_type: str | None = None) -> str:
    ext = path.suffix.lower()
    if not ext or ext not in ALL_ALLOWED_EXTENSIONS:
        raise SecurityValidationError(f"Unsupported file extension: '{ext or '<none>'}'")

    if requested_type:
        allowed = ALLOWED_EXTENSIONS.get(requested_type)
        if not allowed:
            raise SecurityValidationError(f"Unsupported media type: '{requested_type}'")
        if ext not in allowed:
            raise SecurityValidationError(
                f"Extension '{ext}' is not allowed for media type '{requested_type}'"
            )
        return requested_type

    for media_type in ("video", "audio", "image", "subtitle", "logo", "reference"):
        if ext in ALLOWED_EXTENSIONS[media_type]:
            return media_type
    raise SecurityValidationError(f"Unable to classify file extension: '{ext}'")


def validate_existing_local_file(raw_path: str) -> Path:
    if not raw_path or "\x00" in raw_path:
        raise SecurityValidationError("Invalid file path")
    p = Path(raw_path).expanduser()
    if not p.exists():
        raise SecurityValidationError(f"File does not exist: {raw_path}")
    if not p.is_file():
        raise SecurityValidationError(f"Path is not a regular file: {raw_path}")
    return p.resolve()
