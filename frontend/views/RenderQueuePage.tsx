"use client";

import { useEffect, useState } from "react";
import { Download, FileText, FolderOpen, RefreshCw, RotateCcw, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { api, resolveApiUrl } from "@/lib/api";
import type { RenderJob } from "@/lib/types";

interface RenderQueuePageProps {
  jobs: RenderJob[];
  apiBaseUrl: string;
  onRefresh: () => Promise<void>;
}

export function RenderQueuePage({ jobs, apiBaseUrl, onRefresh }: RenderQueuePageProps) {
  const [selectedLogs, setSelectedLogs] = useState<{ jobId: string; text: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const hasActive = jobs.some((j) => j.status === "queued" || j.status === "running");

  useEffect(() => {
    if (!hasActive) return;
    const timer = window.setInterval(() => {
      onRefresh().catch(() => undefined);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [hasActive, onRefresh]);

  async function handleCancel(jobId: string) {
    setBusyId(jobId);
    try {
      await api.cancelRender(jobId);
      await onRefresh();
    } finally {
      setBusyId(null);
    }
  }

  async function handleRetry(jobId: string) {
    setBusyId(jobId);
    try {
      await api.retryRender(jobId);
      await onRefresh();
    } finally {
      setBusyId(null);
    }
  }

  async function handleOpenLogs(jobId: string) {
    const res = await api.getRenderLogs(jobId);
    setSelectedLogs({ jobId, text: res.logs || "No log output captured yet." });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Render Queue</h1>
          <p className="text-sm text-muted-foreground">
            Hardware-accelerated FFmpeg export queue with live progress, logs, cancellation, and restart recovery.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => onRefresh()}>
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </Button>
      </div>

      {jobs.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-sm font-medium">Render queue is empty</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Export a clip from Project Studio to queue a vertical MP4 render.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <Card key={job.id}>
              <CardContent className="space-y-3 pt-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold">
                        {job.clip_title ?? `Clip ${job.clip_id.slice(0, 8)}`}
                      </span>
                      <Badge
                        variant={
                          job.status === "completed"
                            ? "success"
                            : job.status === "failed"
                            ? "destructive"
                            : job.status === "running"
                            ? "default"
                            : "warning"
                        }
                      >
                        {job.status}
                      </Badge>
                      <Badge variant="secondary">
                        {job.encoder_used ?? job.encoder_requested}
                      </Badge>
                      <Badge variant="secondary">EDL v{job.edl_version}</Badge>
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                      Job {job.id.slice(0, 8)} · Created {new Date(job.created_at).toLocaleString()}
                      {job.eta_seconds !== null && job.status === "running"
                        ? ` · ETA ${job.eta_seconds.toFixed(1)}s`
                        : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {(job.status === "queued" || job.status === "running") && (
                      <Button
                        size="sm"
                        variant="destructive"
                        disabled={busyId === job.id}
                        onClick={() => handleCancel(job.id)}
                      >
                        <Square className="h-3.5 w-3.5" /> Cancel
                      </Button>
                    )}
                    {(job.status === "failed" || job.status === "cancelled") && (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={busyId === job.id}
                        onClick={() => handleRetry(job.id)}
                      >
                        <RotateCcw className="h-3.5 w-3.5" /> Retry
                      </Button>
                    )}
                    <Button size="sm" variant="outline" onClick={() => handleOpenLogs(job.id)}>
                      <FileText className="h-3.5 w-3.5" /> Logs
                    </Button>
                    {job.has_output && job.download_url && (
                      <a
                        href={resolveApiUrl(job.download_url, apiBaseUrl)}
                        download
                        className="inline-flex h-8 items-center gap-1.5 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground hover:bg-primary/90"
                      >
                        <Download className="h-3.5 w-3.5" /> Download MP4
                      </a>
                    )}
                    {job.has_output && job.output_path && window.clipforge?.revealInExplorer && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => window.clipforge?.revealInExplorer(job.output_path!)}
                      >
                        <FolderOpen className="h-3.5 w-3.5" /> Reveal
                      </Button>
                    )}
                  </div>
                </div>

                {job.status === "completed" && job.has_output && job.download_url && (
                  <video
                    controls
                    playsInline
                    preload="metadata"
                    className="max-h-80 w-full rounded-md bg-black"
                    src={resolveApiUrl(job.download_url, apiBaseUrl)}
                  />
                )}

                <div className="space-y-1">
                  <div className="flex justify-between text-xs text-muted-foreground">
                    <span>Progress</span>
                    <span className="font-mono">{job.progress_pct.toFixed(0)}%</span>
                  </div>
                  <Progress value={job.progress_pct} />
                </div>

                {job.error_message && (
                  <p className="rounded bg-red-500/10 px-2.5 py-1.5 text-xs text-red-300">
                    {job.error_message}
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {selectedLogs && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Render Logs — {selectedLogs.jobId.slice(0, 8)}</CardTitle>
                <CardDescription>Raw FFmpeg command and stderr output</CardDescription>
              </div>
              <Button size="sm" variant="ghost" onClick={() => setSelectedLogs(null)}>
                Close
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <pre className="max-h-80 overflow-auto rounded-md bg-black/80 p-3 font-mono text-xs text-slate-300">
              {selectedLogs.text}
            </pre>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
