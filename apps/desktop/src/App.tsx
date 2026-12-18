import { useCallback, useEffect, useState } from "react";
import { desktopApi, isTauriRuntime, type ProjectSummary } from "./lib/tauri";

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

  const refresh = useCallback(async () => {
    const listed = await desktopApi.listProjects();
    setProjects(listed.projects);
    if (!selected && listed.projects[0]) {
      setSelected(listed.projects[0].id);
    }
  }, [selected]);

  useEffect(() => {
    void (async () => {
      const inTauri = await isTauriRuntime();
      setTauri(inTauri);
      setReady(true);
      if (!inTauri) {
        setStatus(
          "This UI must run inside the Tauri host. Rust/cargo are required to build apps/desktop (see docs/STATUS.md)."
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
        await refresh();
        setStatus("Host connected.");
        setStatusKind("ok");
      } catch (err) {
        setStatus(err instanceof Error ? err.message : String(err));
        setStatusKind("error");
      }
    })();
  }, [refresh]);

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

  if (!ready) {
    return (
      <main>
        <h1>ClipForge AI</h1>
        <p className="lead">Starting…</p>
      </main>
    );
  }

  return (
    <main>
      <h1>ClipForge AI</h1>
      <p className="lead">
        Local desktop host — doctor, projects, import, and analysis. No remote pages, no localhost
        API bridge.
      </p>

      <section className="panel">
        <h2>Setup</h2>
        <p className={`status ${statusKind}`}>{status}</p>
        {doctorLine ? <p className="status">{doctorLine}</p> : null}
        {!tauri ? (
          <p className="status">
            Build with <code>cargo</code> once Windows Defender allows{" "}
            <code>%USERPROFILE%\.cargo\bin</code>.
          </p>
        ) : null}
      </section>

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
              <span className="status">{selected === p.id ? "selected" : p.id.slice(0, 8)}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2>Import & analyze</h2>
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
        </div>
        <div className="progress" role="progressbar" aria-valuenow={Math.round(progress * 100)}>
          <span style={{ width: `${Math.round(progress * 100)}%` }} />
        </div>
      </section>
    </main>
  );
}
