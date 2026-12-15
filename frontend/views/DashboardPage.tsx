"use client";

import { Activity, Cpu, FolderKanban, HardDrive, Layers, Video } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { formatBytes } from "@/lib/utils";
import type { DashboardSummary, SystemCapabilities } from "@/lib/types";

interface DashboardPageProps {
  summary: DashboardSummary | null;
  capabilities: SystemCapabilities | null;
  loading: boolean;
  onNavigate: (tab: "media" | "studio" | "queue") => void;
}

export function DashboardPage({
  summary,
  capabilities,
  loading,
  onNavigate,
}: DashboardPageProps) {
  const m = summary?.metrics;
  const s = summary?.storage;

  const statCards = [
    { label: "Total Projects", value: m ? String(m.total_projects) : "—" },
    { label: "Generated Clips", value: m ? String(m.generated_clips) : "—" },
    { label: "Approved Clips", value: m ? String(m.approved_clips) : "—" },
    { label: "Rejected Clips", value: m ? String(m.rejected_clips) : "—" },
    { label: "Processing Jobs", value: m ? String(m.processing_jobs) : "—" },
    { label: "Active Campaigns", value: m ? String(m.active_campaigns) : "—" },
    { label: "Total Views", value: m ? String(m.total_views) : "—" },
    {
      label: "Estimated Earnings",
      value: m ? `$${m.estimated_earnings_usd.toFixed(2)}` : "—",
    },
    {
      label: "Confirmed Earnings",
      value: m ? `$${m.confirmed_earnings_usd.toFixed(2)}` : "—",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Studio Dashboard</h1>
          <p className="text-sm text-muted-foreground">
            Live persisted workspace telemetry. All counts reflect actual local database records.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => onNavigate("media")}
            className="inline-flex items-center gap-2 rounded-md border border-border bg-secondary px-3 py-1.5 text-xs font-medium hover:bg-secondary/80"
          >
            <Video className="h-3.5 w-3.5" /> Import Media
          </button>
          <button
            type="button"
            onClick={() => onNavigate("studio")}
            className="inline-flex items-center gap-2 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:bg-primary/90"
          >
            <FolderKanban className="h-3.5 w-3.5" /> Open Project Studio
          </button>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {statCards.map((item) => (
          <Card key={item.label}>
            <CardHeader className="pb-2">
              <CardDescription>{item.label}</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold tabular-nums">
                {loading && !summary ? "…" : item.value}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-indigo-400" /> Hardware & Media Engine
              </CardTitle>
              {!capabilities ? (
                <Badge variant="secondary">Probing…</Badge>
              ) : capabilities.encoders.nvidia_nvenc ? (
                <Badge variant="success">NVENC Ready</Badge>
              ) : capabilities.ffmpeg.available ? (
                <Badge variant="warning">CPU Fallback</Badge>
              ) : (
                <Badge variant="destructive">FFmpeg Missing</Badge>
              )}
            </div>
            <CardDescription>Detected local Windows compute & encoders</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {capabilities ? (
              <>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">CPU</span>
                  <span className="font-medium">
                    {capabilities.cpu.physical_cores}C / {capabilities.cpu.logical_cores}T
                  </span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Memory</span>
                  <span className="font-medium">
                    {capabilities.memory.available_gb} GB free / {capabilities.memory.total_gb} GB
                  </span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">GPU</span>
                  <span className="font-medium">
                    {capabilities.gpus.length > 0
                      ? `${capabilities.gpus[0].name}${capabilities.gpus[0].vram_mb ? ` (${capabilities.gpus[0].vram_mb} MB)` : ""}`
                      : "None detected (CPU mode)"}
                  </span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Recommended Encoder</span>
                  <Badge variant="default">{capabilities.encoders.recommended}</Badge>
                </div>
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {capabilities.encoders.usable.map((enc) => (
                    <Badge key={enc} variant="secondary">
                      {enc}
                    </Badge>
                  ))}
                </div>
              </>
            ) : (
              <p className="text-muted-foreground">Probing hardware capabilities…</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <HardDrive className="h-4 w-4 text-indigo-400" /> Storage Usage
            </CardTitle>
            <CardDescription>
              Original source media stays untouched outside ClipForge data directory
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {s ? (
              <>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">App Data Total</span>
                  <span className="font-medium">{formatBytes(s.app_data_bytes)}</span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Rendered Exports</span>
                  <span className="font-medium">{formatBytes(s.exports_bytes)}</span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Generated Thumbnails</span>
                  <span className="font-medium">{formatBytes(s.thumbnails_bytes)}</span>
                </div>
                <div className="flex justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Volume Free Space</span>
                  <span className="font-medium">
                    {s.disk_free_gb} GB / {s.disk_total_gb} GB
                  </span>
                </div>
                <p className="truncate font-mono text-[11px] text-muted-foreground" title={s.data_dir}>
                  {s.data_dir}
                </p>
              </>
            ) : (
              <p className="text-muted-foreground">Loading storage metrics…</p>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-indigo-400" /> Recent Activity
          </CardTitle>
          <CardDescription>Audit log of real imports, projects, clips, and renders</CardDescription>
        </CardHeader>
        <CardContent>
          {summary && summary.recent_activity.length > 0 ? (
            <ul className="divide-y divide-border/60 text-sm">
              {summary.recent_activity.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-4 py-2.5">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <Layers className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                    <span className="truncate">{item.message}</span>
                  </div>
                  <span className="shrink-0 font-mono text-xs text-muted-foreground">
                    {new Date(item.created_at).toLocaleTimeString()}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">
              No workspace activity yet. Import a video in the Media Library to begin.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
