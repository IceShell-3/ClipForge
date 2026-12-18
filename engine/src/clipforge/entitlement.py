from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from clipforge.config import EngineSettings
from clipforge.util import utc_now_iso

FREE_DRAFT_PRESETS = frozenset({"balanced", "balanced_short"})
PREMIUM_DRAFT_PRESETS = frozenset({"youtube_long", "highlight_dense"})

FREE_EXPORT_PRESETS = frozenset({"1080p30", "720p30"})
PREMIUM_EXPORT_PRESETS = frozenset({"1440p30"})

PREMIUM_FEATURES = frozenset({"draft.advanced", "export.1440"})


class EntitlementError(RuntimeError):
    def __init__(self, message: str, *, code: str = "ENTITLEMENT_REQUIRED"):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class EntitlementState:
    plan: str
    active: bool
    source: str
    features: frozenset[str]
    activated_at: str | None
    expires_at: str | None
    offline_grace: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan": self.plan,
            "active": self.active,
            "source": self.source,
            "features": sorted(self.features),
            "activatedAt": self.activated_at,
            "expiresAt": self.expires_at,
            "offlineGrace": self.offline_grace,
            "freeDraftPresets": sorted(FREE_DRAFT_PRESETS),
            "premiumDraftPresets": sorted(PREMIUM_DRAFT_PRESETS),
            "freeExportPresets": sorted(FREE_EXPORT_PRESETS),
            "premiumExportPresets": sorted(PREMIUM_EXPORT_PRESETS),
        }


def _path(settings: EngineSettings) -> Path:
    return settings.workspace_dir / "entitlement.json"


def _default_free() -> EntitlementState:
    return EntitlementState(
        plan="free",
        active=True,
        source="builtin",
        features=frozenset(),
        activated_at=None,
        expires_at=None,
        offline_grace=True,
    )


def load_entitlement(settings: EngineSettings) -> EntitlementState:
    path = _path(settings)
    if not path.is_file():
        return _default_free()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default_free()
    features = frozenset(str(x) for x in (data.get("features") or []))
    plan = str(data.get("plan") or "free")
    expires = data.get("expiresAt")
    # Expired grants fall back to free; free MVP remains usable offline.
    if expires:
        # ISO compare lexicographic works for Z/offset-normalized utc_now_iso style.
        if str(expires) < utc_now_iso():
            return _default_free()
    active = bool(data.get("active", True)) and plan != "free"
    if not active:
        return _default_free()
    return EntitlementState(
        plan=plan,
        active=True,
        source=str(data.get("source") or "local_grant"),
        features=features & PREMIUM_FEATURES,
        activated_at=data.get("activatedAt"),
        expires_at=expires,
        offline_grace=True,
    )


def activate_local_grant(
    settings: EngineSettings,
    *,
    confirmation: str,
    days_valid: int | None = None,
) -> EntitlementState:
    """Private-alpha / test-mode local grant. Not a payment receipt."""
    if confirmation.strip() != "I_UNDERSTAND_TEST_ONLY":
        raise EntitlementError(
            "confirmation must be exactly I_UNDERSTAND_TEST_ONLY",
            code="INVALID_INPUT",
        )
    settings.ensure_directories()
    expires_at = None
    if days_valid is not None:
        if days_valid <= 0 or days_valid > 365:
            raise EntitlementError("days_valid out of range", code="INVALID_INPUT")
        from datetime import datetime, timedelta, timezone

        expires_at = (datetime.now(timezone.utc) + timedelta(days=days_valid)).isoformat()
    payload = {
        "plan": "premium_local",
        "active": True,
        "source": "local_grant_test_only",
        "features": sorted(PREMIUM_FEATURES),
        "activatedAt": utc_now_iso(),
        "expiresAt": expires_at,
        "note": "Not a Stripe charge. Free MVP works without this file.",
    }
    path = _path(settings)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return load_entitlement(settings)


def clear_local_grant(settings: EngineSettings) -> EntitlementState:
    path = _path(settings)
    if path.is_file():
        path.unlink()
    return _default_free()


def require_draft_preset(settings: EngineSettings, preset: str) -> None:
    if preset in FREE_DRAFT_PRESETS:
        return
    if preset not in PREMIUM_DRAFT_PRESETS:
        raise EntitlementError(f"Unknown draft preset: {preset}", code="INVALID_INPUT")
    state = load_entitlement(settings)
    if "draft.advanced" not in state.features:
        raise EntitlementError(
            "Draft preset requires premium_local entitlement (test grant or future checkout)."
        )


def require_export_preset(settings: EngineSettings, preset: str) -> None:
    if preset in FREE_EXPORT_PRESETS:
        return
    if preset not in PREMIUM_EXPORT_PRESETS:
        raise EntitlementError(f"Unknown export preset: {preset}", code="INVALID_INPUT")
    state = load_entitlement(settings)
    if "export.1440" not in state.features:
        raise EntitlementError(
            "Export preset requires premium_local entitlement (test grant or future checkout)."
        )
