# Phase 7 Website Implementation Plan

> **For agentic workers:** Implement task-by-task. Spec: `docs/superpowers/specs/2026-12-18-phase-7-website-design.md`.

**Goal:** Static Vite+React marketing site in `apps/web` with honest private-alpha download and mailto feedback.

**Architecture:** Single-page React app, content module, CSS with brand-first hero; no backend.

**Tech Stack:** Vite 6, React 19, TypeScript, plain CSS.

## Global Constraints

- No fake download artifact, accounts, upload, billing, testimonials, or user counts
- Mailto placeholder `feedback@clipforge.local`
- Stop before Phase 8

### Task 1: Scaffold `apps/web`

- [ ] Create package.json, vite.config, tsconfig, index.html, main entry
- [ ] `npm install` + `npm run build` succeeds

### Task 2: Content + page sections

- [ ] `src/content.ts` — limitations, checksum placeholders, mailto, copy
- [ ] `src/App.tsx` — hero, product visual, sections, footer
- [ ] `src/styles.css` — brand-first layout, motion, reduced-motion

### Task 3: Verify + STATUS

- [ ] Build + typecheck
- [ ] Update STATUS; commit; stop before Phase 8
