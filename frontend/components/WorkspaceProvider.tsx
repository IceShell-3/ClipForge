"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { api, getApiBaseUrl } from "@/lib/api";
import type {
  DashboardSummary,
  EditingProfile,
  MediaAsset,
  Project,
  RenderJob,
  SystemCapabilities,
} from "@/lib/types";

export type WorkspaceContextValue = {
  apiBaseUrl: string;
  capabilities: SystemCapabilities | null;
  profiles: EditingProfile[];
  dashboard: DashboardSummary | null;
  media: MediaAsset[];
  projects: Project[];
  renders: RenderJob[];
  loading: boolean;
  backendError: string | null;
  refreshAll: () => Promise<void>;
  selectedProjectId: string | null;
  setSelectedProjectId: (id: string | null) => void;
  analysisAssetId: string | null;
  setAnalysisAssetId: (id: string | null) => void;
  handleCreateProjectWithAsset: (asset: MediaAsset) => Promise<void>;
  goStudio: (projectId?: string) => void;
  goAnalysis: (assetId?: string) => void;
  goQueue: () => void;
  retryBackend: () => void;
};

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

function WorkspaceProviderInner({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [apiBaseUrl, setApiBaseUrl] = useState("");
  const [capabilities, setCapabilities] = useState<SystemCapabilities | null>(null);
  const [profiles, setProfiles] = useState<EditingProfile[]>([]);
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [media, setMedia] = useState<MediaAsset[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [renders, setRenders] = useState<RenderJob[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [analysisAssetId, setAnalysisAssetId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [backendError, setBackendError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [dashRes, mediaRes, projRes, renderRes] = await Promise.all([
        api.getDashboard(),
        api.listMedia(),
        api.listProjects(),
        api.listRenders(),
      ]);
      setDashboard(dashRes);
      setMedia(mediaRes);
      setProjects(projRes);
      setRenders(renderRes);
      setBackendError(null);
    } catch (err) {
      setBackendError(err instanceof Error ? err.message : "Backend API unreachable");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    getApiBaseUrl().then(setApiBaseUrl);
    api.getCapabilities().then(setCapabilities).catch(() => undefined);
    api
      .getProfiles()
      .then((res) => setProfiles(res.profiles))
      .catch(() => undefined);
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const project = searchParams.get("project");
    const asset = searchParams.get("asset");
    if (project) setSelectedProjectId(project);
    if (asset) setAnalysisAssetId(asset);
    else if (pathname === "/analysis") setAnalysisAssetId(null);
  }, [searchParams, pathname]);

  const goStudio = useCallback(
    (projectId?: string) => {
      if (projectId) {
        setSelectedProjectId(projectId);
        router.push(`/studio?project=${encodeURIComponent(projectId)}`);
      } else {
        router.push("/studio");
      }
    },
    [router]
  );

  const goAnalysis = useCallback(
    (assetId?: string) => {
      if (assetId) {
        setAnalysisAssetId(assetId);
        router.push(`/analysis?asset=${encodeURIComponent(assetId)}`);
      } else {
        router.push("/analysis");
      }
    },
    [router]
  );

  const goQueue = useCallback(() => {
    router.push("/queue");
  }, [router]);

  const retryBackend = useCallback(() => {
    api.getCapabilities(true).then(setCapabilities).catch(() => undefined);
    api
      .getProfiles()
      .then((res) => setProfiles(res.profiles))
      .catch(() => undefined);
    void refreshAll();
  }, [refreshAll]);

  const handleCreateProjectWithAsset = useCallback(
    async (asset: MediaAsset) => {
      const baseName = asset.filename.replace(/\.[^.]+$/, "");
      const created = await api.createProject({
        name: `${baseName} Clips`,
        source_asset_id: asset.id,
        editing_profile: "podcasts",
        target_platform: "tiktok",
      });
      await refreshAll();
      goStudio(created.id);
    },
    [refreshAll, goStudio]
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      apiBaseUrl,
      capabilities,
      profiles,
      dashboard,
      media,
      projects,
      renders,
      loading,
      backendError,
      refreshAll,
      selectedProjectId,
      setSelectedProjectId,
      analysisAssetId,
      setAnalysisAssetId,
      handleCreateProjectWithAsset,
      goStudio,
      goAnalysis,
      goQueue,
      retryBackend,
    }),
    [
      apiBaseUrl,
      capabilities,
      profiles,
      dashboard,
      media,
      projects,
      renders,
      loading,
      backendError,
      refreshAll,
      selectedProjectId,
      analysisAssetId,
      handleCreateProjectWithAsset,
      goStudio,
      goAnalysis,
      goQueue,
      retryBackend,
    ]
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  return <WorkspaceProviderInner>{children}</WorkspaceProviderInner>;
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used within WorkspaceProvider");
  }
  return ctx;
}