# ADR 0003 — Phase 8 premium local entitlement (test-mode)

**Status:** Accepted (founder explicit paid-path approval 2026-12-18)  
**Supersedes:** ADR 0002 (deferral) for design/scaffold only  
**Date:** 2026-12-18

## Context

Founder approved starting Phase 8 alongside pilot metrics. Pilot usage evidence is still incomplete (A11). Master plan forbids cloud render, analytics bundles, and charging real users without a further launch approval.

## Decision

1. **Premium workflow (one):** local **Advanced export & draft presets** — longer draft targets + 1440p export — gated by a local entitlement record.
2. **Free MVP** (import, analyze, short draft, edit, 1080p30 export, captions path) always works **offline** with no account.
3. **Entitlement source for now:** local JSON grant file / worker `entitlement.activateLocal` for private alpha and Stripe **test-mode** design docs. No live Stripe keys, no hosted account DB, no client secrets.
4. **Real charges:** blocked until a separate launch approval after pilot metrics review.
5. Do not add cloud rendering, short-clip products, thumbnails, or analytics.

## Consequences

- Engine checks entitlement only for premium preset names; missing/expired entitlement → `ENTITLEMENT_REQUIRED` without breaking free paths.
- Website may mention “optional premium later”; no fake checkout.
- ADR 0002’s “no payment SDKs yet” remains true for production; test-mode integration is documented, not provisioned.
