# Next.js frontend shell

First slice of evolving ClipForge toward the target stack (Next.js + FastAPI + FFmpeg + Faster-Whisper + Gemini + OpenCV + Remotion). This slice only replaces the Vite React SPA with a Next.js App Router web app that talks to the existing FastAPI backend.

Gemini, Remotion, and Electron packaging are out of scope here. FastAPI, FFmpeg, Faster-Whisper, and OpenCV reframe work stay as they are.

## Goals

- Ship a Next.js 15 (App Router) frontend that preserves today’s ClipForge screens and navigation.
- Keep the FastAPI API contract unchanged.
- Run as a local web app in the browser against `127.0.0.1:8765`; Electron can be reconnected later.

## Non-goals

- Gemini (or any new cloud AI) wiring.
- Remotion composition or replacing the FFmpeg render queue.
- Electron / desktop packaging updates (document as stale).
- Server-side fetching of media/projects from Next (client-side API calls remain).
- Redesigning the UI/UX or visual system beyond what the port requires.
- Merging unfinished feature branches (prompted-find, follow-subject) except as needed for a clean base.

## Current → target (this slice)

| Area | Current | This slice |
| --- | --- | --- |
| Frontend tooling | Vite 6 + React 18 | Next.js App Router + React 18 |
| Entry | `main.tsx` + `App.tsx` tab state | `app/layout.tsx` + file routes |
| API client | `@/lib/api` | Same module, env via `NEXT_PUBLIC_API_BASE_URL` |
| Styles | Tailwind | Tailwind (Next-compatible config) |
| Tests | Vitest + Testing Library | Vitest + Testing Library (path aliases updated) |
| Desktop | Electron loads Vite URL | Unchanged / documented stale |

## Routes

| Path | Screen |
| --- | --- |
| `/` | Dashboard |
| `/media` | Media Library |
| `/studio` | Project Studio |
| `/queue` | Render Queue |
| `/analysis` | AI Analysis |
| `/campaigns` | Phase placeholder |
| `/analytics` | Phase placeholder |

Shared chrome (left nav, backend error banner, capability cues) lives in the root layout or a client shell component.

## Architecture

1. Replace (or rebuild) `frontend/` as a Next.js TypeScript app.
2. Port page components from `frontend/src/pages/*` to Client Components used by `app/**/page.tsx`.
3. Port `components/`, `lib/`, and UI primitives with `@/` imports.
4. Navigation uses Next.js `Link` / `usePathname` instead of in-memory `tab` state in `App.tsx`.
5. Query/state for selected project / analysis asset: URL search params where natural (`?project=`, `?asset=`), otherwise client state as today.
6. `getApiBaseUrl()` reads `process.env.NEXT_PUBLIC_API_BASE_URL` with default `http://127.0.0.1:8765`.
7. Dev workflow: FastAPI on 8765 + `next dev` on **3000**.
8. Ensure CORS includes `http://localhost:3000` and `http://127.0.0.1:3000` in backend defaults (config change only if missing).

## File expectations

- `frontend/app/layout.tsx` — root HTML shell, fonts/CSS, nav chrome
- `frontend/app/page.tsx` and route folders per table above
- `frontend/components/**` — UI + CaptionOverlay, etc.
- `frontend/lib/**` — api, types, utils, reframe helpers
- Remove Vite-only: `vite.config.*`, `index.html`, `src/main.tsx` (after port)
- Update root README / scripts that mention Vite port 5173 to Next 3000
- `desktop/` — note in README or desktop package comment: not updated in this slice

## CORS and config

- Backend `CLIPFORGE_CORS_ORIGINS` (or default string in `Settings`) must allow the Next origin.
- No change to API routes, auth model, or SQLite layout for this slice.

## Testing

- Port existing Vitest suites (`App`, `AnalysisPage`, reframe helpers) so they run under the Next tree.
- `npx tsc --noEmit` (or `next build` typecheck) clean.
- Manual smoke: open `/`, `/media`, `/analysis`, `/studio`, `/queue` against a running backend; Find clips / library list still load.

## Failures

- If `NEXT_PUBLIC_API_BASE_URL` is wrong, show the same class of backend connection error as today.
- Next build must not require the backend to be up.

## Success criteria

- Browser-only ClipForge UI on Next.js matches previous Vite functionality for the listed routes.
- Backend pytest suite unchanged (except optional CORS default).
- Frontend tests green.

## Out of scope (later slices)

- Gemini analysis with consent gate  
- Remotion animated captions / composition  
- Electron loading Next  
- SSR/RSC data layer for FastAPI  
- Visual redesign of the pipeline marketing diagram as product UI
