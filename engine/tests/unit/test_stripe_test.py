from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from clipforge.billing.stripe_test import (
    StripeTestError,
    create_test_checkout_session,
    redeem_test_checkout_session,
    stripe_test_status,
)
from clipforge.config import EngineSettings


@pytest.fixture()
def settings(tmp_path: Path) -> EngineSettings:
    s = EngineSettings(cache_dir=tmp_path / "c", workspace_dir=tmp_path / "w")
    s.ensure_directories()
    return s


def test_status_unconfigured(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    monkeypatch.delenv("STRIPE_PRICE_ID", raising=False)
    st = stripe_test_status()
    assert st["configured"] is False


def test_placeholder_not_configured(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_replace_me")
    monkeypatch.setenv("STRIPE_PRICE_ID", "price_replace_me")
    st = stripe_test_status()
    assert st["placeholders"] is True
    assert st["configured"] is False


def test_live_key_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_live_fake")
    monkeypatch.setenv("STRIPE_PRICE_ID", "price_x")
    st = stripe_test_status()
    assert st["liveKeyRejected"] is True
    assert st["configured"] is False
    with pytest.raises(StripeTestError) as exc:
        create_test_checkout_session()
    assert exc.value.code == "ACCESS_DENIED"


def test_checkout_and_redeem_mocked(settings: EngineSettings, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setenv("STRIPE_PRICE_ID", "price_test")
    fake_stripe = MagicMock()

    class _FakePrice:
        def to_dict(self):
            return {
                "active": True,
                "type": "recurring",
                "currency": "usd",
                "unit_amount": 1500,
                "recurring": {"interval": "month", "interval_count": 1},
                "product": {"name": "ClipForge Creator"},
                "livemode": False,
            }

    fake_stripe.Price.retrieve.return_value = _FakePrice()
    fake_stripe.checkout.Session.create.return_value = {
        "id": "cs_test_123",
        "url": "https://checkout.stripe.com/test/cs_test_123",
    }
    fake_stripe.checkout.Session.retrieve.return_value = {
        "id": "cs_test_123",
        "payment_status": "paid",
    }
    with patch("clipforge.billing.stripe_test._require_test_client", return_value=(fake_stripe, "price_test")):
        out = create_test_checkout_session()
        assert out["sessionId"] == "cs_test_123"
        assert out["liveCharges"] is False
        assert out["checkoutMode"] == "subscription"
        kwargs = fake_stripe.checkout.Session.create.call_args.kwargs
        assert kwargs["mode"] == "subscription"
        state = redeem_test_checkout_session(settings, "cs_test_123")
        assert state.plan == "premium_local"
        assert "draft.advanced" in state.features


def test_inspect_test_price_mocked(monkeypatch: pytest.MonkeyPatch):
    from clipforge.billing.stripe_test import inspect_test_price

    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setenv("STRIPE_PRICE_ID", "price_test")
    fake_stripe = MagicMock()

    class _FakePrice:
        def to_dict(self):
            return {
                "active": True,
                "type": "recurring",
                "currency": "usd",
                "unit_amount": 1500,
                "recurring": {"interval": "month", "interval_count": 1},
                "product": {"name": "ClipForge Creator"},
                "livemode": False,
            }

    fake_stripe.Price.retrieve.return_value = _FakePrice()
    with patch("clipforge.billing.stripe_test._require_test_client", return_value=(fake_stripe, "price_test")):
        info = inspect_test_price()
    assert info["isCreator15UsdMonth"] is True
    assert info["checkoutMode"] == "subscription"
    assert info["liveCharges"] is False
