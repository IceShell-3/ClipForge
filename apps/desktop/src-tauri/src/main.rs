#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod commands;
mod worker;

use commands::{
    activate_edl, apply_edl_op, create_project, doctor, entitlement_activate_local,
    entitlement_clear_local, entitlement_create_stripe_test_checkout, entitlement_get,
    entitlement_redeem_stripe_test_session, entitlement_stripe_test_status, get_edl,
    list_projects, pick_and_import, pick_and_render, resolve_python_and_repo, reveal_path,
    start_analysis, start_draft,
};
use std::sync::Mutex;
use tauri::Manager;
use worker::{Worker, WorkerState};

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(WorkerState(Mutex::new(None)))
        .setup(|app| {
            let (python, repo) = resolve_python_and_repo()?;
            let worker = Worker::spawn(python, repo)?;
            let state = app.state::<WorkerState>();
            let mut guard = state
                .0
                .lock()
                .map_err(|_| "worker lock poisoned")?;
            *guard = Some(worker);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            doctor,
            list_projects,
            create_project,
            pick_and_import,
            start_analysis,
            start_draft,
            get_edl,
            apply_edl_op,
            activate_edl,
            pick_and_render,
            reveal_path,
            entitlement_get,
            entitlement_activate_local,
            entitlement_clear_local,
            entitlement_stripe_test_status,
            entitlement_create_stripe_test_checkout,
            entitlement_redeem_stripe_test_session
        ])
        .run(tauri::generate_context!())
        .expect("error while running ClipForge desktop");
}
