import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { formatBytes, formatDuration, validateTrimRange } from "@/lib/utils";
import App from "@/App";

describe("Utility validators & formatters", () => {
  it("formats bytes and durations accurately", () => {
    expect(formatBytes(0)).toBe("0 B");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
    expect(formatDuration(65.4)).toBe("01:05.4");
    expect(formatDuration(null)).toBe("--:--");
  });

  it("validates clip trim bounds safely", () => {
    expect(validateTrimRange(1, 5, 10)).toBeNull();
    expect(validateTrimRange(-1, 5, 10)).toMatch(/negative/i);
    expect(validateTrimRange(5, 5, 10)).toMatch(/greater than/i);
    expect(validateTrimRange(1, 20, 10)).toMatch(/exceeds/i);
  });
});

describe("App Dashboard rendering real API state", () => {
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
                active_campaigns: 0,
                total_views: 0,
                estimated_earnings_usd: 0,
                confirmed_earnings_usd: 0,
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
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText("NVENC Ready")).toBeInTheDocument();
      expect(screen.getByText("Exported 'Hook Segment' (9:16) using h264_nvenc")).toBeInTheDocument();
    });
    expect(screen.getByText("Studio Dashboard")).toBeInTheDocument();
    expect(screen.getAllByText("$0.00").length).toBe(2);
  });
});
