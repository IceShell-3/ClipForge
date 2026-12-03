# ClipForge AI — Security & Privacy Policy

## 1. Threat Model & Core Safeguards

ClipForge AI processes untrusted local media files, external campaign documents (Phase 4), and optional third-party AI APIs on a user's Windows workstation. The following controls are enforced from Phase 1 onward:

### 1.1 Command Injection Prevention
- Every external binary invocation (`ffmpeg`, `ffprobe`, `nvidia-smi`) MUST use argument lists (`subprocess.run([...], shell=False)` or `asyncio.create_subprocess_exec(*argv)`).
- Never concatenate user filenames, clip titles, or timestamps into shell command strings.
- Validate all numeric parameters (timestamps, dimensions, bitrates) via Pydantic models before constructing FFmpeg filter graphs.

### 1.2 Filesystem Access & Path Traversal Controls
- Original user media is accessed **read-only**; ClipForge never modifies or deletes user source files when removing an asset from the library.
- All generated outputs (thumbnails, EDLs, renders, logs) are confined inside `CLIPFORGE_DATA_DIR` using canonical `Path.resolve()` containment checks (`is_relative_to`) to prevent path traversal (`..`).
- Media import validates file existence, regular-file status (rejecting directories/devices), allowed extensions, and MIME/FFprobe signatures.
- Project and data deletion controls explicitly delete ClipForge-managed metadata and derived files while preserving original source media unless the user explicitly manages files themselves.

### 1.3 Electron Desktop Security
- `BrowserWindow` webPreferences strictly enforce:
  - `contextIsolation: true`
  - `nodeIntegration: false`
  - `sandbox: true`
  - `webSecurity: true`
- The `preload.ts` script exposes only a narrow, typed `window.clipforge` API via `contextBridge.exposeInMainWorld`—never raw `ipcRenderer` or Node globals.
- All IPC handlers validate payload types and reject arbitrary shell execution or unrestricted filesystem writes.
- External navigation and `window.open` to untrusted origins are blocked in `main.ts`.
- Local FastAPI backend binds strictly to `127.0.0.1` (loopback only), never `0.0.0.0`, during local desktop operation.

### 1.4 Secrets & Privacy
- API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`) are never committed to Git (`.env` is gitignored; `.env.example` contains placeholders only).
- In desktop production builds (Phase 6), secrets will use Windows Credential Manager / Electron `safeStorage`.
- **Local-by-default privacy**: No telemetry, analytics beacons, or media uploads occur automatically.
- **Explicit external AI consent**: External AI providers (OpenAI/Anthropic) are disabled unless `CLIPFORGE_EXTERNAL_AI_CONSENT=true` is explicitly enabled by the user.
- **DRM & Access Compliance**: ClipForge does not include DRM bypass, credential scraping, or anti-bot circumvention for restricted platforms.

## 2. Security Verification Checklist

- [x] `.gitignore` excludes `.env`, key files, SQLite databases, and media files.
- [x] All FFmpeg/FFprobe calls use `shell=False` argument arrays (verified by unit tests & static review).
- [x] Path containment helper tested against `../` traversal payloads.
- [x] Media import rejects unsupported extensions and non-existent/directory paths.
- [x] Electron `BrowserWindow` enforces `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`.
- [x] Local API binds only to `127.0.0.1` with explicit CORS origins.
- [ ] Dependency vulnerability & license audit completed (Phase 6).
