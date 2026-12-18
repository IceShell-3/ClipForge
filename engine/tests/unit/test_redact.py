from __future__ import annotations

from clipforge.security.redact import redact_obj, redact_text


def test_redact_windows_user_path():
    raw = r"Failed at C:\Users\jubra\Videos\clip.mp4"
    out = redact_text(raw)
    assert "jubra" not in out
    assert "<redacted>" in out
    assert "Videos" in out


def test_redact_email_and_nested():
    payload = {"msg": "contact me@example.com", "nested": ["ok", "a@b.co"]}
    out = redact_obj(payload)
    assert "me@example.com" not in out["msg"]
    assert "<redacted@email>" in out["msg"]
