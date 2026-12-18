# ADR 0002 — Phase 8 paid features deferred

**Status:** Superseded by ADR 0003 (founder approved Phase 8 scaffold 2026-12-18)  
**Date:** 2026-12-18

## Context

Master plan Phase 8 requires founder review of repeat usage, willingness-to-pay, and cost evidence before any premium workflow or payment infrastructure. Phases 0–7 have merged to `main` (PR #2). A11 pilot metrics and a public signed installer are still incomplete.

## Decision

- Do **not** implement Phase 8 (accounts, entitlements, Stripe/other billing, cloud features) until the founder explicitly re-approves with evidence.
- Free local MVP remains the only product path.
- Near-term work focuses on private-alpha packaging, pilot metrics, and honest website checksums when a private build exists.

## Consequences

- No payment SDKs, hosted entitlement tables, or client secrets.
- Website download CTA stays “not publicly downloadable” until release gates clear.
- A separate ADR will record any future premium workflow choice.
