# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-8-desktop-entitlement`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Updated:** 2026-12-18

## Current phase

Phase 8: desktop entitlement UI + **Stripe TEST-mode scaffold** (no live keys).

## Stripe

- Test checkout/redeem in engine (`clipforge.billing.stripe_test`)
- Live `sk_live_` **rejected**
- Requires founder-provided `sk_test_` + `price_` via local `engine/.env` (see `docs/stripe-test.env.example`)
- Optional dep: `pip install -e ".[billing]"` in engine venv

## Open

| Gate | Status |
|---|---|
| A11 pilot | NOT VERIFIED |
| Stripe TEST on founder keys | Needs your `sk_test_` / price in local `.env` |
| Live charges | Blocked |
