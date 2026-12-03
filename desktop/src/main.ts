import { app, BrowserWindow, dialog, ipcMain, shell } from "electron";
import { ChildProcess, spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const BACKEND_HOST = "127.0.0.1";
const BACKEND_PORT = Number(process.env.CLIPFORGE_API_PORT || "8765");
const BACKEND_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}`;
const DEV_UI_URL = process.env.CLIPFORGE_DEV_UI_URL || "";

let mainWindow: BrowserWindow | null = null;
let backendProcess: ChildProcess | null = null;

function getRepoRoot(): string {
  return path.resolve(__dirname, "..", "..");
}

function checkBackendHealth(): Promise<boolean> {
  return new Promise((resolve) => {
    const req = http.get(`${BACKEND_URL}/api/health`, { timeout: 1500 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForBackend(timeoutMs = 20000): Promise<boolean> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await checkBackendHealth()) return true;
    await new Promise((r) => setTimeout(r, 350));
  }
  return false;
}

async function ensureBackendStarted(): Promise<void> {
  if (await checkBackendHealth()) {
    return;
  }
  const repoRoot = getRepoRoot();
  const backendDir = path.join(repoRoot, "backend");
  const venvPython = path.join(backendDir, ".venv", "Scripts", "python.exe");
  const pythonCmd = fs.existsSync(venvPython) ? venvPython : "python";

  backendProcess = spawn(
    pythonCmd,
    [
      "-m",
      "uvicorn",
      "app.main:app",
      "--host",
      BACKEND_HOST,
      "--port",
      String(BACKEND_PORT),
    ],
    {
      cwd: backendDir,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    }
  );

  const stderrLines: string[] = [];
  backendProcess.stderr?.on("data", (chunk: Buffer) => {
    const text = chunk.toString("utf-8");
    stderrLines.push(text);
    process.stderr.write(`[clipforge-api] ${text}`);
  });

  backendProcess.on("exit", () => {
    backendProcess = null;
  });

  const ready = await waitForBackend(25000);
  if (!ready) {
    const tail = stderrLines.join("").slice(-600) || "No stderr output captured.";
    dialog.showErrorBox(
      "ClipForge AI Backend Failed to Start",
      `Could not connect to local API at ${BACKEND_URL}/api/health.\n\nDetails:\n${tail}`
    );
  }
}

function stopBackend(): void {
  if (backendProcess && !backendProcess.killed) {
    try {
      backendProcess.kill();
    } catch {
      // Ignore shutdown error
    }
    backendProcess = null;
  }
}

function registerIpcHandlers(): void {
  ipcMain.handle("clipforge:get-backend-url", () => BACKEND_URL);
  ipcMain.handle("clipforge:get-app-version", () => app.getVersion());

  ipcMain.handle("clipforge:select-media-files", async () => {
    const result = await dialog.showOpenDialog({
      title: "Select Local Media Files",
      properties: ["openFile", "multiSelections"],
      filters: [
        {
          name: "Supported Media",
          extensions: [
            "mp4",
            "mov",
            "mkv",
            "avi",
            "webm",
            "m4v",
            "mp3",
            "wav",
            "aac",
            "m4a",
            "flac",
            "png",
            "jpg",
            "jpeg",
            "webp",
            "srt",
            "vtt",
            "ass",
          ],
        },
      ],
    });
    if (result.canceled) return [];
    return result.filePaths;
  });

  ipcMain.handle("clipforge:reveal-in-explorer", (_event, rawPath: unknown) => {
    if (typeof rawPath !== "string" || !rawPath.trim() || rawPath.includes("\0")) {
      return false;
    }
    const resolved = path.resolve(rawPath);
    if (!fs.existsSync(resolved)) {
      return false;
    }
    shell.showItemInFolder(resolved);
    return true;
  });
}

function createMainWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1080,
    minHeight: 720,
    backgroundColor: "#0f1117",
    title: "ClipForge AI — Local Clipping Studio",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
    },
  });

  // Security: prevent renderer from opening arbitrary external windows or navigating away
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  mainWindow.webContents.on("will-navigate", (event, url) => {
    const allowed =
      url.startsWith("file://") ||
      url.startsWith("http://127.0.0.1:") ||
      url.startsWith("http://localhost:");
    if (!allowed) {
      event.preventDefault();
    }
  });

  if (DEV_UI_URL) {
    mainWindow.loadURL(DEV_UI_URL);
  } else {
    // Load built frontend from the local loopback FastAPI server (same-origin, zero file:// CORS issues)
    mainWindow.loadURL(BACKEND_URL);
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(async () => {
  registerIpcHandlers();
  await ensureBackendStarted();
  createMainWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createMainWindow();
    }
  });
});

app.on("window-all-closed", () => {
  stopBackend();
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  stopBackend();
});
