# ClipForge AI — Status (master plan)

**Branch:** `feat/phase-0-foundation`  
**Source of truth:** [MASTER_PLAN.md](MASTER_PLAN.md)  
**Architecture decision:** [ADR/0001-parallel-legacy-studio.md](ADR/0001-parallel-legacy-studio.md)  
**Updated:** 2026-12-18

## Current phase

Phase 7 — Real website (**complete for this session**). Stop before Phase 8.

- Phase 6 **accepted** 2026-12-18 · Phase 5–0 accepted

## Phase 7 deliverables

- Spec: `docs/superpowers/specs/2026-12-18-phase-7-website-design.md` (approved)
- Plan: `docs/superpowers/plans/2026-12-18-phase-7-website.md`
- Static site: `apps/web` (Vite + React)
  - Honest private-alpha download (no fake binary)
  - Mailto-only feedback (`feedback@clipforge.local` placeholder)
  - Requirements, install overview, privacy, limitations, checksum placeholders
  - Product layout illustration (labeled; not a browser editor)

### Evidence

```powershell
Set-Location apps\web
npm install
npm run build
# typecheck + vite build PASS
```

### Acceptance

| Gate | Result |
|---|---|
| Static marketing site builds | **PASS** |
| No account / upload / billing / fake social proof | **PASS** |
| Download honesty (not published) | **PASS** |
| Mailto feedback | **PASS** (placeholder address) |
| A11 pilot metrics (10 testers / export success) | **NOT VERIFIED** |
| A12 public artifact + checksum match | **NOT VERIFIED** (no public build) |
| Live public deploy | **Not authorized** this session |

## Next

Phase 8 only after explicit approval (paid features). Until then: pilot, packaging, and replace mailto when a real inbox exists.
