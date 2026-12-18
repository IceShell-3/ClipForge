from __future__ import annotations

from pathlib import Path


class PathSecurityError(ValueError):
    """Raised when a path escapes its allowed root or uses unsafe linkage."""


def resolve_existing_file(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"File not found: {resolved}")
    reject_symlink_chain(Path(path).expanduser())
    return resolved


def reject_symlink_chain(path: Path) -> None:
    """Refuse paths that are symlinks or have a symlink ancestor (escape risk)."""
    current = path
    # Walk up including the leaf when it exists.
    seen: set[Path] = set()
    while True:
        try:
            key = current.resolve() if current.exists() else current
        except OSError as exc:
            raise PathSecurityError(f"Cannot inspect path: {current}") from exc
        if key in seen:
            break
        seen.add(key)
        if current.exists() and current.is_symlink():
            raise PathSecurityError(f"Symlinked paths are not allowed: {current}")
        if current.parent == current:
            break
        current = current.parent


def ensure_within_directory(path: Path, root: Path) -> Path:
    """Return resolved path if it is inside root; otherwise raise."""
    reject_symlink_chain(path)
    resolved = path.expanduser().resolve()
    root_resolved = root.expanduser().resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise PathSecurityError(f"Path escapes allowed directory: {resolved}") from exc
    return resolved


def ensure_local_filesystem_path(raw: str | Path, *, must_exist: bool = False) -> Path:
    """Canonicalize a user/host-granted path; block URLs and symlink chains."""
    text = str(raw or "").strip()
    if not text:
        raise PathSecurityError("Path is required.")
    lower = text.lower()
    if "://" in text and not lower.startswith("file:"):
        raise PathSecurityError("Network URLs are not allowed.")
    path = Path(text).expanduser()
    if must_exist and not path.exists():
        raise FileNotFoundError(f"Path not found: {path}")
    if path.exists():
        reject_symlink_chain(path)
        return path.resolve()
    # For write targets that do not exist yet, validate the parent chain.
    if path.parent.exists():
        reject_symlink_chain(path.parent)
    return path
