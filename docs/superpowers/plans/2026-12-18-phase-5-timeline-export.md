# Phase 5 — Editable timeline and export UX

**Goal:** Editor view over revision API: draft → keep/remove timeline → split/trim/remove/restore/reorder → undo/redo → export with native save grant. No inert controls.

## Deliverables

1. Worker methods: `edl.get`, `edl.commit`, `edl.activate`, `edl.applyOp`, `grant.writeFile`; `render.start` accepts `saveGrantId`
2. Tauri commands wrapping those methods + save dialog
3. React editor: project library → draft → timeline list + keyboard ops → export dialog (preset, progress, open folder scoped)
4. Protocol schema + pytest + desktop typecheck
5. STATUS update; stop before Phase 6

## Non-goals this phase

- Frame-exact WebView preview / proxy generation
- Caption burn-in UI polish beyond SRT option flag if already in render
- Packaging / pilot (Phase 6)
