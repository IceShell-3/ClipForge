# Land follow-subject reframe on main

Port and merge the completed follow-subject reframe work onto current `main` after the Next.js frontend shell and prompted-find landed. Behavior stays as specified in the original design on `feat/follow-subject-reframe` (`docs/superpowers/specs/2026-12-14-follow-subject-reframe-design.md` on that branch). This slice is integration only.

## Goals

- Ship `follow_subject` reframe (local face/motion track + FFmpeg crop path) on today’s stack.
- Resolve the Alembic `0004` collision with prompted-find by renumbering follow-subject to `0005`.
- Port Studio UI and helpers into the Next tree (`frontend/views/`, `frontend/lib/`).
- Merge into `main` locally once verification is green.

## Non-goals

- Changing track pipeline, export fallback rules, or product copy from the original design.
- Gemini, Remotion, Electron packaging.
- Multi-person picker, preview overlay expansion, or waiting the render queue on unfinished tracks.
- Rewriting prompted-find or the Next shell.

## Source of truth

| Item | Source |
| --- | --- |
| Behavior / UX / JSON / failures | Original follow-subject design + implementation on `feat/follow-subject-reframe` |
| Base branch | Current `main` (Next App Router + `0004_prompt_match`) |
| Frontend paths | `frontend/views/StudioPage.tsx`, `frontend/lib/reframe.ts`, `frontend/lib/types.ts`, `frontend/lib/api.ts` as needed — not `frontend/src/` |

## Approach

Fresh branch from `main` (e.g. `feat/follow-subject-reframe-main`). Copy/port from `feat/follow-subject-reframe`; do not literal-rebase the old Vite-era commits onto `main`.

## Backend

- Bring over `backend/app/services/reframe/**`, render/edl/projects/API/config/model changes, and reframe tests from the old branch.
- Migration: create `backend/alembic/versions/0005_follow_subject.py` with `down_revision = "0004_prompt_match"` and the same columns as the old `0004_follow_subject` (`reframe_track_path`, `reframe_track_status`).
- Keep `ensure_runtime_schema` ALTER/guards consistent with other Clip columns.
- Do not leave a second `0004_*` revision in the tree after the port.

## Frontend

- Port Studio “Follow subject” control and status lines into `frontend/views/StudioPage.tsx`.
- Port `reframe` helpers/tests into `frontend/lib/`.
- Extend types/API client only for track status/path fields already present on the old branch.
- Preserve status copy: `Tracking subject…`, `Subject track ready.`, `Subject track failed — using center crop.`

## Branching and finish

1. Create `feat/follow-subject-reframe-main` from `main`.
2. Port backend + frontend; commit in logical chunks (migration, services, API/UI, tests).
3. Verify (below).
4. Merge into `main` locally; delete the landing branch when done.
5. Leave old `feat/follow-subject-reframe` until explicitly removed (optional cleanup later).

## Testing

- Backend pytest: reframe geometry/detect/track/ffmpeg/api suites from the old branch, plus existing analysis suites still green.
- Frontend: `npm test` / typecheck; include ported `reframe` tests.
- Manual smoke when practical: set Follow subject → see status → export uses track when ready or center_crop fallback when not.

## Success criteria

- `follow_subject` selectable in Studio on the Next UI.
- Track jobs enqueue/cancel as on the old branch.
- Export honors ready tracks; falls back when not ready/failed.
- Single Alembic head: `0005_follow_subject` after `0004_prompt_match`.
- Merged to local `main` with green automated checks above.

## Out of scope (later)

- Dropping the obsolete `feat/follow-subject-reframe` branch from remotes/local after confidence period.
- Studio crop overlay polish.
- Electron packaging of the Next app.
