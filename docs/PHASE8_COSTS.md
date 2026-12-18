# Phase 8 costs & payment posture

**Live charges:** not authorized. Test-mode / local grants only until a separate launch approval after pilot metrics.

## Premium product (local)

| Feature | Free | Premium (`premium_local`) |
|---|---|---|
| Import / analyze / edit / undo | Yes | Yes |
| Draft presets `balanced`, `balanced_short` | Yes | Yes |
| Draft presets `youtube_long`, `highlight_dense` | No | Yes |
| Export `720p30`, `1080p30` | Yes | Yes |
| Export `1440p30` | No | Yes |

Offline: free paths never require network or an account. Missing entitlement → `ENTITLEMENT_REQUIRED` on premium presets only.

## Local test grant (private alpha)

```text
entitlement.activateLocal { "confirmation": "I_UNDERSTAND_TEST_ONLY" }
```

Writes `entitlement.json` under the workspace. Not a payment receipt.

## Stripe TEST mode (scaffolded; you supply keys)

Engine helpers (refuse `sk_live_`):

- `entitlement.stripeTestStatus`
- `entitlement.createStripeTestCheckout`
- `entitlement.redeemStripeTestSession` (`cs_test_…` after `payment_status=paid`)

Setup on founder PC:

1. Create a Stripe account → **Test mode** → API keys → `sk_test_…`
2. Create a one-time Price → copy `price_…`
3. Copy [stripe-test.env.example](stripe-test.env.example) values into a local `engine/.env` (gitignored)
4. `Set-Location engine; .\.venv\Scripts\pip.exe install -e ".[billing]"`
5. Restart desktop host so the worker inherits env (or export vars in the shell before `tauri dev`)
6. `.\tools\load-stripe-env.ps1` (loads `engine\.env` if present)
7. `pip install -e ".[billing]"` then desktop **Plan** panel: Stripe TEST checkout → pay with test card → redeem `cs_test_…`
8. Optional webhook auto-grant:
   - Terminal A: `stripe listen --forward-to http://127.0.0.1:8787/webhook` (copy `whsec_…` into env)
   - Terminal B: `.\tools\load-stripe-env.ps1`; `python -m clipforge billing webhook-test`

**Live charges / `sk_live_`:** still refused until a separate launch approval.

## Decline list

- No cloud rendering
- No automatic short-clip / thumbnail / analytics products
- No secrets in the desktop client
- No production keys in this repository
