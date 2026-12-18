use crate::worker::{Worker, WorkerState};
use serde_json::{json, Value};
use std::path::PathBuf;
use std::process::Command;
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

#[tauri::command]
pub fn start_draft(
    project_id: String,
    run_id: String,
    preset: String,
    state: State<WorkerState>,
) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request(
            "draft.start",
            json!({
                "projectId": project_id,
                "runId": run_id,
                "preset": preset,
            }),
        )
    })
}

#[tauri::command]
pub fn get_edl(
    project_id: String,
    revision: Option<i64>,
    state: State<WorkerState>,
) -> Result<Value, String> {
    with_worker(&state, |w| {
        let mut params = json!({ "projectId": project_id });
        if let Some(rev) = revision {
            params["revision"] = json!(rev);
        }
        w.request("edl.get", params)
    })
}

#[tauri::command]
pub fn apply_edl_op(payload: Value, state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("edl.applyOp", payload))
}

#[tauri::command]
pub fn activate_edl(
    project_id: String,
    target_revision: i64,
    expected_active_revision: i64,
    state: State<WorkerState>,
) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request(
            "edl.activate",
            json!({
                "projectId": project_id,
                "targetRevision": target_revision,
                "expectedActiveRevision": expected_active_revision,
            }),
        )
    })
}

#[tauri::command]
pub fn pick_and_render(
    app: tauri::AppHandle,
    project_id: String,
    revision: i64,
    preset: String,
    overwrite: bool,
    state: State<WorkerState>,
) -> Result<Value, String> {
    let file = app
        .dialog()
        .file()
        .set_file_name("clipforge-export.mp4")
        .add_filter("MP4", &["mp4"])
        .blocking_save_file()
        .ok_or("Export cancelled")?;
    let path = file
        .into_path()
        .map_err(|_| "Could not resolve save path")?;
    with_worker(&state, |w| {
        let grant = w.request(
            "grant.writeFile",
            json!({ "path": path.to_string_lossy() }),
        )?;
        let grant_id = grant
            .get("writeGrantId")
            .and_then(|v| v.as_str())
            .ok_or("Write grant missing id")?;
        w.request(
            "render.start",
            json!({
                "projectId": project_id,
                "revision": revision,
                "preset": preset,
                "saveGrantId": grant_id,
                "overwriteConfirmed": overwrite,
            }),
        )
    })
}

#[tauri::command]
pub fn entitlement_get(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("entitlement.get", json!({})))
}

#[tauri::command]
pub fn entitlement_activate_local(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request(
            "entitlement.activateLocal",
            json!({ "confirmation": "I_UNDERSTAND_TEST_ONLY" }),
        )
    })
}

#[tauri::command]
pub fn entitlement_clear_local(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("entitlement.clearLocal", json!({})))
}

#[tauri::command]
pub fn entitlement_stripe_test_status(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| w.request("entitlement.stripeTestStatus", json!({})))
}

#[tauri::command]
pub fn entitlement_create_stripe_test_checkout(state: State<WorkerState>) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request("entitlement.createStripeTestCheckout", json!({}))
    })
}

#[tauri::command]
pub fn entitlement_redeem_stripe_test_session(
    session_id: String,
    state: State<WorkerState>,
) -> Result<Value, String> {
    with_worker(&state, |w| {
        w.request(
            "entitlement.redeemStripeTestSession",
            json!({ "sessionId": session_id }),
        )
    })
}

#[tauri::command]
pub fn reveal_path(path: String) -> Result<(), String> {
    let p = PathBuf::from(&path);
    let folder = if p.is_file() {
        p.parent()
            .map(|x| x.to_path_buf())
            .ok_or("No parent folder")?
    } else if p.is_dir() {
        p
    } else {
        p.parent()
            .map(|x| x.to_path_buf())
            .ok_or("No parent folder")?
    };
    Command::new("explorer")
        .arg(folder.as_os_str())
        .spawn()
        .map_err(|e| format!("Could not open folder: {e}"))?;
    Ok(())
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
