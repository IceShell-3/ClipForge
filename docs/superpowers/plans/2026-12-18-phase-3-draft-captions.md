# Phase 3 — Draft planner, revisions, captions

> Engine-only. No memes/thumbnails/vertical/analytics. No LLM.

**Goal:** Deterministic draft from analysis windows; EDL edit ops with immutable revisions; source-caption → timeline mapping + SRT.

**Acceptance focus:** A3 planner invariants; A6 caption mapping fixture matching MASTER_PLAN §5.2 example.

## Modules

- `editing/score.py`, `editing/select.py`, `editing/draft.py`
- `editing/ops.py` — split/trim/remove/restore/reorder/lock + activate
- `editing/captions.py` — map cues + write SRT
- CLI: `draft start`, `edl split|trim|remove|restore|reorder|lock|activate|export`, `captions srt`
