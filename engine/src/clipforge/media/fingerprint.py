from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

BLOCK_SIZE = 1024 * 1024  # 1 MiB from start and end


@dataclass(frozen=True)
class Fingerprint:
    size_bytes: int
    mtime_ns: int
    content_sha256: str

    @property
    def token(self) -> str:
        return f"size={self.size_bytes};mtime_ns={self.mtime_ns};sha256={self.content_sha256}"


def fingerprint_file(path: Path) -> Fingerprint:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"File not found: {resolved}")
    stat = resolved.stat()
    size = int(stat.st_size)
    mtime_ns = int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1_000_000_000)))
    digest = hashlib.sha256()
    with resolved.open("rb") as handle:
        head = handle.read(BLOCK_SIZE)
        digest.update(head)
        if size > BLOCK_SIZE:
            handle.seek(max(0, size - BLOCK_SIZE))
            digest.update(handle.read(BLOCK_SIZE))
        elif size == 0:
            digest.update(b"")
    return Fingerprint(size_bytes=size, mtime_ns=mtime_ns, content_sha256=digest.hexdigest())
