from __future__ import annotations

import os
from typing import Any

from clipforge.config import EngineSettings, REPO_ROOT
from clipforge.entitlement import EntitlementState, PREMIUM_FEATURES, load_entitlement
from clipforge.util import utc_now_iso


def _load_engine_dotenv() -> None:
    """Best-effort load of engine/.env without requiring python-dotenv."""
    path = REPO_ROOT / "engine" / ".env"
    if not path.is_file():
        return
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        return


_load_engine_dotenv()


class StripeTestError(RuntimeError):
    def __init__(self, message: str, *, code: str = "INVALID_INPUT"):
        super().__init__(message)
        self.code = code


def _secret() -> str:
    return (os.environ.get("STRIPE_SECRET_KEY") or "").strip()


def _price_id() -> str:
    return (os.environ.get("STRIPE_PRICE_ID") or "").strip()


def _success_url() -> str:
    return (
        os.environ.get("STRIPE_SUCCESS_URL")
        or "http://127.0.0.1:4173/?stripe=success&session_id={CHECKOUT_SESSION_ID}"
    ).strip()


def _cancel_url() -> str:
    return (os.environ.get("STRIPE_CANCEL_URL") or "http://127.0.0.1:4173/?stripe=cancel").strip()


def _looks_like_placeholder(value: str) -> bool:
    low = value.lower()
    return (not value) or ("replace_me" in low) or low.endswith("_replace") or low == "whsec_replace_me"


def stripe_test_status() -> dict[str, Any]:
    key = _secret()
    price = _price_id()
    live_key = key.startswith("sk_live_")
    test_key = key.startswith("sk_test_")
    placeholders = _looks_like_placeholder(key) or _looks_like_placeholder(price)
    configured = bool(key and price) and test_key and not live_key and not placeholders
    return {
        "configured": configured,
        "hasSecretKey": bool(key),
        "hasPriceId": bool(price),
        "placeholders": placeholders,
        "testKey": test_key,
        "liveKeyRejected": live_key,
        "sdkInstalled": _sdk_installed(),
        "successUrl": _success_url(),
        "cancelUrl": _cancel_url(),
        "note": "Only sk_test_ keys are accepted. Live charges require a separate launch approval.",
    }


def _sdk_installed() -> bool:
    try:
        import stripe  # noqa: F401

        return True
    except ImportError:
        return False


def _require_test_client():
    key = _secret()
    if not key:
        raise StripeTestError(
            "STRIPE_SECRET_KEY is not set. Copy engine/.env.example and use a sk_test_ key.",
            code="NOT_CONFIGURED",
        )
    if key.startswith("sk_live_"):
        raise StripeTestError(
            "Live Stripe keys are refused. Use sk_test_ only until launch approval.",
            code="ACCESS_DENIED",
        )
    if not key.startswith("sk_test_"):
        raise StripeTestError("STRIPE_SECRET_KEY must start with sk_test_.", code="ACCESS_DENIED")
    if _looks_like_placeholder(key):
        raise StripeTestError(
            "STRIPE_SECRET_KEY is still a placeholder. Paste a real sk_test_ key from Stripe Dashboard.",
            code="NOT_CONFIGURED",
        )
    price = _price_id()
    if not price:
        raise StripeTestError("STRIPE_PRICE_ID is not set.", code="NOT_CONFIGURED")
    if _looks_like_placeholder(price):
        raise StripeTestError(
            "STRIPE_PRICE_ID is still a placeholder. Paste a real price_ id from Stripe Dashboard.",
            code="NOT_CONFIGURED",
        )
    try:
        import stripe
    except ImportError as exc:
        raise StripeTestError(
            "stripe package missing. pip install -e \".[billing]\" in engine/.venv",
            code="TOOL_MISSING",
        ) from exc
    stripe.api_key = key
    return stripe, price


def inspect_test_price() -> dict[str, Any]:
    """Fetch configured TEST price metadata (never returns secrets or full price id)."""
    stripe, price_id = _require_test_client()
    price = stripe.Price.retrieve(price_id, expand=["product"])
    data = price.to_dict() if hasattr(price, "to_dict") else dict(price)
    if data.get("livemode"):
        raise StripeTestError("Configured price is livemode; use a TEST mode price.", code="ACCESS_DENIED")
    product = data.get("product")
    product_name = product.get("name") if isinstance(product, dict) else None
    unit = data.get("unit_amount")
    currency = (data.get("currency") or "").lower()
    recurring = data.get("recurring") or {}
    interval = recurring.get("interval")
    interval_count = recurring.get("interval_count") or 1
    price_type = data.get("type")
    usd_amount = (unit / 100.0) if unit is not None and currency == "usd" else None
    is_15_usd_month = (
        price_type == "recurring"
        and currency == "usd"
        and unit == 1500
        and interval == "month"
        and interval_count == 1
    )
    return {
        "active": bool(data.get("active")),
        "type": price_type,
        "currency": currency,
        "unitAmount": unit,
        "unitAmountUsd": usd_amount,
        "recurringInterval": interval,
        "recurringIntervalCount": interval_count,
        "productName": product_name,
        "livemode": bool(data.get("livemode")),
        "isCreator15UsdMonth": is_15_usd_month,
        "checkoutMode": "subscription" if price_type == "recurring" else "payment",
        "liveCharges": False,
    }


def create_test_checkout_session() -> dict[str, Any]:
    stripe, price = _require_test_client()
    price_info = inspect_test_price()
    mode = price_info["checkoutMode"]
    session = stripe.checkout.Session.create(
        mode=mode,
        line_items=[{"price": price, "quantity": 1}],
        success_url=_success_url(),
        cancel_url=_cancel_url(),
        metadata={"clipforge_plan": "premium_local", "clipforge_mode": "test"},
    )
    return {
        "sessionId": session["id"],
        "url": session["url"],
        "mode": "test",
        "checkoutMode": mode,
        "liveCharges": False,
        "priceUnitAmountUsd": price_info.get("unitAmountUsd"),
        "priceRecurringInterval": price_info.get("recurringInterval"),
        "productName": price_info.get("productName"),
    }


def _write_stripe_grant(settings: EngineSettings, *, session_id: str) -> EntitlementState:
    settings.ensure_directories()
    path = settings.workspace_dir / "entitlement.json"
    payload = {
        "plan": "premium_local",
        "active": True,
        "source": "stripe_test_checkout",
        "features": sorted(PREMIUM_FEATURES),
        "activatedAt": utc_now_iso(),
        "expiresAt": None,
        "stripeCheckoutSessionId": session_id,
        "note": "Redeemed from Stripe TEST mode. Not a live charge.",
    }
    path.write_text(__import__("json").dumps(payload, indent=2), encoding="utf-8")
    return load_entitlement(settings)


def redeem_test_checkout_session(settings: EngineSettings, session_id: str) -> EntitlementState:
    sid = (session_id or "").strip()
    if not sid.startswith("cs_test_"):
        raise StripeTestError(
            "sessionId must be a Stripe test Checkout Session (cs_test_…).",
            code="INVALID_INPUT",
        )
    stripe, _price = _require_test_client()
    session = stripe.checkout.Session.retrieve(sid)
    if session.get("payment_status") != "paid":
        raise StripeTestError(
            f"Checkout session not paid yet (payment_status={session.get('payment_status')!r}).",
            code="ENTITLEMENT_REQUIRED",
        )
    return _write_stripe_grant(settings, session_id=sid)
