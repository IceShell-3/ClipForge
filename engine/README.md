# ClipForge engine

Local Python media engine for the master-plan architecture (`docs/MASTER_PLAN.md`).

Phase 0 provides capability detection (`doctor`), a synthetic fixture generator, and a CLI entrypoint. Analysis, draft planning, and render pipelines arrive in later phases.

```powershell
# From repository root after .\tools\bootstrap.ps1
.\engine\.venv\Scripts\python.exe -m clipforge --help
.\engine\.venv\Scripts\python.exe -m clipforge doctor
.\engine\.venv\Scripts\python.exe -m pytest
```

This package does not depend on the legacy FastAPI `backend/` app.
