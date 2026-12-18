# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-8-desktop-entitlement`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Updated:** 2026-12-18

## Current phase

Phase 8 desktop entitlement UX (local test grant). PR #3 merged to `main`.  
**Live Stripe charges:** still blocked.

## This slice

- Tauri commands: `entitlement_get` / `entitlement_activate_local` / `entitlement_clear_local`
- Library UI: plan status, activate/clear test grant, draft preset selector (premium disabled until grant)
- Editor: 1440p option disabled without premium

## Open gates

| Gate | Status |
|---|---|
| A11 pilot | NOT VERIFIED |
| Stripe sandbox provisioning | Not started (no keys) |
| Live charges | Blocked |

## Next

Collect pilot metrics; optional Stripe test-mode only after launch approval + keys.
