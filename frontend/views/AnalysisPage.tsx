"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { RemotionCaptionLayer } from "@/components/RemotionCaptionLayer";
import { api, resolveApiUrl } from "@/lib/api";
import { aspectDimensions } from "@/lib/aspectRatio";
import { formatDuration } from "@/lib/utils";
import { shiftCaptionCues } from "@/remotion/activeWord";
import type { AnalysisJob, AnalysisSuggestion, EditingProfile, MediaAsset, Project } from "@/lib/types";

interface AnalysisPageProps {
  assets: MediaAsset[];
  profiles: EditingProfile[];
  projects: Project[];
  apiBaseUrl: string;
  initialAssetId: string | null;
  onAccepted: (projectId: string) => void;
}

export function AnalysisPage({
  assets,
  profiles,
  projects,
  apiBaseUrl,
  initialAssetId,
  onAccepted,
}: AnalysisPageProps) {
  const videos = assets.filter((asset) => asset.media_type === "video" || asset.media_type === "reference");
  const [assetId, setAssetId] = useState(initialAssetId ?? videos[0]?.id ?? "");
  const [profileId, setProfileId] = useState(profiles[0]?.id ?? "podcasts");
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [playhead, setPlayhead] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sourceHasCaptions, setSourceHasCaptions] = useState(false);
  const [sessionSignalsJobId, setSessionSignalsJobId] = useState<string | null>(null);
  const [sessionKeywordsJobId, setSessionKeywordsJobId] = useState<string | null>(null);
  const [sessionGeminiHookJobId, setSessionGeminiHookJobId] = useState<string | null>(null);
  const [sessionGeminiMatchJobId, setSessionGeminiMatchJobId] = useState<string | null>(null);
  const [prompt, setPrompt] = useState("");
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const asset = videos.find((item) => item.id === assetId) ?? null;
  const selected: AnalysisSuggestion | null =
    job?.suggestions.find((item) => item.id === selectedId) ?? job?.suggestions[0] ?? null;
  const activeProfile = profiles.find((item) => item.id === profileId) ?? profiles[0];
  const [captionWidth, captionHeight] = aspectDimensions(activeProfile?.default_aspect_ratio ?? "9:16");
  const previewCues = useMemo(
    () =>
      selected
        ? shiftCaptionCues({ generated: true, lines: selected.caption_lines ?? [] }, selected.start_time)
        : null,
    [selected?.caption_lines, selected?.id, selected?.start_time]
  );

  useEffect(() => {
    if (initialAssetId) setAssetId(initialAssetId);
  }, [initialAssetId]);

  useEffect(() => {
    const matches = projects.filter((project) => project.source_asset_id === assetId);
    if (!matches.length) {
      setProfileId("podcasts");
      return;
    }
    const newest = matches.reduce((best, project) =>
      project.updated_at > best.updated_at ? project : best
    );
    setProfileId(newest.editing_profile);
  }, [assetId, projects]);

  useEffect(() => {
    if (!assetId) return;
    setSessionSignalsJobId(null);
    setSessionKeywordsJobId(null);
    setSessionGeminiHookJobId(null);
    setSessionGeminiMatchJobId(null);
    let cancelled = false;
    api
      .latestAnalysis(assetId)
      .then((latest) => {
        if (cancelled || !latest) return;
        setJob(latest);
        setSelectedId(latest.suggestions[0]?.id ?? null);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [assetId]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const timer = window.setInterval(() => {
      api
        .getAnalysis(job.id)
        .then((next) => {
          setJob(next);
          setSelectedId((current) => current ?? next.suggestions[0]?.id ?? null);
          if (next.status === "completed" && next.hook_source === "signals") {
            setSessionSignalsJobId(next.id);
          }
          if (next.status === "completed" && next.match_source === "keywords") {
            setSessionKeywordsJobId(next.id);
          }
          if (next.status === "completed" && next.hook_source === "gemini") {
            setSessionGeminiHookJobId(next.id);
          }
          if (next.status === "completed" && next.match_source === "gemini") {
            setSessionGeminiMatchJobId(next.id);
          }
        })
        .catch((err: unknown) => setNotice(err instanceof Error ? err.message : "Could not refresh analysis"));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [job?.id, job?.status]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !selected) return;
    video.currentTime = selected.start_time;
    setPlayhead(selected.start_time);
  }, [selected?.id]);

  async function handleFind() {
    if (!assetId) return;
    setBusy(true);
    setNotice(null);
    try {
      const started = await api.startAnalysis(assetId, profileId, sourceHasCaptions, prompt);
      setJob(started);
      setSelectedId(started.suggestions[0]?.id ?? null);
      if (started.status === "completed" && started.hook_source === "signals") {
        setSessionSignalsJobId(started.id);
      } else {
        setSessionSignalsJobId(null);
      }
      if (started.status === "completed" && started.match_source === "keywords") {
        setSessionKeywordsJobId(started.id);
      } else {
        setSessionKeywordsJobId(null);
      }
      if (started.status === "completed" && started.hook_source === "gemini") {
        setSessionGeminiHookJobId(started.id);
      } else {
        setSessionGeminiHookJobId(null);
      }
      if (started.status === "completed" && started.match_source === "gemini") {
        setSessionGeminiMatchJobId(started.id);
      } else {
        setSessionGeminiMatchJobId(null);
      }
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not start analysis");
    } finally {
      setBusy(false);
    }
  }

  async function handleNudge(edge: "start" | "end") {
    if (!selected) return;
    setNotice(null);
    try {
      const next = await api.nudgeSuggestion(selected.id, edge);
      setJob(next);
      setSelectedId(selected.id);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not nudge the boundary");
    }
  }

  async function handleAccept() {
    if (!selected) return;
    setBusy(true);
    setNotice(null);
    try {
      const accepted = await api.acceptSuggestion(selected.id);
      onAccepted(accepted.project_id);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not accept this clip");
    } finally {
      setBusy(false);
    }
  }

  const running = job?.status === "queued" || job?.status === "running";
  const stageLabel = job ? `${job.stage} · ${Math.round(job.progress_pct)}%` : "Ready";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">AI Analysis</h1>
          <p className="text-sm text-muted-foreground">
            Ranked suggestions from the transcript, scene cuts, audio energy, and motion.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Video"
            className="h-9 rounded-md border border-border bg-background px-2 text-sm"
            value={assetId}
            onChange={(event) => setAssetId(event.target.value)}
          >
            {videos.map((item) => (
              <option key={item.id} value={item.id}>
                {item.filename}
              </option>
            ))}
          </select>
          <select
            aria-label="Editing profile"
            className="h-9 rounded-md border border-border bg-background px-2 text-sm"
            value={profileId}
            onChange={(event) => setProfileId(event.target.value)}
          >
            {profiles.map((profile) => (
              <option key={profile.id} value={profile.id}>
                {profile.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Prompt"
            type="text"
            className="h-9 w-48 rounded-md border border-border bg-background px-2 text-sm"
            placeholder="e.g. dunks, funny bit, product demo"
            maxLength={200}
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            <input
              type="checkbox"
              className="h-4 w-4"
              checked={sourceHasCaptions}
              onChange={(event) => setSourceHasCaptions(event.target.checked)}
            />
            Video already has captions
          </label>
          <Button onClick={handleFind} disabled={busy || !assetId || running}>
            <Sparkles className="h-4 w-4" /> Find clips
          </Button>
        </div>
      </div>

      {running && (
        <div className="rounded-md border border-border bg-card px-4 py-3 text-sm" role="status">
          <div className="mb-2 flex items-center justify-between">
            <span className="capitalize">{stageLabel}</span>
            <Button size="sm" variant="outline" onClick={() => job && api.cancelAnalysis(job.id).then(setJob)}>
              Cancel
            </Button>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-secondary">
            <div className="h-full bg-primary" style={{ width: `${job?.progress_pct ?? 0}%` }} />
          </div>
          {job?.status === "queued" && (
            <p className="mt-2 text-muted-foreground">Waiting. Another analysis is using the machine.</p>
          )}
          {job?.device === "cpu" && job.stage === "transcribe" && (
            <p className="mt-2 text-indigo-300">Transcribing on CPU.</p>
          )}
          {job?.stage === "opening_pull" && (
            <p className="mt-2 text-indigo-300">
              {job.gemini_allowed ? "Scoring opening pull with Gemini." : "Scoring opening pull with Ollama."}
            </p>
          )}
          {job?.stage === "prompt_match" && (
            <p className="mt-2 text-indigo-300">
              {job.gemini_allowed ? "Matching prompt with Gemini." : "Matching prompt with Ollama."}
            </p>
          )}
        </div>
      )}

      {job?.status === "failed" && job.error_message && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {job.error_message}
        </div>
      )}
      {job?.status === "completed" && job.error_message && (
        <div role="status" className="rounded-md border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          {job.error_message}
        </div>
      )}
      {job?.status === "completed" &&
        job.hook_source === "signals" &&
        job.id === sessionSignalsJobId && (
          <p className="text-sm text-muted-foreground">Opening pull from local signals.</p>
        )}
      {job?.status === "completed" &&
        job.match_source === "keywords" &&
        job.id === sessionKeywordsJobId &&
        job.suggestions.length > 0 && (
          <p className="text-sm text-muted-foreground">Prompt matched with keywords.</p>
        )}
      {job?.status === "completed" && job.hook_source === "gemini" && job.id === sessionGeminiHookJobId && (
        <p className="text-sm text-muted-foreground">Opening pull from Gemini.</p>
      )}
      {job?.status === "completed" && job.match_source === "gemini" && job.id === sessionGeminiMatchJobId && (
        <p className="text-sm text-muted-foreground">Prompt matched with Gemini.</p>
      )}
      {notice && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {notice}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(16rem,0.8fr)]">
        <Card>
          <CardContent className="space-y-3 pt-6">
            <div className="relative overflow-hidden rounded-md border border-border bg-black">
              {asset ? (
                <video
                  ref={videoRef}
                  className="max-h-[420px] w-full"
                  controls
                  preload="metadata"
                  src={resolveApiUrl(asset.stream_url, apiBaseUrl)}
                  onTimeUpdate={(event) => {
                    const time = event.currentTarget.currentTime;
                    setPlayhead(time);
                    if (selected && time >= selected.end_time) {
                      event.currentTarget.pause();
                    }
                  }}
                />
              ) : (
                <div className="flex h-48 items-center justify-center text-sm text-muted-foreground">
                  Import a video to find clips.
                </div>
              )}
              <RemotionCaptionLayer
                cues={previewCues}
                currentTime={selected ? Math.max(0, playhead - selected.start_time) : 0}
                durationSeconds={selected ? Math.max(0.1, selected.end_time - selected.start_time) : 1}
                compositionWidth={captionWidth}
                compositionHeight={captionHeight}
              />
            </div>
            {selected && (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge>Signal score {Math.round(selected.score)}</Badge>
                  <span className="text-xs text-muted-foreground">
                    {formatDuration(selected.start_time)} – {formatDuration(selected.end_time)}
                  </span>
                </div>
                <p className="text-sm">{selected.reason}</p>
                {selected.excerpt && <p className="text-sm text-muted-foreground">“{selected.excerpt}”</p>}
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="outline" onClick={() => handleNudge("start")}>
                    Nudge in
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => handleNudge("end")}>
                    Nudge out
                  </Button>
                  <Button size="sm" onClick={handleAccept} disabled={busy}>
                    Accept
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <div className="space-y-2">
          {(job?.suggestions ?? []).map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSelectedId(item.id)}
              className={`w-full rounded-md border px-3 py-2 text-left text-sm ${
                item.id === selected?.id ? "border-primary bg-primary/10" : "border-border bg-card"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold">{Math.round(item.score)}</span>
                <span className="text-xs text-muted-foreground">
                  {formatDuration(item.start_time)}–{formatDuration(item.end_time)}
                </span>
              </div>
              <p className="text-xs text-muted-foreground">{item.reason}</p>
            </button>
          ))}
          {job?.status === "completed" && job.suggestions.length === 0 && (
            <p className="text-sm text-muted-foreground">No suggestions for this video.</p>
          )}
        </div>
      </div>
    </div>
  );
}
