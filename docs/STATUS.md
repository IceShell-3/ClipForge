# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-8-desktop-entitlement` (PR #4)  
**Updated:** 2026-12-18

## Current phase

Phase 8 engineering for **local premium + Stripe TEST sandbox** is complete on this PR.  
Awaiting: founder `sk_test_` keys, pilot CSV collection (A11), and a later **live-charge** launch approval.

## Stripe TEST

- Checkout + redeem (desktop Plan panel)
- Optional local webhook: `python -m clipforge billing webhook-test`
- Env helper: `tools/load-stripe-env.ps1`
- Example env: `docs/stripe-test.env.example`
- `sk_live_` refused

## Pilot

```powershell
.\tools\pilot-metrics.ps1 -CsvPath .\docs\fixtures\pilot-sample.csv
.\tools\pilot-metrics.ps1 -CsvPath .\docs\metrics-template.csv
```

## Next (human)

1. Merge PR #4 when ready  
2. Add real `engine/.env` test keys (never commit)  
3. Run private pilot; fill metrics  
4. Only then approve live Stripe / public download  
