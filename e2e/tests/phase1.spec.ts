import { test, expect } from "@playwright/test";
import { ChildProcess, execFileSync, spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";

const REPO_ROOT = path.resolve(__dirname, "..", "..");
const API_PORT = 8765;
const UI_PORT = 3000;

function waitForHttp(url: string, timeoutMs = 25000): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const attempt = () => {
      const req = http.get(url, (res) => {
        res.resume();
        if (res.statusCode && res.statusCode < 400) {
          resolve();
        } else if (Date.now() < deadline) {
          setTimeout(attempt, 300);
        } else {
          reject(new Error(`Timeout waiting for ${url} (last status ${res.statusCode})`));
        }
      });
      req.on("error", () => {
        if (Date.now() < deadline) setTimeout(attempt, 300);
        else reject(new Error(`Timeout waiting for ${url}`));
      });
    };
    attempt();
  });
}

function killProcessTree(proc: ChildProcess | null): void {
  if (!proc || !proc.pid) return;
  if (process.platform === "win32") {
    try {
      execFileSync("taskkill", ["/F", "/T", "/PID", String(proc.pid)], { stdio: "ignore" });
    } catch {
      // Process may have already exited
    }
  } else {
    try {
      proc.kill("SIGTERM");
    } catch {
      // Ignore
    }
  }
}

let tempDir: string;
let sampleVideo: string;
let backendProc: ChildProcess | null = null;
let frontendProc: ChildProcess | null = null;

test.beforeAll(async () => {
  tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "clipforge-e2e-"));
  const dataDir = path.join(tempDir, "data");
  const dbPath = path.join(dataDir, "e2e.db").replace(/\\/g, "/");
  sampleVideo = path.join(tempDir, "e2e_source.mp4");

  execFileSync(
    "ffmpeg",
    [
      "-hide_banner",
      "-loglevel",
      "error",
      "-y",
      "-f",
      "lavfi",
      "-i",
      "testsrc2=size=1280x720:rate=30:duration=5",
      "-f",
      "lavfi",
      "-i",
      "sine=frequency=440:sample_rate=48000:duration=5",
      "-c:v",
      "libx264",
      "-preset",
      "ultrafast",
      "-pix_fmt",
      "yuv420p",
      "-c:a",
      "aac",
      "-shortest",
      sampleVideo,
    ],
    { stdio: "inherit" }
  );

  const backendDir = path.join(REPO_ROOT, "backend");
  const venvPy = path.join(backendDir, ".venv", "Scripts", "python.exe");
  backendProc = spawn(
    venvPy,
    ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(API_PORT)],
    {
      cwd: backendDir,
      env: {
        ...process.env,
        CLIPFORGE_DATA_DIR: dataDir,
        CLIPFORGE_DATABASE_URL: `sqlite:///${dbPath}`,
      },
      stdio: "pipe",
    }
  );

  const frontendDir = path.join(REPO_ROOT, "frontend");
  const nextBin = path.join(frontendDir, "node_modules", "next", "dist", "bin", "next");
  frontendProc = spawn(
    process.execPath,
    [nextBin, "dev", "-H", "127.0.0.1", "-p", String(UI_PORT)],
    {
      cwd: frontendDir,
      stdio: "pipe",
    }
  );

  await waitForHttp(`http://127.0.0.1:${API_PORT}/api/health`);
  await waitForHttp(`http://127.0.0.1:${UI_PORT}`);
});

test.afterAll(async () => {
  killProcessTree(backendProc);
  killProcessTree(frontendProc);
  await new Promise((r) => setTimeout(r, 400));
  if (tempDir && fs.existsSync(tempDir)) {
    try {
      fs.rmSync(tempDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch {
      // Non-fatal temp cleanup on Windows file handles
    }
  }
});

test("Phase 1 E2E: import video, create project, trim & export 9:16 vertical clip, verify dashboard", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Studio Dashboard" })).toBeVisible();

  // Navigate to Media Library & import real local MP4
  await page.getByRole("button", { name: /Media Library/i }).click();
  await page.getByLabel("Local media file path").fill(sampleVideo);
  await page.getByRole("button", { name: "Import Path" }).click();

  await expect(page.getByText("e2e_source.mp4", { exact: true })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("1280x720")).toBeVisible();

  // Create clip project from imported asset
  await page.getByRole("button", { name: "New Clip Project" }).click();
  await expect(page.getByRole("heading", { name: "Project & Clip Studio" })).toBeVisible();

  // Define trim range and export vertical 9:16 clip
  await page.getByLabel("Clip title").fill("E2E Vertical Hook");
  await page.getByLabel("Start timestamp seconds").fill("0.5");
  await page.getByLabel("End timestamp seconds").fill("3.0");
  await page.getByRole("button", { name: "Export Vertical Clip" }).click();

  // Should transition to Render Queue and complete export
  await expect(page.getByRole("heading", { name: "Render Queue" })).toBeVisible();
  await expect(page.getByText("E2E Vertical Hook")).toBeVisible();
  await expect(page.getByText("completed", { exact: true })).toBeVisible({ timeout: 45_000 });
  await expect(page.getByRole("link", { name: /Download MP4/i })).toBeVisible();

  // Verify real persisted telemetry on Dashboard
  await page.getByRole("button", { name: /^Dashboard/i }).click();
  await expect(page.getByText(/Exported 'E2E Vertical Hook' \(9:16\)/i)).toBeVisible();
});
