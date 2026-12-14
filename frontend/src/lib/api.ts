import type {
  AnalysisJob,
  Clip,
  DashboardSummary,
  EditingProfile,
  MediaAsset,
  Project,
  RenderJob,
  SystemCapabilities,
} from "./types";

let cachedBaseUrl: string | null = null;

export async function getApiBaseUrl(): Promise<string> {
  if (cachedBaseUrl !== null) return cachedBaseUrl;
  if (typeof window !== "undefined" && window.clipforge?.getBackendUrl) {
    try {
      cachedBaseUrl = (await window.clipforge.getBackendUrl()).replace(/\/$/, "");
      return cachedBaseUrl;
    } catch {
      cachedBaseUrl = "";
      return cachedBaseUrl;
    }
  }
  const envBase = import.meta.env.VITE_API_BASE_URL as string | undefined;
  if (envBase) {
    cachedBaseUrl = envBase.replace(/\/$/, "");
    return cachedBaseUrl;
  }
  if (typeof window !== "undefined" && window.location?.protocol === "file:") {
    cachedBaseUrl = "http://127.0.0.1:8765";
    return cachedBaseUrl;
  }
  cachedBaseUrl = "";
  return cachedBaseUrl;
}

export function resolveApiUrl(path: string, baseUrl: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${baseUrl}${path}`;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const base = await getApiBaseUrl();
  const res = await fetch(resolveApiUrl(path, base), {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") message = data.detail;
    } catch {
      // Ignore parse error and keep HTTP status message
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export const api = {
  getCapabilities: (refresh = false) =>
    apiFetch<SystemCapabilities>(`/api/system/capabilities?refresh=${refresh}`),
  getProfiles: () => apiFetch<{ profiles: EditingProfile[] }>("/api/system/profiles"),
  getDashboard: () => apiFetch<DashboardSummary>("/api/dashboard"),

  listMedia: (q?: string, mediaType?: string) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (mediaType && mediaType !== "all") params.set("media_type", mediaType);
    const qs = params.toString();
    return apiFetch<MediaAsset[]>(`/api/media${qs ? `?${qs}` : ""}`);
  },
  importLocalMedia: (path: string, mediaType?: string) =>
    apiFetch<{ asset: MediaAsset; duplicate: boolean }>("/api/media/import", {
      method: "POST",
      body: JSON.stringify({ path, media_type: mediaType || null }),
    }),
  uploadMediaFile: (file: File, mediaType?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (mediaType) form.append("media_type", mediaType);
    return apiFetch<{ asset: MediaAsset; duplicate: boolean }>("/api/media/upload", {
      method: "POST",
      body: form,
    });
  },
  deleteMedia: (id: string) =>
    apiFetch<{ deleted: boolean; original_file_preserved: boolean }>(`/api/media/${id}`, {
      method: "DELETE",
    }),

  listProjects: () => apiFetch<Project[]>("/api/projects"),
  createProject: (payload: {
    name: string;
    description?: string;
    editing_profile?: string;
    target_platform?: string;
    source_asset_id?: string | null;
  }) =>
    apiFetch<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProject: (
    id: string,
    payload: Partial<{
      name: string;
      description: string;
      editing_profile: string;
      target_platform: string;
      source_asset_id: string | null;
    }>
  ) =>
    apiFetch<Project>(`/api/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProject: (id: string) =>
    apiFetch<{ deleted: boolean }>(`/api/projects/${id}`, { method: "DELETE" }),

  listProjectClips: (projectId: string) =>
    apiFetch<Clip[]>(`/api/projects/${projectId}/clips`),
  createClip: (
    projectId: string,
    payload: {
      title: string;
      source_asset_id?: string;
      start_time: number;
      end_time: number;
      aspect_ratio: string;
      reframe_mode: string;
    }
  ) =>
    apiFetch<Clip>(`/api/projects/${projectId}/clips`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateClip: (
    clipId: string,
    payload: Partial<{
      title: string;
      start_time: number;
      end_time: number;
      aspect_ratio: string;
      reframe_mode: string;
      status: string;
    }>
  ) =>
    apiFetch<Clip>(`/api/clips/${clipId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteClip: (clipId: string) =>
    apiFetch<{ deleted: boolean }>(`/api/clips/${clipId}`, { method: "DELETE" }),

  listRenders: () => apiFetch<RenderJob[]>("/api/renders"),
  enqueueRender: (clipId: string, encoder = "auto") =>
    apiFetch<RenderJob>("/api/renders", {
      method: "POST",
      body: JSON.stringify({ clip_id: clipId, encoder }),
    }),
  cancelRender: (jobId: string) =>
    apiFetch<RenderJob>(`/api/renders/${jobId}/cancel`, { method: "POST" }),
  retryRender: (jobId: string) =>
    apiFetch<RenderJob>(`/api/renders/${jobId}/retry`, { method: "POST" }),

  startAnalysis: (
    mediaAssetId: string,
    editingProfile: string,
    sourceHasCaptions = false,
    prompt = ""
  ) => {
    const trimmed = prompt.trim();
    return apiFetch<AnalysisJob>("/api/analysis", {
      method: "POST",
      body: JSON.stringify({
        media_asset_id: mediaAssetId,
        editing_profile: editingProfile,
        source_has_captions: sourceHasCaptions,
        ...(trimmed ? { prompt: trimmed } : {}),
      }),
    });
  },
  getAnalysis: (jobId: string) => apiFetch<AnalysisJob>(`/api/analysis/${jobId}`),
  latestAnalysis: (mediaAssetId: string) =>
    apiFetch<AnalysisJob | null>(`/api/analysis?media_asset_id=${encodeURIComponent(mediaAssetId)}`),
  cancelAnalysis: (jobId: string) =>
    apiFetch<AnalysisJob>(`/api/analysis/${jobId}/cancel`, { method: "POST" }),
  nudgeSuggestion: (suggestionId: string, edge: "start" | "end") =>
    apiFetch<AnalysisJob>(`/api/analysis/suggestions/${suggestionId}/nudge`, {
      method: "POST",
      body: JSON.stringify({ edge }),
    }),
  acceptSuggestion: (suggestionId: string) =>
    apiFetch<{ project_id: string; clip_id: string; clip: Clip }>(
      `/api/analysis/suggestions/${suggestionId}/accept`,
      { method: "POST" }
    ),
  getRenderLogs: (jobId: string) =>
    apiFetch<{ job_id: string; logs: string }>(`/api/renders/${jobId}/logs`),
};
