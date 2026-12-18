from __future__ import annotations

import json
import sqlite3
from typing import Any

from clipforge.analysis.pipeline import get_analysis_run, list_feature_windows, list_transcript_segments
from clipforge.editing.captions import cues_from_transcript
from clipforge.editing.select import build_candidates, plan_draft
from clipforge.config import EngineSettings
from clipforge.entitlement import require_draft_preset
from clipforge.projects import (
    ProjectError,
    cas_job_status,
    commit_edl,
    create_job,
    get_asset_for_project,
    get_edl,
    get_project,
)


PRESETS = {
    "balanced": {"min_ms": 600_000, "max_ms": 1_500_000, "preferred_ms": 900_000},
    # Short targets for synthetic fixtures / tests
    "balanced_short": {"min_ms": 1_000, "max_ms": 10_000, "preferred_ms": 4_000},
    # Premium (entitlement-gated): longer YouTube-oriented and denser highlight budgets
    "youtube_long": {"min_ms": 900_000, "max_ms": 2_400_000, "preferred_ms": 1_500_000},
    "highlight_dense": {"min_ms": 180_000, "max_ms": 600_000, "preferred_ms": 360_000},
}


def create_draft(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    run_id: str,
    preset: str = "balanced",
    target_min_ms: int | None = None,
    target_max_ms: int | None = None,
    settings: EngineSettings | None = None,
) -> dict[str, Any]:
    get_project(conn, project_id)
    require_draft_preset(settings or EngineSettings.load(), preset)
    asset = get_asset_for_project(conn, project_id)
    if asset is None:
        raise ProjectError("Import an asset before drafting.")
    run = get_analysis_run(conn, run_id)
    if run["status"] != "complete":
        raise ProjectError("Analysis run is not complete.")
    if run["asset_id"] != asset["id"]:
        raise ProjectError("Analysis run does not belong to this project's asset.")
    if run["source_fingerprint"] != asset["fingerprint"]:
        raise ProjectError("Analysis run fingerprint is stale.")

    if preset not in PRESETS:
        raise ProjectError(f"Unknown draft preset: {preset}")
    bounds = PRESETS[preset]
    min_ms = target_min_ms if target_min_ms is not None else bounds["min_ms"]
    max_ms = target_max_ms if target_max_ms is not None else bounds["max_ms"]
    preferred = bounds["preferred_ms"]
    if min_ms <= 0 or max_ms < min_ms:
        raise ProjectError("Invalid target duration range.")

    # Keep locked clips from active revision if present.
    locks: list[dict[str, Any]] = []
    project = get_project(conn, project_id)
    if project["active_revision"]:
        current = get_edl(conn, project_id, int(project["active_revision"]))
        locks = [c for c in current["clips"] if c.get("locked")]

    windows = list_feature_windows(conn, run_id)
    transcript = list_transcript_segments(conn, run_id)
    candidates = build_candidates(windows, source_duration_ms=int(asset["duration_ms"]))
    clips, warning = plan_draft(
        candidates,
        target_min_ms=min_ms,
        target_max_ms=max_ms,
        preferred_ms=preferred,
        locks=locks,
    )
    if not clips:
        raise ProjectError(
            "No reliable highlights detected. Commit a manual EDL or adjust analysis."
        )

    captions = {
        "mode": "sidecar",
        "language": "en",
        "cues": cues_from_transcript(transcript),
    }
    edl = {
        "schemaVersion": 1,
        "projectId": project_id,
        "assetId": asset["id"],
        "sourceFingerprint": asset["fingerprint"],
        "analysisRunId": run_id,
        "targetDurationMs": {"min": min_ms, "max": max_ms},
        "preset": preset,
        "clips": clips,
        "captions": captions,
        "output": {"width": 1920, "height": 1080, "fps": 30},
    }

    job_id = create_job(
        conn,
        project_id=project_id,
        job_type="draft",
        input_obj={"runId": run_id, "preset": preset, "targetMinMs": min_ms, "targetMaxMs": max_ms},
    )
    cas_job_status(conn, job_id, ("queued",), "running", phase="select", progress=0.5)
    revision = commit_edl(conn, project_id, edl, reason=f"draft:{preset}")
    cas_job_status(
        conn,
        job_id,
        ("running",),
        "succeeded",
        phase="done",
        progress=1.0,
        result={"revision": revision, "clipCount": len(clips), "warning": warning},
    )
    return {
        "jobId": job_id,
        "revision": revision,
        "clipCount": len(clips),
        "warning": warning,
        "edl": edl,
    }
