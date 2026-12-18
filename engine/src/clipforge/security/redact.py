from __future__ import annotations

import re
from typing import Any

_USER_PATH = re.compile(
    r"(?i)([A-Z]:\\Users\\)([^\\/\s\"']+)|"
    r"(/Users/)([^/\s\"']+)|"
    r"(/home/)([^/\s\"']+)"
)
_UNC = re.compile(r"(?i)\\\\[^\\\s\"']+\\[^\\\s\"']+")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)


def redact_text(text: str) -> str:
    """Remove usernames, home paths, UNC shares, and emails from diagnostic text."""
    if not text:
        return text
    out = _USER_PATH.sub(lambda m: f"{m.group(1) or m.group(3) or m.group(5)}<redacted>", text)
    out = _UNC.sub(r"\\\\<redacted>\\<share>", out)
    out = _EMAIL.sub("<redacted@email>", out)
    return out


def redact_obj(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: redact_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_obj(v) for v in value]
    return value
