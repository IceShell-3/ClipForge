import { useCallback, useEffect, useMemo, useState } from "react";
import {
  clipDurationMs,
  desktopApi,
  formatMs,
  isTauriRuntime,
  timelineDurationMs,
  type EdlClip,
  type EdlDocument,
  type EntitlementState,
  type ProjectSummary,
} from "./lib/tauri";

type View = "library" | "editor";

export function App() {
  const [ready, setReady] = useState(false);
  const [tauri, setTauri] = useState(false);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("Checking desktop host…");
  const [statusKind, setStatusKind] = useState<"ok" | "error" | "">("");
  const [doctorLine, setDoctorLine] = useState("");
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [name, setName] = useState("My project");
  const [selected, setSelected] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [view, setView] = useState<View>("library");
  const [runId, setRunId] = useState<string | null>(null);
  const [revision, setRevision] = useState<number | null>(null);
  const [edl, setEdl] = useState<EdlDocument | null>(null);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [undoStack, setUndoStack] = useState<number[]>([]);
  const [redoStack, setRedoStack] = useState<number[]>([]);
  const [exportPreset, setExportPreset] = useState("1080p30");
  const [draftPreset, setDraftPreset] = useState("balanced_short");
  const [entitlement, setEntitlement] = useState<EntitlementState | null>(null);
  const [stripeConfigured, setStripeConfigured] = useState(false);
  const [stripeSessionId, setStripeSessionId] = useState("");
  const [lastExportPath, setLastExportPath] = useState<string | null>(null);
  const [playheadMs, setPlayheadMs] = useState(0);

  const hasPremium = Boolean(entitlement?.features?.length);

  const durationMs = useMemo(() => timelineDurationMs(edl), [edl]);
  const selectedClip = useMemo(
    () => edl?.clips.find((c) => c.id === selectedClipId) ?? null,
    [edl, selectedClipId]
  );

  const refresh = useCallback(async () => {
    const listed = await desktopApi.listProjects();
    setProjects(listed.projects);
    if (!selected && listed.projects[0]) {
      setSelected(listed.projects[0].id);
    }
  }, [selected]);

  const loadEdl = useCallback(async (projectId: string, rev?: number) => {
    const viewEdl = await desktopApi.getEdl(projectId, rev);
    setRevision(viewEdl.revision);
    setEdl(viewEdl.edl);
    setSelectedClipId(viewEdl.edl.clips[0]?.id ?? null);
    setPlayheadMs(0);
    return viewEdl;
  }, []);

  useEffect(() => {
    void (async () => {
      const inTauri = await isTauriRuntime();
      setTauri(inTauri);
      setReady(true);
      if (!inTauri) {
        setStatus(
          "This UI must run inside the Tauri host. Use tools\\use-rust-toolchain.ps1 then npm run tauri -- dev."
        );
        setStatusKind("error");
        return;
      }
      try {
        const report = await desktopApi.doctor();
        setDoctorLine(
          `ffmpeg=${report.ffmpeg.available ? "yes" : "no"}; encode=${
            report.tiny_encode.ok ? report.tiny_encode.encoder : "fail"
          }; warnings=${report.warnings.length}`
        );
        try {
          setEntitlement(await desktopApi.entitlementGet());
        } catch {
          setEntitlement(null);
        }
        try {
          const st = await desktopApi.entitlementStripeTestStatus();
          setStripeConfigured(Boolean(st.configured));
        } catch {
          setStripeConfigured(false);
        }
        await refresh();
        setStatus("Host connected.");
        setStatusKind("ok");
      } catch (err) {
        setStatus(err instanceof Error ? err.message : String(err));
        setStatusKind("error");
      }
    })();
  }, [refresh]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
        return;
      }
      if (!tauri || busy || view !== "editor" || !selected || revision == null) return;
      if (e.code === "Space") {
        e.preventDefault();
        setPlayheadMs((p) => (p + 1000 > durationMs ? 0 : p + 1000));
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        setPlayheadMs((p) => Math.max(0, p - 1000));
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        setPlayheadMs((p) => Math.min(durationMs, p + 1000));
      } else if (e.key === "Delete" && selectedClipId) {
        e.preventDefault();
        void onRemove();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !e.shiftKey) {
        e.preventDefault();
        void onUndo();
      } else if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === "y" || (e.shiftKey && e.key.toLowerCase() === "z"))) {
        e.preventDefault();
        void onRedo();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tauri, busy, view, selected, revision, selectedClipId, durationMs, undoStack, redoStack]);

  async function onCreate() {
    setBusy(true);
    try {
      const created = await desktopApi.createProject(name.trim() || "Untitled");
      setSelected(created.projectId);
      await refresh();
      setStatus(`Created project ${created.projectId}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onImport() {
    if (!selected) return;
    setBusy(true);
    try {
      const result = await desktopApi.pickAndImport(selected);
      setStatus(`Imported asset ${result.assetId}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onAnalyze() {
    if (!selected) return;
    setBusy(true);
    setProgress(0.05);
    try {
      const result = await desktopApi.startAnalysis(selected);
      setProgress(1);
      setRunId(result.runId);
      setStatus(
        result.cached
          ? `Reused analysis run ${result.runId}`
          : `Analysis complete: ${result.runId}`
      );
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onDraft() {
    if (!selected || !runId) return;
    setBusy(true);
    try {
      const result = await desktopApi.startDraft(selected, runId, draftPreset);
      setUndoStack([]);
      setRedoStack([]);
      await loadEdl(selected, result.revision);
      setView("editor");
      setStatus(
        result.warning
          ? `Draft r${result.revision} (${result.warning})`
          : `Draft revision ${result.revision} (${draftPreset})`
      );
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onActivatePremiumTest() {
    setBusy(true);
    try {
      const next = await desktopApi.entitlementActivateLocal();
      setEntitlement(next);
      setStatus("Local premium test grant active (not a payment).");
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onClearPremiumTest() {
    setBusy(true);
    try {
      const next = await desktopApi.entitlementClearLocal();
      setEntitlement(next);
      if (draftPreset === "youtube_long" || draftPreset === "highlight_dense") {
        setDraftPreset("balanced_short");
      }
      if (exportPreset === "1440p30") {
        setExportPreset("1080p30");
      }
      setStatus("Back to free plan (offline MVP unchanged).");
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onStripeCheckout() {
    setBusy(true);
    try {
      const session = await desktopApi.entitlementCreateStripeTestCheckout();
      setStripeSessionId(session.sessionId);
      window.open(session.url, "_blank", "noopener,noreferrer");
      setStatus(`Stripe TEST checkout opened. After paying, redeem session ${session.sessionId}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onStripeRedeem() {
    if (!stripeSessionId.trim()) return;
    setBusy(true);
    try {
      const next = await desktopApi.entitlementRedeemStripeTestSession(stripeSessionId.trim());
      setEntitlement(next);
      setStatus("Stripe TEST session redeemed — premium_local active (not a live charge).");
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function openEditor() {
    if (!selected) return;
    setBusy(true);
    try {
      await loadEdl(selected);
      setUndoStack([]);
      setRedoStack([]);
      setView("editor");
      setStatus("Opened active revision");
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function applyOp(payload: Record<string, unknown>) {
    if (!selected || revision == null) return;
    setBusy(true);
    try {
      const prev = revision;
      const result = await desktopApi.applyEdlOp({
        projectId: selected,
        baseRevision: revision,
        ...payload,
      });
      setUndoStack((s) => [...s, prev]);
      setRedoStack([]);
      setRevision(result.revision);
      setEdl(result.edl);
      if (payload.op === "remove" && selectedClipId === payload.clipId) {
        setSelectedClipId(result.edl.clips[0]?.id ?? null);
      }
      setStatus(`Edit committed as revision ${result.revision}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onRemove() {
    if (!selectedClipId) return;
    await applyOp({ op: "remove", clipId: selectedClipId });
  }

  async function onSplit() {
    if (!selectedClip) return;
    const mid = Math.floor((selectedClip.sourceInMs + selectedClip.sourceOutMs) / 2);
    await applyOp({ op: "split", clipId: selectedClip.id, atSourceMs: mid });
  }

  async function onTrimIn() {
    if (!selectedClip) return;
    const nextIn = selectedClip.sourceInMs + 250;
    if (nextIn >= selectedClip.sourceOutMs) {
      setStatus("Clip too short to trim in");
      setStatusKind("error");
      return;
    }
    await applyOp({
      op: "trim",
      clipId: selectedClip.id,
      sourceInMs: nextIn,
      sourceOutMs: selectedClip.sourceOutMs,
    });
  }

  async function onTrimOut() {
    if (!selectedClip) return;
    const nextOut = selectedClip.sourceOutMs - 250;
    if (nextOut <= selectedClip.sourceInMs) {
      setStatus("Clip too short to trim out");
      setStatusKind("error");
      return;
    }
    await applyOp({
      op: "trim",
      clipId: selectedClip.id,
      sourceInMs: selectedClip.sourceInMs,
      sourceOutMs: nextOut,
    });
  }

  async function onRestore() {
    if (!selectedClip) return;
    const gapStart = selectedClip.sourceOutMs;
    const gapEnd = gapStart + 500;
    await applyOp({ op: "restore", sourceInMs: gapStart, sourceOutMs: gapEnd });
  }

  async function onMove(delta: -1 | 1) {
    if (!edl || !selectedClipId) return;
    const ids = edl.clips.map((c) => c.id);
    const idx = ids.indexOf(selectedClipId);
    const swap = idx + delta;
    if (idx < 0 || swap < 0 || swap >= ids.length) return;
    const next = [...ids];
    [next[idx], next[swap]] = [next[swap], next[idx]];
    await applyOp({ op: "reorder", orderedIds: next });
  }

  async function onUndo() {
    if (!selected || revision == null || undoStack.length === 0) return;
    const target = undoStack[undoStack.length - 1];
    setBusy(true);
    try {
      await desktopApi.activateEdl(selected, target, revision);
      setUndoStack((s) => s.slice(0, -1));
      setRedoStack((s) => [...s, revision]);
      await loadEdl(selected, target);
      setStatus(`Undo → revision ${target}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onRedo() {
    if (!selected || revision == null || redoStack.length === 0) return;
    const target = redoStack[redoStack.length - 1];
    setBusy(true);
    try {
      await desktopApi.activateEdl(selected, target, revision);
      setRedoStack((s) => s.slice(0, -1));
      setUndoStack((s) => [...s, revision]);
      await loadEdl(selected, target);
      setStatus(`Redo → revision ${target}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onExport() {
    if (!selected || revision == null) return;
    setBusy(true);
    setProgress(0.1);
    try {
      const result = await desktopApi.pickAndRender(selected, revision, exportPreset, true);
      setProgress(1);
      setLastExportPath(result.outputPath);
      setStatus(`Export complete: ${result.outputPath}`);
      setStatusKind("ok");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    } finally {
      setBusy(false);
    }
  }

  async function onRevealExport() {
    if (!lastExportPath) return;
    try {
      await desktopApi.revealPath(lastExportPath);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : String(err));
      setStatusKind("error");
    }
  }

  if (!ready) {
    return (
      <main>
        <h1>ClipForge AI</h1>
        <p className="lead">Starting…</p>
      </main>
    );
  }

  return (
    <main className={view === "editor" ? "wide" : undefined}>
      <header className="topbar">
        <div>
          <h1>ClipForge AI</h1>
          <p className="lead">
            Local desktop host — library, editable timeline, and export. No remote pages, no localhost
            API bridge.
          </p>
        </div>
        {view === "editor" ? (
          <div className="row">
            <button type="button" className="secondary" disabled={busy} onClick={() => setView("library")}>
              Library
            </button>
            <button type="button" className="secondary" disabled={busy || undoStack.length === 0} onClick={() => void onUndo()}>
              Undo
            </button>
            <button type="button" className="secondary" disabled={busy || redoStack.length === 0} onClick={() => void onRedo()}>
              Redo
            </button>
            <button type="button" disabled={busy || revision == null} onClick={() => void onExport()}>
              Export…
            </button>
          </div>
        ) : null}
      </header>

      <section className="panel">
        <h2>Status</h2>
        <p className={`status ${statusKind}`}>{status}</p>
        {doctorLine ? <p className="status">{doctorLine}</p> : null}
        {!tauri ? (
          <p className="status">
            Build with <code>tools\use-rust-toolchain.ps1</code> then <code>npm run tauri -- dev</code>.
          </p>
        ) : null}
        <div className="progress" role="progressbar" aria-valuenow={Math.round(progress * 100)}>
          <span style={{ width: `${Math.round(progress * 100)}%` }} />
        </div>
      </section>

      {view === "library" ? (
        <>
          <section className="panel">
            <h2>Projects</h2>
            <div className="row">
              <input
                aria-label="Project name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                disabled={!tauri || busy}
              />
              <button type="button" disabled={!tauri || busy} onClick={() => void onCreate()}>
                New project
              </button>
              <button
                type="button"
                className="secondary"
                disabled={!tauri || busy}
                onClick={() => void refresh()}
              >
                Refresh
              </button>
            </div>
            <ul className="projects">
              {projects.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy}
                    onClick={() => setSelected(p.id)}
                  >
                    {p.name}
                  </button>
                  <span className="status">
                    {selected === p.id ? "selected" : p.id.slice(0, 8)}
                    {p.activeRevision != null ? ` · r${p.activeRevision}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </section>

          <section className="panel">
            <h2>Plan</h2>
            <p className="status">
              {entitlement
                ? `plan=${entitlement.plan}; features=${entitlement.features.join(",") || "(none)"}; source=${entitlement.source}`
                : "plan=unknown"}
            </p>
            <div className="row">
              <button
                type="button"
                className="secondary"
                disabled={!tauri || busy}
                onClick={() => void onActivatePremiumTest()}
              >
                Activate local test grant
              </button>
              <button
                type="button"
                className="secondary"
                disabled={!tauri || busy || !hasPremium}
                onClick={() => void onClearPremiumTest()}
              >
                Clear grant
              </button>
              <button
                type="button"
                disabled={!tauri || busy || !stripeConfigured}
                onClick={() => void onStripeCheckout()}
              >
                Stripe TEST checkout
              </button>
            </div>
            <div className="row">
              <input
                aria-label="Stripe test session id"
                placeholder="cs_test_…"
                value={stripeSessionId}
                disabled={!tauri || busy}
                onChange={(e) => setStripeSessionId(e.target.value)}
              />
              <button
                type="button"
                className="secondary"
                disabled={!tauri || busy || !stripeSessionId.trim()}
                onClick={() => void onStripeRedeem()}
              >
                Redeem Stripe TEST session
              </button>
            </div>
            <p className="status">
              {stripeConfigured
                ? "Stripe TEST keys detected (sk_test_ only). Live keys are refused."
                : "Stripe TEST not configured — see docs/stripe-test.env.example and docs/PHASE8_COSTS.md."}{" "}
              Free import/edit/1080p always work offline.
            </p>
          </section>

          <section className="panel">
            <h2>Import · analyze · draft</h2>
            <div className="row">
              <label>
                Draft preset{" "}
                <select
                  aria-label="Draft preset"
                  value={draftPreset}
                  disabled={!tauri || busy}
                  onChange={(e) => setDraftPreset(e.target.value)}
                >
                  <option value="balanced_short">balanced_short (free)</option>
                  <option value="balanced">balanced (free)</option>
                  <option value="youtube_long" disabled={!hasPremium}>
                    youtube_long (premium)
                  </option>
                  <option value="highlight_dense" disabled={!hasPremium}>
                    highlight_dense (premium)
                  </option>
                </select>
              </label>
            </div>
            <div className="row">
              <button type="button" disabled={!tauri || busy || !selected} onClick={() => void onImport()}>
                Import video…
              </button>
              <button
                type="button"
                disabled={!tauri || busy || !selected}
                onClick={() => void onAnalyze()}
              >
                Run analysis
              </button>
              <button type="button" disabled={!tauri || busy || !selected || !runId} onClick={() => void onDraft()}>
                Create draft
              </button>
              <button
                type="button"
                className="secondary"
                disabled={!tauri || busy || !selected}
                onClick={() => void openEditor()}
              >
                Open editor
              </button>
            </div>
            {runId ? <p className="status">Last analysis run: {runId}</p> : null}
          </section>
        </>
      ) : (
        <EditorPanel
          revision={revision}
          edl={edl}
          durationMs={durationMs}
          playheadMs={playheadMs}
          selectedClipId={selectedClipId}
          busy={busy}
          exportPreset={exportPreset}
          hasPremium={hasPremium}
          lastExportPath={lastExportPath}
          onSelectClip={setSelectedClipId}
          onSplit={() => void onSplit()}
          onTrimIn={() => void onTrimIn()}
          onTrimOut={() => void onTrimOut()}
          onRemove={() => void onRemove()}
          onRestore={() => void onRestore()}
          onMoveLeft={() => void onMove(-1)}
          onMoveRight={() => void onMove(1)}
          onExportPreset={setExportPreset}
          onExport={() => void onExport()}
          onReveal={() => void onRevealExport()}
          onSeek={setPlayheadMs}
        />
      )}
    </main>
  );
}

function EditorPanel(props: {
  revision: number | null;
  edl: EdlDocument | null;
  durationMs: number;
  playheadMs: number;
  selectedClipId: string | null;
  busy: boolean;
  exportPreset: string;
  hasPremium: boolean;
  lastExportPath: string | null;
  onSelectClip: (id: string) => void;
  onSplit: () => void;
  onTrimIn: () => void;
  onTrimOut: () => void;
  onRemove: () => void;
  onRestore: () => void;
  onMoveLeft: () => void;
  onMoveRight: () => void;
  onExportPreset: (v: string) => void;
  onExport: () => void;
  onReveal: () => void;
  onSeek: (ms: number) => void;
}) {
  const {
    revision,
    edl,
    durationMs,
    playheadMs,
    selectedClipId,
    busy,
    exportPreset,
    hasPremium,
    lastExportPath,
    onSelectClip,
    onSplit,
    onTrimIn,
    onTrimOut,
    onRemove,
    onRestore,
    onMoveLeft,
    onMoveRight,
    onExportPreset,
    onExport,
    onReveal,
    onSeek,
  } = props;

  let cursor = 0;
  const rows: { clip: EdlClip; startMs: number; endMs: number }[] = [];
  for (const clip of edl?.clips ?? []) {
    const len = clipDurationMs(clip);
    rows.push({ clip, startMs: cursor, endMs: cursor + len });
    cursor += len;
  }

  return (
    <>
      <section className="panel">
        <h2>Preview</h2>
        <p className="status">
          Approximate timeline preview (source seek mapping). Revision {revision ?? "—"} · duration{" "}
          {formatMs(durationMs)} · playhead {formatMs(playheadMs)}
        </p>
        <label className="seek">
          <span className="status">Seek</span>
          <input
            type="range"
            min={0}
            max={Math.max(durationMs, 1)}
            value={Math.min(playheadMs, durationMs)}
            aria-label="Timeline playhead"
            disabled={busy || durationMs <= 0}
            onChange={(e) => onSeek(Number(e.target.value))}
          />
        </label>
        <p className="status">Space ≈ +1s · arrows seek · Delete removes · Ctrl+Z / Ctrl+Y undo/redo</p>
      </section>

      <section className="panel">
        <h2>Kept timeline</h2>
        <div className="row">
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onSplit}>
            Split
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onTrimIn}>
            Trim in +250ms
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onTrimOut}>
            Trim out −250ms
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onRemove}>
            Remove
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onRestore}>
            Restore +500ms
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onMoveLeft}>
            Move earlier
          </button>
          <button type="button" className="secondary" disabled={busy || !selectedClipId} onClick={onMoveRight}>
            Move later
          </button>
        </div>
        <ul className="clips" role="listbox" aria-label="Timeline clips">
          {rows.map(({ clip, startMs, endMs }) => {
            const active = clip.id === selectedClipId;
            const underPlayhead = playheadMs >= startMs && playheadMs < endMs;
            return (
              <li key={clip.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={active}
                  className={active ? "clip selected" : "clip"}
                  disabled={busy}
                  onClick={() => onSelectClip(clip.id)}
                >
                  <span>
                    {formatMs(startMs)}–{formatMs(endMs)} · src {clip.sourceInMs}–{clip.sourceOutMs}ms
                    {clip.locked ? " · locked" : ""}
                    {underPlayhead ? " · playhead" : ""}
                  </span>
                  <span className="status">{(clip.reasonCodes || []).join(", ") || "keep"}</span>
                </button>
              </li>
            );
          })}
        </ul>
        {!rows.length ? <p className="status">No clips in this revision.</p> : null}
      </section>

      <section className="panel">
        <h2>Export</h2>
        <div className="row">
          <label>
            Preset{" "}
            <select
              aria-label="Export preset"
              value={exportPreset}
              disabled={busy}
              onChange={(e) => onExportPreset(e.target.value)}
            >
              <option value="1080p30">1080p30 (free)</option>
              <option value="720p30">720p30 (free)</option>
              <option value="1440p30" disabled={!hasPremium}>
                1440p30 (premium)
              </option>
            </select>
          </label>
          <button type="button" disabled={busy || revision == null} onClick={onExport}>
            Export…
          </button>
          <button
            type="button"
            className="secondary"
            disabled={!lastExportPath}
            onClick={onReveal}
          >
            Open export folder
          </button>
        </div>
        {lastExportPath ? <p className="status">Last export: {lastExportPath}</p> : null}
        <p className="status">
          Premium presets need a local test entitlement (`entitlement.activateLocal`). Free 720p/1080p
          always work offline.
        </p>
      </section>
    </>
  );
}
