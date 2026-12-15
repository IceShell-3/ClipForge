"use client";

import { useRef, useState } from "react";
import { Film, FolderOpen, Search, Trash2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { api, resolveApiUrl } from "@/lib/api";
import { formatBytes, formatDuration } from "@/lib/utils";
import type { MediaAsset } from "@/lib/types";

interface MediaLibraryPageProps {
  assets: MediaAsset[];
  apiBaseUrl: string;
  onRefresh: () => Promise<void>;
  onCreateProjectWithAsset: (asset: MediaAsset) => Promise<void>;
  onFindClips: (asset: MediaAsset) => void;
}

const MEDIA_TYPES = ["all", "video", "audio", "image", "logo", "subtitle", "reference"] as const;

export function MediaLibraryPage({
  assets,
  apiBaseUrl,
  onRefresh,
  onCreateProjectWithAsset,
  onFindClips,
}: MediaLibraryPageProps) {
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("all");
  const [localPath, setLocalPath] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "info" | "warn" | "error"; text: string } | null>(
    null
  );
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const filtered = assets.filter((a) => {
    const matchesType = typeFilter === "all" || a.media_type === typeFilter;
    const matchesQuery =
      !search.trim() ||
      a.filename.toLowerCase().includes(search.toLowerCase()) ||
      a.source_path.toLowerCase().includes(search.toLowerCase());
    return matchesType && matchesQuery;
  });

  async function handleImportPath(pathToImport: string) {
    if (!pathToImport.trim()) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.importLocalMedia(pathToImport.trim());
      if (res.duplicate) {
        setNotice({
          kind: "warn",
          text: `Duplicate detected (SHA-256 match): '${res.asset.filename}' is already in your library.`,
        });
      } else {
        setNotice({
          kind: "info",
          text: `Imported '${res.asset.filename}' (original file preserved untouched).`,
        });
        setLocalPath("");
      }
      await onRefresh();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Failed to import local file",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleNativePick() {
    if (!window.clipforge?.selectMediaFiles) return;
    setBusy(true);
    setNotice(null);
    try {
      const paths = await window.clipforge.selectMediaFiles();
      if (!paths.length) return;
      let imported = 0;
      let dupes = 0;
      for (const p of paths) {
        const res = await api.importLocalMedia(p);
        if (res.duplicate) dupes += 1;
        else imported += 1;
      }
      setNotice({
        kind: dupes > 0 && imported === 0 ? "warn" : "info",
        text: `Imported ${imported} file(s)${dupes > 0 ? `, skipped ${dupes} duplicate(s)` : ""}.`,
      });
      await onRefresh();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Native import failed",
      });
    } finally {
      setBusy(false);
    }
  }

  async function handleFileUpload(files: FileList | null) {
    if (!files || !files.length) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.uploadMediaFile(files[0]);
      setNotice({
        kind: res.duplicate ? "warn" : "info",
        text: res.duplicate
          ? `Duplicate detected: '${res.asset.filename}' already exists.`
          : `Uploaded and indexed '${res.asset.filename}'.`,
      });
      await onRefresh();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Upload failed",
      });
    } finally {
      setBusy(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleDelete(asset: MediaAsset) {
    setBusy(true);
    try {
      await api.deleteMedia(asset.id);
      setNotice({
        kind: "info",
        text: `Removed '${asset.filename}' from library. Your original file on disk was preserved.`,
      });
      await onRefresh();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof Error ? err.message : "Failed to remove asset",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Media Library</h1>
        <p className="text-sm text-muted-foreground">
          Import local videos, audio, logos, images, and subtitles with SHA-256 deduplication and FFprobe metadata.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Import Local Media</CardTitle>
          <CardDescription>
            Original files remain untouched on disk. Supported: MP4, MOV, MKV, WEBM, MP3, WAV, PNG, JPG, SRT, ASS.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {window.clipforge?.selectMediaFiles && (
              <Button onClick={handleNativePick} disabled={busy}>
                <FolderOpen className="h-4 w-4" /> Browse Windows Files
              </Button>
            )}
            <div className="flex flex-1 min-w-[260px] gap-2">
              <Input
                placeholder="C:\Videos\source_clip.mp4"
                value={localPath}
                onChange={(e) => setLocalPath(e.target.value)}
                aria-label="Local media file path"
              />
              <Button
                variant="secondary"
                disabled={busy || !localPath.trim()}
                onClick={() => handleImportPath(localPath)}
              >
                Import Path
              </Button>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              className="hidden"
              onChange={(e) => handleFileUpload(e.target.files)}
            />
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload className="h-4 w-4" /> Upload File
            </Button>
          </div>

          {notice && (
            <div
              role="status"
              className={`rounded-md border px-3 py-2 text-xs ${
                notice.kind === "error"
                  ? "border-red-500/40 bg-red-500/10 text-red-300"
                  : notice.kind === "warn"
                  ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                  : "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
              }`}
            >
              {notice.text}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative w-full max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            className="pl-9"
            placeholder="Filter by filename or path…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {MEDIA_TYPES.map((t) => (
            <Button
              key={t}
              size="sm"
              variant={typeFilter === t ? "default" : "outline"}
              onClick={() => setTypeFilter(t)}
              className="capitalize"
            >
              {t}
            </Button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12 text-center">
            <Film className="mb-3 h-8 w-8 text-muted-foreground" />
            <p className="text-sm font-medium">No media assets match your filter</p>
            <p className="text-xs text-muted-foreground">
              Import a local video file above to extract metadata and thumbnails.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((asset) => (
            <Card key={asset.id} className="overflow-hidden">
              <div className="relative aspect-video bg-black/60">
                {asset.thumbnail_url ? (
                  <img
                    src={resolveApiUrl(asset.thumbnail_url, apiBaseUrl)}
                    alt={asset.filename}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="flex h-full items-center justify-center text-muted-foreground">
                    <Film className="h-8 w-8" />
                  </div>
                )}
                <div className="absolute left-2 top-2">
                  <Badge variant="default" className="uppercase">
                    {asset.media_type}
                  </Badge>
                </div>
                {asset.duration_seconds !== null && (
                  <span className="absolute bottom-2 right-2 rounded bg-black/80 px-1.5 py-0.5 font-mono text-[11px]">
                    {formatDuration(asset.duration_seconds)}
                  </span>
                )}
              </div>
              <CardContent className="space-y-3 pt-4">
                <div>
                  <p className="truncate text-sm font-medium" title={asset.filename}>
                    {asset.filename}
                  </p>
                  <p className="truncate font-mono text-[11px] text-muted-foreground" title={asset.source_path}>
                    {asset.source_path}
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5 text-[11px] text-muted-foreground">
                  {asset.width && asset.height && (
                    <Badge variant="secondary">
                      {asset.width}x{asset.height}
                    </Badge>
                  )}
                  {asset.fps && <Badge variant="secondary">{asset.fps} fps</Badge>}
                  {asset.video_codec && <Badge variant="secondary">{asset.video_codec}</Badge>}
                  <Badge variant="secondary">{formatBytes(asset.file_size_bytes)}</Badge>
                </div>
                <div className="flex items-center justify-between gap-2 pt-1">
                  {asset.media_type === "video" || asset.media_type === "reference" ? (
                    <div className="flex flex-1 gap-2">
                      <Button size="sm" className="flex-1" onClick={() => onFindClips(asset)}>
                        Find clips
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        className="flex-1"
                        onClick={() => onCreateProjectWithAsset(asset)}
                      >
                        New Clip Project
                      </Button>
                    </div>
                  ) : (
                    <span className="text-xs text-muted-foreground">Ready for overlays/audio</span>
                  )}
                  <Button
                    size="icon"
                    variant="ghost"
                    title="Remove from library (preserves original file)"
                    onClick={() => handleDelete(asset)}
                  >
                    <Trash2 className="h-4 w-4 text-muted-foreground hover:text-red-400" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
