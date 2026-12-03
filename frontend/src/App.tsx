import { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  Cpu,
  Film,
  LayoutDashboard,
  ListVideo,
  Scissors,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { api, getApiBaseUrl } from "@/lib/api";
import type {
  DashboardSummary,
  EditingProfile,
  MediaAsset,
  Project,
  RenderJob,
  SystemCapabilities,
} from "@/lib/types";
import { DashboardPage } from "@/pages/DashboardPage";
import { MediaLibraryPage } from "@/pages/MediaLibraryPage";
import { StudioPage } from "@/pages/StudioPage";
import { RenderQueuePage } from "@/pages/RenderQueuePage";
import { UpcomingPhasePage } from "@/pages/UpcomingPhasePage";

type NavTab =
  | "dashboard"
  | "media"
  | "studio"
  | "queue"
  | "analysis"
  | "campaigns"
  | "analytics";

export function App() {
  const [tab, setTab] = useState<NavTab>("dashboard");
  const [apiBaseUrl, setApiBaseUrl] = useState("");
  const [capabilities, setCapabilities] = useState<SystemCapabilities | null>(null);
  const [profiles, setProfiles] = useState<EditingProfile[]>([]);
  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [media, setMedia] = useState<MediaAsset[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [renders, setRenders] = useState<RenderJob[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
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

  async function handleCreateProjectWithAsset(asset: MediaAsset) {
    const baseName = asset.filename.replace(/\.[^.]+$/, "");
    const created = await api.createProject({
      name: `${baseName} Clips`,
      source_asset_id: asset.id,
      editing_profile: "podcasts",
      target_platform: "tiktok",
    });
    await refreshAll();
    setSelectedProjectId(created.id);
    setTab("studio");
  }

  const navItems: Array<{ id: NavTab; label: string; icon: typeof LayoutDashboard; badge?: string }> = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "media", label: "Media Library", icon: Film, badge: String(media.length) },
    { id: "studio", label: "Project Studio", icon: Scissors, badge: String(projects.length) },
    {
      id: "queue",
      label: "Render Queue",
      icon: ListVideo,
      badge: renders.filter((r) => r.status === "running" || r.status === "queued").length
        ? `${renders.filter((r) => r.status === "running" || r.status === "queued").length} active`
        : String(renders.length),
    },
    { id: "analysis", label: "AI Analysis", icon: Sparkles, badge: "Ph 2" },
    { id: "campaigns", label: "Campaigns", icon: ShieldCheck, badge: "Ph 4" },
    { id: "analytics", label: "Analytics & Earnings", icon: BarChart3, badge: "Ph 5" },
  ];

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <aside className="flex w-64 shrink-0 flex-col border-r border-border bg-card/60">
        <div className="flex items-center justify-between border-b border-border px-4 py-4">
          <div>
            <div className="text-base font-bold tracking-tight">ClipForge AI</div>
            <div className="text-[11px] text-muted-foreground">Local Clipping Studio v0.1</div>
          </div>
          <Badge variant="default">Ph 1</Badge>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-primary text-primary-foreground font-medium"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.badge && (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                      active ? "bg-white/20 text-white" : "bg-secondary text-muted-foreground"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-border p-3 text-xs">
          <div className="flex items-center gap-2 text-muted-foreground">
            <Cpu className="h-3.5 w-3.5 text-indigo-400" />
            <span className="truncate">
              {capabilities
                ? `${capabilities.encoders.recommended} · ${capabilities.gpus[0]?.name ?? "CPU"}`
                : "Detecting hardware…"}
            </span>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-auto p-6 lg:p-8">
        {backendError && (
          <div
            role="alert"
            className="mb-6 flex items-center justify-between gap-4 rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300"
          >
            <span>Backend connection issue: {backendError}</span>
            <button
              type="button"
              onClick={() => {
                api.getCapabilities(true).then(setCapabilities).catch(() => undefined);
                api.getProfiles().then((res) => setProfiles(res.profiles)).catch(() => undefined);
                refreshAll();
              }}
              className="rounded border border-red-400/40 px-2.5 py-1 text-xs font-medium hover:bg-red-500/20"
            >
              Retry
            </button>
          </div>
        )}

        {tab === "dashboard" && (
          <DashboardPage
            summary={dashboard}
            capabilities={capabilities}
            loading={loading}
            onNavigate={(next) => setTab(next)}
          />
        )}

        {tab === "media" && (
          <MediaLibraryPage
            assets={media}
            apiBaseUrl={apiBaseUrl}
            onRefresh={refreshAll}
            onCreateProjectWithAsset={handleCreateProjectWithAsset}
          />
        )}

        {tab === "studio" && (
          <StudioPage
            projects={projects}
            assets={media}
            profiles={profiles}
            capabilities={capabilities}
            apiBaseUrl={apiBaseUrl}
            selectedProjectId={selectedProjectId}
            onSelectProject={setSelectedProjectId}
            onRefreshAll={refreshAll}
            onNavigateQueue={() => setTab("queue")}
          />
        )}

        {tab === "queue" && (
          <RenderQueuePage jobs={renders} apiBaseUrl={apiBaseUrl} onRefresh={refreshAll} />
        )}

        {tab === "analysis" && (
          <UpcomingPhasePage
            title="AI Analysis Workspace"
            phase="Phase 2"
            description="Full-video transcription (Faster Whisper on CUDA), scene boundary detection (PySceneDetect), audio peaks/silence, OpenCV motion tracking, and configurable 0–100 highlight scoring estimates."
            readinessNote="Phase 1 editing profiles and database columns (ai_score, selection_rationale) are already provisioned."
            plannedCapabilities={[
              "Local Faster Whisper GPU transcription with word timestamps and low-confidence review flags",
              "PySceneDetect scene boundaries + audio energy & silence detection",
              "Configurable weighted scoring (Opening Hook 25%, Entertainment 20%, Retention 20%, Narrative 15%, Visual 10%, Campaign 10%)",
              "Interactive highlight boundary adjustment feeding directly into Project Studio & EDL",
            ]}
          />
        )}

        {tab === "campaigns" && (
          <UpcomingPhasePage
            title="Campaign Manager & Compliance"
            phase="Phase 4"
            description="Structured, non-hardcoded campaign rule management with AI rule extraction, mandatory human confirmation, compliance verification, and optional ethical/halal content filtering."
            readinessNote="Structured campaign schema (config/campaign_schema.json) and PostgreSQL-ready campaigns table are already migrated."
            plannedCapabilities={[
              "Import campaign briefs, screenshots, PDFs, branding assets, and example videos",
              "AI-assisted rule extraction with ambiguity/contradiction flags and explicit confirmation gate",
              "Compliance Engine classifying every check as Passed, Failed, Manual Review Required, or Not Applicable",
              "Optional configurable Ethical & Halal Content Filter with manual review flags",
            ]}
          />
        )}

        {tab === "analytics" && (
          <UpcomingPhasePage
            title="Analytics & Earnings"
            phase="Phase 5"
            description="Track published URLs, campaign associations, eligible views, CPM, payout caps, remaining budgets, production costs, and net profit — strictly from authorized APIs or manual entry."
            readinessNote="Zero fake analytics are ever generated. Dashboard currently reports 0 views and $0.00 earnings until real entries are recorded in Phase 5."
            plannedCapabilities={[
              "Distinguish Estimated vs Approved vs Received payouts",
              "Configurable CPM rates, payout cap scopes, and remaining campaign budget tracking",
              "Production cost and platform fee accounting for real profit calculation",
              "Exportable CSV/JSON/PDF campaign performance reports",
            ]}
          />
        )}
      </main>
    </div>
  );
}
export default App;
