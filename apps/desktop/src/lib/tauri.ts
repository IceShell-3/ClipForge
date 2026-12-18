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

export type EdlClip = {
  id: string;
  sourceInMs: number;
  sourceOutMs: number;
  score?: number | null;
  reasonCodes?: string[];
  locked?: boolean;
};

export type EdlDocument = {
  clips: EdlClip[];
  captions?: { cues?: unknown[] };
};

export type EdlView = {
  revision: number;
  activeRevision: number | null;
  edl: EdlDocument;
};

export type EntitlementState = {
  plan: string;
  active: boolean;
  source: string;
  features: string[];
  activatedAt: string | null;
  expiresAt: string | null;
  offlineGrace: boolean;
  freeDraftPresets: string[];
  premiumDraftPresets: string[];
  freeExportPresets: string[];
  premiumExportPresets: string[];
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
  startDraft: (projectId: string, runId: string, preset = "balanced_short") =>
    invoke<{ revision: number; jobId?: string; clipCount?: number; warning?: string | null }>(
      "start_draft",
      { projectId, runId, preset }
    ),
  getEdl: (projectId: string, revision?: number) =>
    invoke<EdlView>("get_edl", { projectId, revision: revision ?? null }),
  applyEdlOp: (payload: Record<string, unknown>) =>
    invoke<{ revision: number; edl: EdlDocument }>("apply_edl_op", { payload }),
  activateEdl: (projectId: string, targetRevision: number, expectedActiveRevision: number) =>
    invoke<{ revision: number }>("activate_edl", {
      projectId,
      targetRevision,
      expectedActiveRevision,
    }),
  pickAndRender: (projectId: string, revision: number, preset: string, overwrite: boolean) =>
    invoke<{ jobId: string; outputPath: string }>("pick_and_render", {
      projectId,
      revision,
      preset,
      overwrite,
    }),
  revealPath: (path: string) => invoke<void>("reveal_path", { path }),
  entitlementGet: () => invoke<EntitlementState>("entitlement_get"),
  entitlementActivateLocal: () => invoke<EntitlementState>("entitlement_activate_local"),
  entitlementClearLocal: () => invoke<EntitlementState>("entitlement_clear_local"),
  entitlementStripeTestStatus: () =>
    invoke<{
      configured: boolean;
      hasSecretKey: boolean;
      hasPriceId: boolean;
      testKey: boolean;
      liveKeyRejected: boolean;
      sdkInstalled: boolean;
      note: string;
    }>("entitlement_stripe_test_status"),
  entitlementCreateStripeTestCheckout: () =>
    invoke<{ sessionId: string; url: string; mode: string; liveCharges: boolean }>(
      "entitlement_create_stripe_test_checkout"
    ),
  entitlementRedeemStripeTestSession: (sessionId: string) =>
    invoke<EntitlementState>("entitlement_redeem_stripe_test_session", { sessionId }),
};

export function clipDurationMs(clip: EdlClip): number {
  return Math.max(0, clip.sourceOutMs - clip.sourceInMs);
}

export function timelineDurationMs(edl: EdlDocument | null | undefined): number {
  if (!edl?.clips?.length) return 0;
  return edl.clips.reduce((sum, c) => sum + clipDurationMs(c), 0);
}

export function formatMs(ms: number): string {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}
