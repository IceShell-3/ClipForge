# Phase 8 + pilot metrics plan

**Goal:** Pilot metrics tooling + local premium preset gating with free offline preserved; document Stripe test-mode costs; no live charges.

### Task 1 — Pilot metrics
- Expand `docs/metrics-template.csv` + `docs/PILOT_METRICS.md`
- `tools/pilot-metrics.ps1` summarize/validate rows and A11 directional thresholds

### Task 2 — Entitlement module
- `engine/.../entitlement.py` + SQLite/json store under workspace
- Worker: `entitlement.get`, `entitlement.activateLocal`
- Gate premium draft/export presets

### Task 3 — Docs / STATUS / costs
- `docs/PHASE8_COSTS.md`, update website copy lightly, STATUS
