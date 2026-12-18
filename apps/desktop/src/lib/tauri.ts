export type DoctorReport = {
  ok: boolean;
  warnings: string[];
  ffmpeg: { available: boolean; path: string | null };
  tiny_encode: { ok: boolean; encoder: string | null };
  rust: { tauri_ready: boolean };
};

export type ProjectSummary = {
  id: string;
  name: string;
  activeRevision: number | null;
  createdAt: string;
  updatedAt: string;
};

async function invoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  const { invoke: tauriInvoke } = await import("@tauri-apps/api/core");
  return tauriInvoke<T>(cmd, args);
}

export async function isTauriRuntime(): Promise<boolean> {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export const desktopApi = {
  doctor: () => invoke<DoctorReport>("doctor"),
  listProjects: () => invoke<{ projects: ProjectSummary[] }>("list_projects"),
  createProject: (name: string) => invoke<{ projectId: string }>("create_project", { name }),
  pickAndImport: (projectId: string) =>
    invoke<{ assetId: string }>("pick_and_import", { projectId }),
  startAnalysis: (projectId: string) =>
    invoke<{ runId: string; jobId: string; cached: boolean; status: string }>("start_analysis", {
      projectId,
    }),
};
