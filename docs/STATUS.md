# ClipForge AI — Status (master plan)

**Branch:** `feat/private-alpha-packaging`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Updated:** 2026-12-18

## Current phase

Phase 8 **scaffold** + pilot metrics (founder explicit paid-path approval).  
**Live Stripe charges:** still **not** authorized — see [PHASE8_COSTS.md](PHASE8_COSTS.md) and [ADR/0003-phase-8-premium-local.md](ADR/0003-phase-8-premium-local.md).

Phases 0–7 on `main` (PR #2). ADR 0002 superseded by ADR 0003.

## Delivered this slice

### Pilot metrics

- [PILOT_METRICS.md](PILOT_METRICS.md), expanded [metrics-template.csv](metrics-template.csv)
- `tools/pilot-metrics.ps1` — A11 directional rollup + WTP signal

### Phase 8 (local premium)

- Premium draft presets: `youtube_long`, `highlight_dense`
- Premium export: `1440p30`
- Free paths unchanged offline (`balanced*`, `720p30`/`1080p30`)
- Worker: `entitlement.get` / `activateLocal` / `clearLocal` (test phrase `I_UNDERSTAND_TEST_ONLY`)
- No payment SDK, no hosted accounts, no client secrets

## Open gates

| Gate | Status |
|---|---|
| A11 pilot (≥10 testers) | NOT VERIFIED |
| Phase 8 WTP evidence | NOT VERIFIED |
| Live charges / Stripe provision | Blocked until launch approval |
| A12 public download | Not approved |

## Next

Collect pilot CSV rows → `pilot-metrics.ps1`. Only then consider Stripe test-mode provisioning / live launch approval.
