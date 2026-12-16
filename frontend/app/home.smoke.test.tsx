import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import { WorkspaceProvider } from "@/components/WorkspaceProvider";
import { WorkspaceShell } from "@/components/WorkspaceShell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

describe("Home route dashboard smoke", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/system/capabilities")) {
          return new Response(
            JSON.stringify({
              platform: { os: "Windows", release: "11", architecture: "AMD64", python_version: "3.12.10" },
              cpu: { processor: "Ryzen 7", physical_cores: 8, logical_cores: 16 },
              memory: { total_gb: 31.1, available_gb: 14.0 },
              storage: { data_dir: "C:\\data", total_gb: 500, free_gb: 100, used_gb: 400 },
              gpus: [{ name: "NVIDIA GeForce RTX 4070 Ti SUPER", vendor: "nvidia", vram_mb: 16376, driver_version: "616.64" }],
              ffmpeg: { available: true, path: "ffmpeg.exe", version: "9.0.1" },
              ffprobe: { available: true, path: "ffprobe.exe", version: "9.0.1" },
              encoders: {
                compiled: ["h264_nvenc", "libx264"],
                usable: ["h264_nvenc", "libx264"],
                recommended: "h264_nvenc",
                nvidia_nvenc: true,
                amd_amf: false,
                intel_qsv: false,
                cpu_fallback: true,
              },
              limits: { max_concurrent_renders: 2, external_ai_consent: false },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/system/profiles")) {
          return new Response(JSON.stringify({ profiles: [] }), { status: 200 });
        }
        if (url.includes("/api/dashboard")) {
          return new Response(
            JSON.stringify({
              metrics: {
                total_projects: 2,
                total_media_assets: 1,
                generated_clips: 3,
                approved_clips: 1,
                rejected_clips: 0,
                processing_jobs: 0,
                completed_renders: 2,
              },
              storage: {
                data_dir: "C:\\Users\\jubra\\Projects\\clipforge\\data",
                app_data_bytes: 2048000,
                exports_bytes: 1024000,
                thumbnails_bytes: 64000,
                disk_free_gb: 120.5,
                disk_total_gb: 1900,
              },
              recent_activity: [
                {
                  id: "act-1",
                  event_type: "render.completed",
                  entity_type: "render_job",
                  entity_id: "job-1",
                  message: "Exported 'Hook Segment' (9:16) using h264_nvenc",
                  created_at: new Date().toISOString(),
                },
              ],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
  });

  it("displays real persisted stats and hardware acceleration badge", async () => {
    render(
      <WorkspaceProvider>
        <WorkspaceShell>
          <HomePage />
        </WorkspaceShell>
      </WorkspaceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText("NVENC Ready")).toBeInTheDocument();
      expect(screen.getByText("Exported 'Hook Segment' (9:16) using h264_nvenc")).toBeInTheDocument();
    });
    expect(screen.getByText("Studio Dashboard")).toBeInTheDocument();
    expect(screen.queryByText("Estimated Earnings")).not.toBeInTheDocument();
    expect(screen.queryByText("Confirmed Earnings")).not.toBeInTheDocument();
    expect(screen.queryByText("Total Views")).not.toBeInTheDocument();
    expect(screen.queryByText("Active Campaigns")).not.toBeInTheDocument();
    expect(screen.queryByText("$0.00")).not.toBeInTheDocument();
    expect(screen.getByText("Total Projects")).toBeInTheDocument();
  });
});