use crate::worker::{Worker, WorkerState};
use serde_json::{json, Value};
use std::path::PathBuf;
use tauri::State;
use tauri_plugin_dialog::DialogExt;

fn with_worker<F>(state: &WorkerState, f: F) -> Result<Value, String>
where
    F: FnOnce(&mut Worker) -> Result<Value, String>,
{
    let mut guard = state.0.lock().map_err(|_| "Worker lock poisoned")?;
    let worker = guard.as_mut().ok_or("Worker is not running")?;
    f(worker)
}

#[tauri::command]
pub fn doctor(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("system.doctor", json!({})))
}

#[tauri::command]
pub fn list_projects(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("project.list", json!({})))
}

#[tauri::command]
pub fn create_project(name: String, state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request("project.create", json!({ "name": name }))
    })
}

#[tauri::command]
pub fn pick_and_import(
    app: tauri::AppHandle,
    project_id: String,
    state: State<WorkerState>,
) -> Result<Value, String> {
    let file = app
        .dialog()
        .file()
        .add_filter("Video", &["mp4", "mkv"])
        .blocking_pick_file()
        .ok_or("Import cancelled")?;
    let path = file
        .into_path()
        .map_err(|_| "Could not resolve selected path")?;
    with_worker(&state, |w| {
        let grant = w.request(
            "grant.readFile",
            json!({ "path": path.to_string_lossy() }),
        )?;
        let grant_id = grant
            .get("readGrantId")
            .and_then(|v| v.as_str())
            .ok_or("Grant missing id")?;
        w.request(
            "asset.import",
            json!({ "projectId": project_id, "readGrantId": grant_id }),
        )
    })
}

#[tauri::command]
pub fn start_analysis(project_id: String, state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request(
            "analysis.start",
            json!({ "projectId": project_id, "speech": false }),
        )
    })
}

pub fn resolve_python_and_repo() -> Result<(PathBuf, PathBuf), String> {
    // Prefer engine venv relative to repo root (apps/desktop/src-tauri -> repo).
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let repo = manifest_dir
        .ancestors()
        .nth(3)
        .ok_or("Cannot resolve repository root")?
        .to_path_buf();
    let venv_py = repo.join("engine").join(".venv").join("Scripts").join("python.exe");
    if venv_py.is_file() {
        return Ok((venv_py, repo));
    }
    Err(format!(
        "Engine venv not found at {}. Run .\\tools\\bootstrap.ps1 first.",
        venv_py.display()
    ))
}
