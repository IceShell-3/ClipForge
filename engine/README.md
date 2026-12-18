# ClipForge engine

Local Python media engine for the master-plan architecture (`docs/MASTER_PLAN.md`).

Phase 0: `doctor`, synthetic fixtures.  
Phase 1: SQLite workspace, local MP4/MKV import (read-only), EDL v1 commit, deterministic render.

```powershell
# From repository root after .\tools\bootstrap.ps1
.\engine\.venv\Scripts\python.exe -m clipforge --help
.\engine\.venv\Scripts\python.exe -m clipforge doctor
.\engine\.venv\Scripts\python.exe -m clipforge workspace init
.\engine\.venv\Scripts\python.exe -m clipforge project create --name Demo
.\engine\.venv\Scripts\python.exe -m clipforge asset import --project-id <id> --path C:\path\video.mp4
.\engine\.venv\Scripts\python.exe -m clipforge edl commit --project-id <id> --edl .\manual.json
.\engine\.venv\Scripts\python.exe -m clipforge render --project-id <id> --revision 1 --preset 1080p30 --output .\out.mp4
.\engine\.venv\Scripts\python.exe -m pytest
```

Environment: `CLIPFORGE_WORKSPACE` (default `engine/.cache/workspace`), `CLIPFORGE_FFMPEG_PATH`, `CLIPFORGE_FFPROBE_PATH`.

This package does not depend on the legacy FastAPI `backend/` app.

## Codec / format gaps (Phase 1)

- Inputs: local `.mp4` / `.mkv` only. No HTTP(S) URLs. HEVC/VP9/HDR not validated as supported.
- Output preset: `1080p30` (scale+pad, yuv420p). Encoder preference: NVENC → AMF → QSV → libx264.
- No-audio sources export video-only (`-an`).
- VFR timing is probed via FFprobe; dedicated VFR sync fixtures are not in the automated suite yet (NOT VERIFIED).
- Captions are stored on EDL only; burn-in/sidecar export is Phase 3.
