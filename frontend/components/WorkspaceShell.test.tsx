import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { WorkspaceProvider } from "@/components/WorkspaceProvider";
import { WorkspaceShell } from "@/components/WorkspaceShell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/lib/api", () => ({
  getApiBaseUrl: vi.fn(async () => "http://127.0.0.1:8765"),
  api: {
    getCapabilities: vi.fn(async () => ({
      encoders: { recommended: "h264_nvenc" },
      gpus: [{ name: "GPU" }],
    })),
    getProfiles: vi.fn(async () => ({ profiles: [] })),
    getDashboard: vi.fn(async () => ({
      metrics: {
        total_projects: 0,
        total_media_assets: 0,
        generated_clips: 0,
        approved_clips: 0,
        rejected_clips: 0,
        processing_jobs: 0,
        completed_renders: 0,
      },
      storage: {
        data_dir: "C:/data",
        app_data_bytes: 0,
        exports_bytes: 0,
        thumbnails_bytes: 0,
        disk_free_gb: 1,
        disk_total_gb: 2,
      },
      recent_activity: [],
    })),
    listMedia: vi.fn(async () => []),
    listProjects: vi.fn(async () => []),
    listRenders: vi.fn(async () => []),
    createProject: vi.fn(),
  },
}));

describe("WorkspaceShell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders primary nav links for ClipForge routes", async () => {
    render(
      <WorkspaceProvider>
        <WorkspaceShell>
          <div>child</div>
        </WorkspaceShell>
      </WorkspaceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText("ClipForge AI")).toBeInTheDocument();
    });
    expect(screen.getByRole("navigation", { name: /primary navigation/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /dashboard/i })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: /media library/i })).toHaveAttribute("href", "/media");
    expect(screen.getByRole("link", { name: /project studio/i })).toHaveAttribute("href", "/studio");
    expect(screen.getByRole("link", { name: /render queue/i })).toHaveAttribute("href", "/queue");
    expect(screen.getByRole("link", { name: /ai analysis/i })).toHaveAttribute("href", "/analysis");
    expect(screen.queryByRole("link", { name: /campaigns/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /analytics/i })).not.toBeInTheDocument();
  });
});