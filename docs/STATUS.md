# ClipForge AI — Status (master plan)

**Branch:** `chore/stripe-placeholder-guard`  
**Updated:** 2026-12-18

## Current

PR [#4](https://github.com/IceShell-3/ClipForge/pull/4) is on `main`. Follow-up [#5](https://github.com/IceShell-3/ClipForge/pull/5) carries placeholder guards + smoke pytest scope.

### Stripe TEST — verified 2026-12-18 (this machine)

Commands (secrets never printed; `engine/.env` gitignored via `.gitignore:2:.env`):

```powershell
cd C:\Users\jubra\Projects\clipforge
.\tools\load-stripe-env.ps1
cd engine
.\.venv\Scripts\python.exe -m clipforge billing stripe-status
.\.venv\Scripts\python.exe -m clipforge billing stripe-verify
.\.venv\Scripts\python.exe -m clipforge billing stripe-checkout
.\.venv\Scripts\python.exe -m pytest tests/unit/test_stripe_test.py tests/unit/test_webhook_test.py -q
```

| Check | Result |
|---|---|
| `load-stripe-env.ps1` | Loaded local `engine/.env`; key prefix `sk_test_` only |
| `stripe-status` | `configured=true`, `testKey=true`, `liveKeyRejected=false`, `placeholders=false` |
| `stripe-verify` | Recurring **USD $15.00 / month** (`unitAmount=1500`, `interval=month`); `livemode=false`; `isCreator15UsdMonth=true` |
| Stripe product name | Dashboard name is **Forger Youtuber** (amount/interval match Creator $15/mo target) |
| `stripe-checkout` | Created TEST session `checkoutMode=subscription`, `liveCharges=false` |
| Unit tests | `test_stripe_test.py` + `test_webhook_test.py` → **7 passed** |
| `webhook-test` | **NOT started** — `STRIPE_WEBHOOK_SECRET` still placeholder / unset; Stripe CLI not installed |
| Live keys / live charges | Refused / disabled |

**Code fix verified:** Checkout previously used `mode=payment` and failed against the recurring price; it now selects `subscription` for recurring TEST prices.

### Pilot

- Sample rollup: A11 **NOT_VERIFIED** (synthetic rows only)
- Private-alpha `.\tools\smoke.ps1` → **SMOKE_OK** (earlier this branch)

## Complete a TEST checkout (manual)

1. Ensure `engine/.env` has real `sk_test_` + recurring `price_` (already configured on this PC).
2. From `engine/` with env loaded:
   ```powershell
   ..\tools\load-stripe-env.ps1
   .\.venv\Scripts\python.exe -m clipforge billing stripe-checkout
   ```
   Or use desktop **Plan → Stripe TEST checkout** (restart Tauri after editing `.env` so the worker inherits env).
3. Open the returned Checkout URL in a browser.
4. Pay with Stripe test card `4242 4242 4242 4242`, any future expiry, any CVC, any ZIP.
5. Copy the `cs_test_…` session id → redeem in Plan panel, or worker `entitlement.redeemStripeTestSession`.
6. Optional webhook auto-grant:
   - Install [Stripe CLI](https://stripe.com/docs/stripe-cli)
   - `stripe listen --forward-to http://127.0.0.1:8787/webhook`
   - Put the printed `whsec_…` into `engine/.env` as `STRIPE_WEBHOOK_SECRET` (never commit)
   - `python -m clipforge billing webhook-test`

## Still blocked

1. Real `whsec_` + Stripe CLI for webhook listener verification  
2. Human pilot metrics (≥10 rows) for A11  
3. Separate approval for **live** charges / `sk_live_` / public download  
