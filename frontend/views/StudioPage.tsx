"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Check, Code2, Play, Plus, Scissors, Trash2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { RemotionCaptionLayer } from "@/components/RemotionCaptionLayer";
import { aspectDimensions } from "@/lib/aspectRatio";
import { api, resolveApiUrl } from "@/lib/api";
import { shiftCaptionCues } from "@/remotion/activeWord";
import { subjectTrackStatusLine } from "@/lib/reframe";
import { formatDuration, validateTrimRange } from "@/lib/utils";
import type {
  Clip,
  EditingProfile,
  MediaAsset,
  Project,
  SystemCapabilities,
} from "@/lib/types";

interface StudioPageProps {
  projects: Project[];
  assets: MediaAsset[];
  profiles: EditingProfile[];
  capabilities: SystemCapabilities | null;
  apiBaseUrl: string;
  selectedProjectId: string | null;
  onSelectProject: (id: string | null) => void;
  onRefreshAll: () => Promise<void>;
  onNavigateQueue: () => void;
}

export function StudioPage({
  projects,
  assets,
  profiles,
  capabilities,
  apiBaseUrl,
  selectedProjectId,
  onSelectProject,
  onRefreshAll,
  onNavigateQueue,
}: StudioPageProps) {
  const videoAssets = assets.filter((a) => a.media_type === "video" || a.media_type === "reference");
  const activeProject = projects.find((p) => p.id === selectedProjectId) ?? projects[0] ?? null;
  const activeAsset = activeProject?.source_asset_id
    ? assets.find((a) => a.id === activeProject.source_asset_id) ?? null
    : null;

  const [clips, setClips] = useState<Clip[]>([]);
  const [newProjName, setNewProjName] = useState("");
  const [newProjAssetId, setNewProjAssetId] = useState("");
  const [newProjProfile, setNewProjProfile] = useState("podcasts");

  const [clipTitle, setClipTitle] = useState("Vertical Clip 1");
  const [startTime, setStartTime] = useState("0");
  const [endTime, setEndTime] = useState("3");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [reframeMode, setReframeMode] = useState("center_crop");
  const [encoder, setEncoder] = useState("auto");

  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [edlPreview, setEdlPreview] = useState<Clip | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [playhead, setPlayhead] = useState(0);

  useEffect(() => {
    if (!activeProject) {
      setClips([]);
      return;
    }
    api
      .listProjectClips(activeProject.id)
      .then(setClips)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load clips"));
  }, [activeProject?.id]);

  const trackingActive = clips.some(
    (c) => c.reframe_track_status === "queued" || c.reframe_track_status === "running"
  );

  useEffect(() => {
    if (!activeProject || !trackingActive) return;
    const timer = window.setInterval(() => {
      api
        .listProjectClips(activeProject.id)
        .then(setClips)
        .catch(() => undefined);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [activeProject?.id, trackingActive]);

  useEffect(() => {
    if (!selectedClipId && clips.length > 0) {
      setSelectedClipId(clips[0].id);
    }
    if (selectedClipId && !clips.some((c) => c.id === selectedClipId)) {
      setSelectedClipId(clips[0]?.id ?? null);
    }
  }, [clips, selectedClipId]);

  useEffect(() => {
    if (activeAsset?.duration_seconds) {
      setStartTime("0");
      setEndTime(String(Math.min(15, Math.max(1, Number(activeAsset.duration_seconds.toFixed(1))))));
    }
  }, [activeAsset?.id]);

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newProjName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api.createProject({
        name: newProjName.trim(),
        editing_profile: newProjProfile,
        source_asset_id: newProjAssetId || videoAssets[0]?.id || null,
      });
      setNewProjName("");
      await onRefreshAll();
      onSelectProject(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create project");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateClip(andExport: boolean) {
    if (!activeProject || !activeAsset) {
      setError("Select a project with a linked source video first.");
      return;
    }
    const startNum = Number(startTime);
    const endNum = Number(endTime);
    const validationErr = validateTrimRange(startNum, endNum, activeAsset.duration_seconds);
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setBusy(true);
    setError(null);
    setStatusMsg(null);
    try {
      const created = await api.createClip(activeProject.id, {
        title: clipTitle.trim() || `Clip ${clips.length + 1}`,
        source_asset_id: activeAsset.id,
        start_time: startNum,
        end_time: endNum,
        aspect_ratio: aspectRatio,
        reframe_mode: reframeMode,
      });
      const updatedClips = await api.listProjectClips(activeProject.id);
      setClips(updatedClips);
      setClipTitle(`Vertical Clip ${updatedClips.length + 1}`);

      if (andExport) {
        await api.enqueueRender(created.id, encoder);
        await onRefreshAll();
        setStatusMsg(`Queued ${aspectRatio} export for '${created.title}'.`);
        onNavigateQueue();
      } else {
        await onRefreshAll();
        setStatusMsg(`Saved clip '${created.title}' with EDL v${created.edl_version}.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save clip");
    } finally {
      setBusy(false);
    }
  }

  async function handleEnqueueExisting(clip: Clip) {
    setBusy(true);
    setError(null);
    try {
      await api.enqueueRender(clip.id, encoder);
      await onRefreshAll();
      onNavigateQueue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to queue render");
    } finally {
      setBusy(false);
    }
  }

  async function handleClipStatus(clip: Clip, status: "approved" | "rejected") {
    try {
      await api.updateClip(clip.id, { status });
      if (activeProject) {
        setClips(await api.listProjectClips(activeProject.id));
      }
      await onRefreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status");
    }
  }

  async function handleReframeModeChange(clip: Clip, reframe_mode: string) {
    setError(null);
    try {
      const updated = await api.updateClip(clip.id, { reframe_mode });
      setClips((prev) => prev.map((c) => (c.id === clip.id ? updated : c)));
      await onRefreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update reframe mode");
    }
  }

  async function handleDeleteClip(clip: Clip) {
    try {
      await api.deleteClip(clip.id);
      if (activeProject) {
        setClips(await api.listProjectClips(activeProject.id));
      }
      await onRefreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete clip");
    }
  }

  function markFromPlayhead(which: "in" | "out") {
    const t = videoRef.current?.currentTime ?? 0;
    const formatted = t.toFixed(2);
    if (which === "in") setStartTime(formatted);
    else setEndTime(formatted);
  }

  const matchedClip = clips.find(
    (clip) =>
      clip.caption_cues?.generated && playhead >= clip.start_time && playhead <= clip.end_time
  );
  const [captionWidth, captionHeight] = aspectDimensions(matchedClip?.aspect_ratio ?? aspectRatio);
  const previewCues = useMemo(
    () =>
      matchedClip?.caption_cues
        ? shiftCaptionCues(matchedClip.caption_cues, matchedClip.start_time)
        : null,
    [matchedClip?.caption_cues, matchedClip?.id, matchedClip?.start_time]
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Project & Clip Studio</h1>
        <p className="text-sm text-muted-foreground">
          Preview source footage, define exact trim boundaries, generate versioned EDLs, and export 9:16 vertical clips.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-4">
          <Card>
            <CardHeader>
              <CardTitle>Create Project</CardTitle>
              <CardDescription>Persist source media, editing profile, and clips in SQLite</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateProject} className="space-y-3">
                <Input
                  placeholder="Project name (e.g. Podcast Ep 42)"
                  value={newProjName}
                  onChange={(e) => setNewProjName(e.target.value)}
                  aria-label="New project name"
                />
                <select
                  aria-label="Source video"
                  className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={newProjAssetId}
                  onChange={(e) => setNewProjAssetId(e.target.value)}
                >
                  <option value="">
                    {videoAssets.length ? "Use first imported video" : "No videos imported yet"}
                  </option>
                  {videoAssets.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.filename} ({formatDuration(a.duration_seconds)})
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Editing profile"
                  className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={newProjProfile}
                  onChange={(e) => setNewProjProfile(e.target.value)}
                >
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>
                      Profile: {p.name}
                    </option>
                  ))}
                </select>
                <Button type="submit" className="w-full" disabled={busy || !newProjName.trim()}>
                  <Plus className="h-4 w-4" /> Create Project
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Saved Projects ({projects.length})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {projects.length === 0 ? (
                <p className="text-xs text-muted-foreground">No projects created yet.</p>
              ) : (
                projects.map((p) => {
                  const isSelected = activeProject?.id === p.id;
                  return (
                    <div
                      key={p.id}
                      onClick={() => onSelectProject(p.id)}
                      className={`cursor-pointer rounded-md border p-3 transition-colors ${
                        isSelected
                          ? "border-primary bg-primary/10"
                          : "border-border hover:bg-accent/50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-medium">{p.name}</span>
                        <Badge variant="secondary">{p.clip_count} clips</Badge>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">
                        {p.editing_profile} · {p.target_platform}
                      </p>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4 lg:col-span-8">
          {activeProject && activeAsset ? (
            <>
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle>{activeProject.name}</CardTitle>
                      <CardDescription>
                        Source: {activeAsset.filename} ({activeAsset.width}x{activeAsset.height},{" "}
                        {formatDuration(activeAsset.duration_seconds)})
                      </CardDescription>
                    </div>
                    <Badge variant="default">EDL v1 + FFmpeg</Badge>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="relative overflow-hidden rounded-md border border-border bg-black">
                    <video
                      ref={videoRef}
                      controls
                      preload="metadata"
                      className="max-h-[340px] w-full"
                      src={resolveApiUrl(activeAsset.stream_url, apiBaseUrl)}
                      onTimeUpdate={(event) => setPlayhead(event.currentTarget.currentTime)}
                    />
                    <RemotionCaptionLayer
                      cues={previewCues}
                      currentTime={matchedClip ? Math.max(0, playhead - matchedClip.start_time) : 0}
                      durationSeconds={matchedClip ? Math.max(0.1, matchedClip.end_time - matchedClip.start_time) : 1}
                      compositionWidth={captionWidth}
                      compositionHeight={captionHeight}
                    />
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    <div className="space-y-1">
                      <label className="text-xs text-muted-foreground">Clip Title</label>
                      <Input
                        value={clipTitle}
                        onChange={(e) => setClipTitle(e.target.value)}
                        aria-label="Clip title"
                      />
                    </div>
                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <label className="text-xs text-muted-foreground">Start (sec)</label>
                        <button
                          type="button"
                          onClick={() => markFromPlayhead("in")}
                          className="text-[11px] text-indigo-400 hover:underline"
                        >
                          Use playhead
                        </button>
                      </div>
                      <Input
                        type="number"
                        step="0.1"
                        min="0"
                        value={startTime}
                        onChange={(e) => setStartTime(e.target.value)}
                        aria-label="Start timestamp seconds"
                      />
                    </div>
                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <label className="text-xs text-muted-foreground">End (sec)</label>
                        <button
                          type="button"
                          onClick={() => markFromPlayhead("out")}
                          className="text-[11px] text-indigo-400 hover:underline"
                        >
                          Use playhead
                        </button>
                      </div>
                      <Input
                        type="number"
                        step="0.1"
                        min="0.1"
                        value={endTime}
                        onChange={(e) => setEndTime(e.target.value)}
                        aria-label="End timestamp seconds"
                      />
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs text-muted-foreground">Aspect Ratio</label>
                      <select
                        aria-label="Aspect ratio"
                        className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={aspectRatio}
                        onChange={(e) => setAspectRatio(e.target.value)}
                      >
                        <option value="9:16">9:16 Vertical (1080x1920)</option>
                        <option value="4:5">4:5 Portrait (1080x1350)</option>
                        <option value="1:1">1:1 Square (1080x1080)</option>
                        <option value="16:9">16:9 Landscape (1920x1080)</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs text-muted-foreground">Reframing Mode</label>
                      <select
                        aria-label="Reframing mode"
                        className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={reframeMode}
                        onChange={(e) => setReframeMode(e.target.value)}
                      >
                        <option value="center_crop">Center Crop (Fill Frame)</option>
                        <option value="blur_pad">Background Blur Pad</option>
                        <option value="follow_subject">Follow subject</option>
                      </select>
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs text-muted-foreground">Encoder</label>
                      <select
                        aria-label="Hardware encoder"
                        className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                        value={encoder}
                        onChange={(e) => setEncoder(e.target.value)}
                      >
                        <option value="auto">
                          Auto ({capabilities?.encoders.recommended ?? "auto"})
                        </option>
                        {capabilities?.encoders.usable.map((enc) => (
                          <option key={enc} value={enc}>
                            {enc}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {error && (
                    <div className="rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
                      {error}
                    </div>
                  )}
                  {statusMsg && (
                    <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
                      {statusMsg}
                    </div>
                  )}

                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" disabled={busy} onClick={() => handleCreateClip(false)}>
                      <Scissors className="h-4 w-4" /> Save Clip & EDL
                    </Button>
                    <Button disabled={busy} onClick={() => handleCreateClip(true)}>
                      <Play className="h-4 w-4" /> Export Vertical Clip
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Project Clips ({clips.length})</CardTitle>
                  <CardDescription>Persisted clips with versioned EDL snapshots and review controls</CardDescription>
                </CardHeader>
                <CardContent>
                  {clips.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No clips defined yet. Set In/Out timestamps above and click Export Vertical Clip.
                    </p>
                  ) : (
                    <div className="divide-y divide-border/60">
                      {clips.map((clip) => {
                        const isSelected = selectedClipId === clip.id;
                        const trackStatusLine = isSelected
                          ? subjectTrackStatusLine(clip.reframe_mode, clip.reframe_track_status)
                          : null;
                        return (
                        <div
                          key={clip.id}
                          role="button"
                          tabIndex={0}
                          onClick={() => setSelectedClipId(clip.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") setSelectedClipId(clip.id);
                          }}
                          className={`flex flex-wrap items-center justify-between gap-3 py-3 outline-none ${
                            isSelected ? "rounded-md bg-primary/5 ring-1 ring-primary/30 px-2 -mx-2" : ""
                          }`}
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-2">
                              <span className="text-sm font-medium">{clip.title}</span>
                              <Badge
                                variant={
                                  clip.status === "approved"
                                    ? "success"
                                    : clip.status === "rejected"
                                    ? "destructive"
                                    : clip.status === "rendered"
                                    ? "default"
                                    : "secondary"
                                }
                              >
                                {clip.status}
                              </Badge>
                              <Badge variant="secondary">{clip.aspect_ratio}</Badge>
                              <Badge variant="secondary">{clip.reframe_mode}</Badge>
                            </div>
                            <p className="mt-1 font-mono text-xs text-muted-foreground">
                              {formatDuration(clip.start_time)} → {formatDuration(clip.end_time)} (
                              {clip.duration_seconds.toFixed(1)}s) · EDL v{clip.edl_version}
                            </p>
                            {isSelected && (
                              <div
                                className="mt-2 flex flex-wrap items-center gap-2"
                                onClick={(e) => e.stopPropagation()}
                              >
                                <select
                                  aria-label="Clip reframing mode"
                                  className="h-8 max-w-full rounded-md border border-input bg-background px-2 text-xs"
                                  value={clip.reframe_mode}
                                  onChange={(e) => handleReframeModeChange(clip, e.target.value)}
                                >
                                  <option value="center_crop">Center Crop (Fill Frame)</option>
                                  <option value="blur_pad">Background Blur Pad</option>
                                  <option value="follow_subject">Follow subject</option>
                                </select>
                                {trackStatusLine && (
                                  <span className="text-xs text-muted-foreground">{trackStatusLine}</span>
                                )}
                              </div>
                            )}
                          </div>
                          <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => setEdlPreview(clip)}
                              title="Inspect EDL JSON"
                            >
                              <Code2 className="h-3.5 w-3.5" /> EDL
                            </Button>
                            <Button
                              size="sm"
                              onClick={() => handleEnqueueExisting(clip)}
                              disabled={busy}
                            >
                              Render
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Approve clip"
                              onClick={() => handleClipStatus(clip, "approved")}
                            >
                              <Check className="h-4 w-4 text-emerald-400" />
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Reject clip"
                              onClick={() => handleClipStatus(clip, "rejected")}
                            >
                              <X className="h-4 w-4 text-amber-400" />
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              title="Delete clip"
                              onClick={() => handleDeleteClip(clip)}
                            >
                              <Trash2 className="h-4 w-4 text-muted-foreground hover:text-red-400" />
                            </Button>
                          </div>
                        </div>
                      );
                      })}
                    </div>
                  )}
                </CardContent>
              </Card>

              {edlPreview && (
                <Card>
                  <CardHeader>
                    <div className="flex items-center justify-between">
                      <CardTitle>EDL v{edlPreview.edl_version} — {edlPreview.title}</CardTitle>
                      <Button size="sm" variant="ghost" onClick={() => setEdlPreview(null)}>
                        Close
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <pre className="max-h-72 overflow-auto rounded-md bg-black/70 p-3 font-mono text-xs text-slate-300">
                      {JSON.stringify(edlPreview.edl, null, 2)}
                    </pre>
                  </CardContent>
                </Card>
              )}
            </>
          ) : (
            <Card>
              <CardContent className="py-12 text-center">
                <p className="text-sm font-medium">No active project with source media</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  Import a video in Media Library, then create or select a project on the left.
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
