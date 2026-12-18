from __future__ import annotations

from pathlib import Path

import pytest

from clipforge.billing.stripe_test import StripeTestError
from clipforge.billing.webhook_test import apply_checkout_completed
from clipforge.config import EngineSettings


@pytest.fixture()
def settings(tmp_path: Path) -> EngineSettings:
    s = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    s.ensure_directories()
    return s


def test_webhook_applies_paid_test_session(settings: EngineSettings):
    out = apply_checkout_completed(
        settings,
        {"id": "cs_test_abc", "payment_status": "paid"},
    )
    assert out["plan"] == "premium_local"
    assert out["source"] == "stripe_test_webhook"


def test_webhook_rejects_live_session_id(settings: EngineSettings):
    with pytest.raises(StripeTestError):
        apply_checkout_completed(
            settings,
            {"id": "cs_live_abc", "payment_status": "paid"},
        )
