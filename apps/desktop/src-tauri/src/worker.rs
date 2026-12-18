use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::Mutex;
use uuid::Uuid;

pub struct Worker {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<std::process::ChildStdout>,
}

impl Worker {
    pub fn spawn(python: PathBuf, repo_root: PathBuf) -> Result<Self, String> {
        let mut child = Command::new(python)
            .arg("-m")
            .arg("clipforge")
            .arg("worker")
            .current_dir(&repo_root)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| format!("Failed to start worker: {e}"))?;
        let stdin = child.stdin.take().ok_or("Worker stdin missing")?;
        let stdout = child.stdout.take().ok_or("Worker stdout missing")?;
        Ok(Self {
            child,
            stdin,
            stdout: BufReader::new(stdout),
        })
    }

    pub fn request(&mut self, method: &str, params: Value) -> Result<Value, String> {
        let id = Uuid::new_v4().to_string();
        let msg = json!({
            "v": 1,
            "id": id,
            "method": method,
            "params": params,
        });
        let line = serde_json::to_string(&msg).map_err(|e| e.to_string())?;
        writeln!(self.stdin, "{line}").map_err(|e| format!("Write failed: {e}"))?;
        self.stdin.flush().map_err(|e| format!("Flush failed: {e}"))?;

        loop {
            let mut response = String::new();
            self.stdout
                .read_line(&mut response)
                .map_err(|e| format!("Read failed: {e}"))?;
            if response.trim().is_empty() {
                return Err("Worker closed stdout".into());
            }
            let value: Value =
                serde_json::from_str(&response).map_err(|e| format!("Bad JSON: {e}"))?;
            if value.get("event").is_some() {
                // Progress events are ignored by this sync helper; UI can poll job.get later.
                continue;
            }
            if value.get("id").and_then(|v| v.as_str()) != Some(id.as_str()) {
                continue;
            }
            if value.get("ok").and_then(|v| v.as_bool()) == Some(true) {
                return Ok(value.get("result").cloned().unwrap_or(Value::Null));
            }
            let err = value.get("error").cloned().unwrap_or(json!({}));
            let code = err.get("code").and_then(|v| v.as_str()).unwrap_or("ERROR");
            let message = err
                .get("message")
                .and_then(|v| v.as_str())
                .unwrap_or("Worker error");
            return Err(format!("{code}: {message}"));
        }
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

pub struct WorkerState(pub Mutex<Option<Worker>>);
