from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from clipforge.billing.stripe_test import StripeTestError, _load_engine_dotenv, _require_test_client
from clipforge.config import EngineSettings
from clipforge.entitlement import PREMIUM_FEATURES, load_entitlement
from clipforge.util import utc_now_iso


def _webhook_secret() -> str:
    return (os.environ.get("STRIPE_WEBHOOK_SECRET") or "").strip()


def apply_checkout_completed(settings: EngineSettings, session: dict[str, Any]) -> dict[str, Any]:
    if session.get("payment_status") != "paid":
        raise StripeTestError("Session not paid", code="ENTITLEMENT_REQUIRED")
    sid = str(session.get("id") or "")
    if not sid.startswith("cs_test_"):
        raise StripeTestError("Webhook only accepts cs_test_ sessions", code="ACCESS_DENIED")
    settings.ensure_directories()
    path = settings.workspace_dir / "entitlement.json"
    payload = {
        "plan": "premium_local",
        "active": True,
        "source": "stripe_test_webhook",
        "features": sorted(PREMIUM_FEATURES),
        "activatedAt": utc_now_iso(),
        "expiresAt": None,
        "stripeCheckoutSessionId": sid,
        "note": "Activated by Stripe TEST webhook. Not a live charge.",
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return load_entitlement(settings).to_dict()


def run_test_webhook_server(host: str = "127.0.0.1", port: int = 8787) -> None:
    """Local Stripe TEST webhook receiver. Use: stripe listen --forward-to http://127.0.0.1:8787/webhook"""
    _load_engine_dotenv()
    secret = _webhook_secret()
    if not secret.startswith("whsec_") or "replace_me" in secret.lower():
        raise StripeTestError(
            "Set STRIPE_WEBHOOK_SECRET=whsec_… (from `stripe listen` or Dashboard test endpoint).",
            code="NOT_CONFIGURED",
        )
    # Ensure test secret key present for defense in depth.
    _require_test_client()
    settings = EngineSettings.load()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            print(f"[stripe-test-webhook] {self.address_string()} - {fmt % args}")

        def do_POST(self) -> None:  # noqa: N802
            if self.path.rstrip("/") != "/webhook":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length") or 0)
            payload = self.rfile.read(length)
            sig = self.headers.get("Stripe-Signature") or ""
            try:
                import stripe

                event = stripe.Webhook.construct_event(payload, sig, secret)
            except Exception as exc:  # noqa: BLE001 — surface to Stripe as 400
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(exc).encode("utf-8"))
                return

            if event["type"] == "checkout.session.completed":
                session = event["data"]["object"]
                try:
                    apply_checkout_completed(settings, session)
                except StripeTestError as exc:
                    self.send_response(400)
                    self.end_headers()
                    self.wfile.write(str(exc).encode("utf-8"))
                    return

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

    httpd = HTTPServer((host, port), Handler)
    print(f"Stripe TEST webhook listening on http://{host}:{port}/webhook")
    print("Forward with: stripe listen --forward-to http://127.0.0.1:8787/webhook")
    httpd.serve_forever()
