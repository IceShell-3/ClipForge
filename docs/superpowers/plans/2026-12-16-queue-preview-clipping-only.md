# Queue Preview, Clipping Only Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Play a finished export in the Render Queue before download, and remove campaign, view, and earnings surfaces from the clipping app.

**Architecture:** The existing download URL is served inline so a `video` element can play it, and the Download link keeps the `download` attribute. Dashboard metrics drop the four non-clipping fields. The Campaigns and Analytics pages and nav items are deleted. The campaigns table stays.

**Tech Stack:** FastAPI `FileResponse`, Next.js App Router, the existing Render Queue page, Vitest, Pytest.

## Global Constraints

- A job with an output file shows a `video` element in that row.
- The element has native controls, does not autoplay, and its source is the job download URL.
- Queued, running, failed, and cancelled jobs do not show a player.
- If the file is missing, the row shows the existing error and no player.
- Download stays a link with the `download` attribute.
- `GET /api/renders/{job_id}/download` remains the only file URL.
- The response is inline and still carries the file name.
- The path must stay inside the exports directory.
- The file is not copied into browser memory.
- Remove the Campaigns and Analytics & Earnings nav items and delete their pages.
- The dashboard no longer shows Active Campaigns, Total Views, Estimated Earnings, or Confirmed Earnings.
- `GET /api/dashboard` no longer includes `active_campaigns`, `total_views`, `estimated_earnings_usd`, or `confirmed_earnings_usd`.
- The dashboard still shows project, clip, and render counts, and the storage readout.
- The campaigns table stays. No migration.
- Do not change single-clip export or the reel branch.

---

### Task 1: Inline download and clipping-only dashboard metrics

**Files:**
- Modify: `backend/app/api/renders.py` (download handler)
- Modify: `backend/app/api/dashboard.py`
- Modify: `backend/tests/test_projects_and_render.py` (dashboard and download assertions)

**Interfaces:**
- Consumes: the existing `GET /api/renders/{job_id}/download` and `GET /api/dashboard`.
- Produces: download response `Content-Disposition` starts with `inline` and includes the file name. Dashboard `metrics` keys are only `total_projects`, `total_media_assets`, `generated_clips`, `approved_clips`, `rejected_clips`, `processing_jobs`, and `completed_renders`.

- [ ] **Step 1: Write the failing test**

In `backend/tests/test_projects_and_render.py`, replace the dashboard assertions that expect views and earnings:

```python
    assert dash["metrics"]["total_projects"] == 1
    assert dash["metrics"]["total_media_assets"] == 1
    assert dash["metrics"]["generated_clips"] == 2
    assert dash["metrics"]["completed_renders"] == 2
    assert set(dash["metrics"]) == {
        "total_projects",
        "total_media_assets",
        "generated_clips",
        "approved_clips",
        "rejected_clips",
        "processing_jobs",
        "completed_renders",
    }
    assert dash["storage"]["exports_bytes"] > 0
```

On the existing download response in the same test, after `assert dl_res.status_code == 200`, add:

```python
    disposition = dl_res.headers["content-disposition"]
    assert disposition.lower().startswith("inline")
    assert "filename=" in disposition.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_projects_and_render.py::test_project_trim_edl_vertical_export_and_dashboard -q`

Expected: FAIL because the metrics set still contains `active_campaigns`, `total_views`, `estimated_earnings_usd`, and `confirmed_earnings_usd`, or because `content-disposition` is `attachment`.

- [ ] **Step 3: Write minimal implementation**

In `backend/app/api/dashboard.py`, delete the `active_campaigns` query and the `Campaign` import if it becomes unused. Return metrics without the four removed keys:

```python
        "metrics": {
            "total_projects": total_projects,
            "total_media_assets": total_media_assets,
            "generated_clips": generated_clips,
            "approved_clips": approved_clips,
            "rejected_clips": rejected_clips,
            "processing_jobs": processing_jobs,
            "completed_renders": completed_renders,
        },
```

In `backend/app/api/renders.py`, change the download `FileResponse` to:

```python
    return FileResponse(
        str(safe_out),
        media_type="video/mp4",
        filename=safe_out.name,
        content_disposition_type="inline",
    )
```

Leave `ensure_within_directory` as it is.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_projects_and_render.py::test_project_trim_edl_vertical_export_and_dashboard -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/renders.py backend/app/api/dashboard.py backend/tests/test_projects_and_render.py
git commit -m "feat(queue): serve finished exports inline and drop non-clipping metrics"
```

---

### Task 2: Queue player and clipping-only navigation

**Files:**
- Modify: `frontend/lib/types.ts`
- Modify: `frontend/views/DashboardPage.tsx`
- Modify: `frontend/views/RenderQueuePage.tsx`
- Modify: `frontend/components/WorkspaceShell.tsx`
- Modify: `frontend/components/WorkspaceShell.test.tsx`
- Modify: `frontend/app/home.smoke.test.tsx`
- Create: `frontend/views/RenderQueuePage.test.tsx`
- Delete: `frontend/app/analytics/page.tsx`
- Delete: `frontend/app/campaigns/page.tsx`

**Interfaces:**
- Consumes: `job.download_url` and `resolveApiUrl(job.download_url, apiBaseUrl)`. Dashboard metrics no longer include the four removed fields.
- Produces: a `video` element only when `job.has_output && job.download_url`. Nav links no longer include Campaigns or Analytics & Earnings.

- [ ] **Step 1: Write the failing test**

Create `frontend/views/RenderQueuePage.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RenderQueuePage } from "@/views/RenderQueuePage";
import type { RenderJob } from "@/lib/types";

function job(overrides: Partial<RenderJob> = {}): RenderJob {
  return {
    id: "job-1",
    project_id: "project-1",
    clip_id: "clip-1",
    clip_title: "Hook",
    status: "completed",
    progress_pct: 100,
    eta_seconds: 0,
    encoder_requested: "auto",
    encoder_used: "libx264",
    edl_version: 1,
    output_path: "C:/data/exports/hook.mp4",
    has_output: true,
    download_url: "/api/renders/job-1/download",
    error_message: null,
    created_at: "2026-12-16T00:00:00Z",
    started_at: "2026-12-16T00:00:01Z",
    completed_at: "2026-12-16T00:00:02Z",
    ...overrides,
  };
}

describe("RenderQueuePage", () => {
  it("plays a finished export from the download URL without autoplay", () => {
    const { container } = render(
      <RenderQueuePage jobs={[job()]} apiBaseUrl="http://127.0.0.1:8765" onRefresh={vi.fn()} />
    );
    const video = container.querySelector("video");
    expect(video).not.toBeNull();
    expect(video).toHaveAttribute("src", "http://127.0.0.1:8765/api/renders/job-1/download");
    expect(video).toHaveAttribute("controls");
    expect(video?.hasAttribute("autoplay")).toBe(false);
    expect(screen.getByRole("link", { name: /download mp4/i })).toHaveAttribute("download");
  });

  it("does not show a player when the job has no output", () => {
    const { container } = render(
      <RenderQueuePage
        jobs={[job({ status: "failed", has_output: false, download_url: null, error_message: "Render failed" })]}
        apiBaseUrl="http://127.0.0.1:8765"
        onRefresh={vi.fn()}
      />
    );
    expect(container.querySelector("video")).toBeNull();
    expect(screen.getByText("Render failed")).toBeInTheDocument();
  });
});
```

In `frontend/components/WorkspaceShell.test.tsx`, remove `active_campaigns`, `total_views`, `estimated_earnings_usd`, and `confirmed_earnings_usd` from the dashboard mock. After the AI Analysis link assertion, add:

```tsx
    expect(screen.queryByRole("link", { name: /campaigns/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /analytics/i })).not.toBeInTheDocument();
```

In `frontend/app/home.smoke.test.tsx`, remove those same four fields from the dashboard fetch payload. Replace `expect(screen.getAllByText("$0.00").length).toBe(2);` with:

```tsx
    expect(screen.queryByText("Estimated Earnings")).not.toBeInTheDocument();
    expect(screen.queryByText("Confirmed Earnings")).not.toBeInTheDocument();
    expect(screen.queryByText("Total Views")).not.toBeInTheDocument();
    expect(screen.queryByText("Active Campaigns")).not.toBeInTheDocument();
    expect(screen.queryByText("$0.00")).not.toBeInTheDocument();
    expect(screen.getByText("Total Projects")).toBeInTheDocument();
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend; npx vitest run views/RenderQueuePage.test.tsx components/WorkspaceShell.test.tsx app/home.smoke.test.tsx`

Expected: FAIL because the queue page has no `video` element, and the shell still links to Campaigns and Analytics.

- [ ] **Step 3: Write minimal implementation**

In `frontend/lib/types.ts`, delete `active_campaigns`, `total_views`, `estimated_earnings_usd`, and `confirmed_earnings_usd` from `DashboardSummary["metrics"]`.

In `frontend/views/DashboardPage.tsx`, delete the Active Campaigns, Total Views, Estimated Earnings, and Confirmed Earnings entries from `statCards`.

In `frontend/components/WorkspaceShell.tsx`, remove the `campaigns` and `analytics` nav items and their unused icon imports (`BarChart3`, `ShieldCheck`). Remove those two ids from the `NavTab` union.

Delete `frontend/app/analytics/page.tsx` and `frontend/app/campaigns/page.tsx`.

In `frontend/views/RenderQueuePage.tsx`, inside each job card, after the header row and before the progress block, add:

```tsx
                {job.has_output && job.download_url && (
                  <video
                    controls
                    playsInline
                    preload="metadata"
                    className="max-h-80 w-full rounded-md bg-black"
                    src={resolveApiUrl(job.download_url, apiBaseUrl)}
                  />
                )}
```

Do not set `autoPlay`. Leave the Download anchor and its `download` attribute in place.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend; npx vitest run views/RenderQueuePage.test.tsx components/WorkspaceShell.test.tsx app/home.smoke.test.tsx; npm run typecheck`

Expected: PASS and `tsc --noEmit` exits 0.

- [ ] **Step 5: Commit**

```bash
git add frontend/lib/types.ts frontend/views/DashboardPage.tsx frontend/views/RenderQueuePage.tsx frontend/views/RenderQueuePage.test.tsx frontend/components/WorkspaceShell.tsx frontend/components/WorkspaceShell.test.tsx frontend/app/home.smoke.test.tsx frontend/app/analytics/page.tsx frontend/app/campaigns/page.tsx
git commit -m "feat(queue): preview finished clips and remove non-clipping screens"
```
