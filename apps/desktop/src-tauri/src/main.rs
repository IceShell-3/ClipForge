#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod commands;
mod worker;

use commands::{
    create_project, doctor, list_projects, pick_and_import, resolve_python_and_repo, start_analysis,
};
use std::sync::Mutex;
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
            start_analysis
        ])
        .run(tauri::generate_context!())
        .expect("error while running ClipForge desktop");
}
