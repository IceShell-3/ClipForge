# Phase 7 — Static marketing / download website (design)

**Status:** approved and implemented (private-alpha site; A11/A12 incomplete)  
**Branch:** `feat/phase-0-foundation`  
**Decisions:** Download CTA = honest private-alpha (no fake installer); feedback = mailto only; stack = Vite + React in `apps/web`.

## Goals

- Static public site: explain the local Windows desktop product, privacy, requirements, install overview, limitations.
- Transparent feedback via `mailto:` only (no form backend, no waitlist DB).
- Honest download: **not publicly downloadable** until packaging/signing gates clear; checksum section shows unavailable placeholders.
- No accounts, media upload, browser editor, billing, fake testimonials, fake user counts, or remote render.

## Non-goals

- Phase 8 paid features / entitlement API  
- Hosting/deploy automation beyond a local static build  
- Claiming A11 pilot thresholds or A12 verified public artifact match  
- Bundling real release binaries in-repo  

## Information architecture (one page)

1. **Hero** — Brand “ClipForge AI” as dominant first-viewport signal; one headline; one supporting sentence (local, offline-capable, no login); CTA pair: primary “Private alpha (not public yet)” (non-download) + secondary “Setup guide” (in-page anchor).
2. **Product visual** — Full-bleed illustration of the real desktop layout (library / timeline / export). Label as illustration if not a captured screenshot.
3. **What it does** — Import → analyze → draft → edit → export 1080p locally.
4. **Requirements** — Windows 10/11, FFmpeg, disk/GPU honesty from SETUP; no inflated claims.
5. **Install** — Summarize developer/private-alpha path; link anchors to limitations; point readers that public installer is not published.
6. **Privacy** — Media stays local by default; no required account; no unsolicited model download; transcripts/EDL on disk unencrypted by default (disclose).
7. **Limitations** — Pull honest bullets from `docs/KNOWN_LIMITATIONS.md` (unsigned, approximate preview, A10 not verified, etc.).
8. **Download & checksums** — State unavailable; table rows for version / file / SHA-256 with “—” / “not published”.
9. **Feedback** — `mailto:feedback@clipforge.local` with subject prefix `[ClipForge feedback]`; marked as placeholder address until a real inbox is configured. No fake success toast that implies server receipt beyond opening the mail client.

Footer: version label `private-alpha`, link to licenses note, no social proof strip.

## Visual direction

- One composition in the first viewport (not a dashboard).
- Brand-first; expressive type (not Inter/Roboto/Arial/system default stack).
- Atmospheric background (gradient/pattern), not flat single fill.
- Full-bleed hero visual plane; no inset hero cards; no floating badges on media.
- Avoid purple-on-white AI cliché, cream+terracotta+serif brochure, and broadsheet newspaper looks.
- Direction: cool graphite / teal accent (aligned with desktop `--accent: #2dd4bf`), sharp editorial sans + tighter display weight.
- Motion: subtle hero fade/rise, section reveal on scroll, CTA focus ring — 2–3 intentional motions only.
- Accessible contrast; focus visible; prefers-reduced-motion respected.

## Technical shape

| Item | Choice |
|---|---|
| Path | `apps/web` |
| Stack | Vite 6 + React 19 + TypeScript strict + CSS (no Tailwind required) |
| Output | Static `apps/web/dist` |
| Content | Hardcoded TSX + small `content.ts` for limitations/checksum placeholders |
| Mailto | `feedback@clipforge.local` placeholder in `content.ts` |
| Desktop coupling | None (marketing only; no Tauri IPC) |
| Publish | Build locally; do not claim live public URL until authorized |

## Acceptance for this implementation slice

- Site builds (`npm run build` in `apps/web`).
- All links/anchors work; mailto opens compose URL.
- Download does not pretend a file exists.
- Mobile + desktop layouts readable; no mandatory account UI.
- `docs/STATUS.md` updated; **stop before Phase 8**.
- A11/A12 remain incomplete until real pilot + published artifact — document as such.

## Open item

Replace `feedback@clipforge.local` when a real inbox exists (content-only change).
