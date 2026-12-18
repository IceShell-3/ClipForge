from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.config import EngineSettings
from clipforge.entitlement import (
    EntitlementError,
    activate_local_grant,
    clear_local_grant,
    load_entitlement,
    require_draft_preset,
    require_export_preset,
)


@pytest.fixture()
def settings(tmp_path: Path) -> EngineSettings:
    s = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    s.ensure_directories()
    return s


def test_free_presets_without_grant(settings: EngineSettings):
    require_draft_preset(settings, "balanced_short")
    require_export_preset(settings, "1080p30")
    state = load_entitlement(settings)
    assert state.plan == "free"
    assert state.offline_grace is True


def test_premium_blocked_then_local_grant(settings: EngineSettings):
    with pytest.raises(EntitlementError) as exc:
        require_draft_preset(settings, "youtube_long")
    assert exc.value.code == "ENTITLEMENT_REQUIRED"

    with pytest.raises(EntitlementError):
        activate_local_grant(settings, confirmation="nope")

    activated = activate_local_grant(settings, confirmation="I_UNDERSTAND_TEST_ONLY")
    assert activated.plan == "premium_local"
    assert "draft.advanced" in activated.features
    require_draft_preset(settings, "youtube_long")
    require_export_preset(settings, "1440p30")

    cleared = clear_local_grant(settings)
    assert cleared.plan == "free"
    with pytest.raises(EntitlementError):
        require_export_preset(settings, "1440p30")
