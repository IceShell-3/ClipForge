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

  it("does not show a player for a running job even when output and download URL exist", () => {
    const { container } = render(
      <RenderQueuePage
        jobs={[job({ status: "running", progress_pct: 42, has_output: true, download_url: "/api/renders/job-1/download" })]}
        apiBaseUrl="http://127.0.0.1:8765"
        onRefresh={vi.fn()}
      />
    );
    expect(container.querySelector("video")).toBeNull();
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