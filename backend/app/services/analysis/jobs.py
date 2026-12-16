"""Analysis queue, suggestion persistence, nudge, and Accept."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import ensure_within_directory
from app.db.models import AnalysisJob, AnalysisSuggestion, Clip, MediaAsset, Project
from app.services.analysis import gemini_hook, ollama_hook
from app.services.analysis.candidates import (
    _energy_windows,
    build_suggestions,
    cull_overlapping_windows,
    nudge_range,
    pacing_band,
    seed_prompt_windows,
    word_windows,
)
from app.services.analysis.prompt_match import (
    blend_match,
    keyword_match,
    match_token_for_window,
    scale_weights_for_prompt,
)
from app.services.analysis.captions import build_tiktok_captions
from app.services.analysis.score import HOOK_SECONDS, mean_rms, renormalize_weights, score_window
from app.services.analysis.signals import collect_signals as collect_signal_bundle
from app.services.analysis.transcribe import transcribe_media as transcribe_file
from app.services.edl import ASPECT_RATIO_DIMENSIONS
from app.services.system import load_editing_profiles


def transcribe_media(path: Path, settings: Settings) -> tuple[list[dict[str, Any]], str]:
    return transcribe_file(path, settings)


def collect_signals(path: Path, settings: Settings) -> dict[str, Any]:
    return collect_signal_bundle(path, settings)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _profile(settings: Settings, profile_id: str) -> dict[str, Any]:
    for profile in load_editing_profiles(settings):
        if profile.get("id") == profile_id:
            return profile
    raise ValueError(f"Unknown editing profile: {profile_id}")


def _excerpt(words: list[dict[str, Any]], start: float, end: float) -> str:
    chosen = [
        str(word["text"]).strip()
        for word in words
        if str(word.get("text", "")).strip() and start - 0.01 <= float(word["start"]) < end
    ]
    return " ".join(chosen[:12])


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


class AnalysisQueue:
    def __init__(self, session_factory: sessionmaker[Session], settings: Settings) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._executor: ThreadPoolExecutor | None = None
        self._lock = threading.Lock()

    def start(self) -> None:
        self._settings.ensure_directories()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="clipforge-analysis")
        self.recover_interrupted_jobs()

    def shutdown(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def recover_interrupted_jobs(self) -> None:
        with self._session_factory() as db:
            running = list(db.scalars(select(AnalysisJob).where(AnalysisJob.status == "running")).all())
            for job in running:
                job.status = "failed"
                job.error_message = "Interrupted by restart."
                job.finished_at = _now()
            queued_ids = [
                job.id for job in db.scalars(select(AnalysisJob).where(AnalysisJob.status == "queued")).all()
            ]
            db.commit()
        for job_id in queued_ids:
            self._submit(job_id)

    def enqueue(
        self,
        db: Session,
        *,
        asset: MediaAsset,
        editing_profile: str,
        source_has_captions: bool = False,
        prompt: str | None = None,
    ) -> AnalysisJob:
        _profile(self._settings, editing_profile)
        if asset.media_type not in ("video", "reference"):
            raise ValueError("Find clips only runs on video files")
        job = AnalysisJob(
            asset_id=asset.id,
            editing_profile=editing_profile,
            status="queued",
            stage="queued",
            whisper_model="small",
            source_has_captions=source_has_captions,
            prompt=prompt,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        self._submit(job.id)
        return job

    def _submit(self, _job_id: str) -> None:
        if self._executor is not None:
            self._executor.submit(self._drain)
        else:
            self._drain()

    def _drain(self) -> None:
        if not self._lock.acquire(blocking=False):
            return
        try:
            while True:
                with self._session_factory() as db:
                    job_id = db.scalar(
                        select(AnalysisJob.id)
                        .where(AnalysisJob.status == "queued")
                        .order_by(AnalysisJob.created_at)
                    )
                if job_id is None:
                    break
                self._execute(job_id)
        finally:
            self._lock.release()
        with self._session_factory() as db:
            pending = db.scalar(select(AnalysisJob.id).where(AnalysisJob.status == "queued"))
        if pending:
            self._submit(pending)

    def _execute(self, job_id: str) -> None:
        with self._session_factory() as db:
            job = db.get(AnalysisJob, job_id)
            if job is None or job.status != "queued":
                return
            asset = db.get(MediaAsset, job.asset_id)
            if asset is None or not Path(asset.source_path).is_file():
                job.status = "failed"
                job.error_message = "Source media file missing on disk"
                job.finished_at = _now()
                db.commit()
                return
            source = Path(asset.source_path)
            job.status = "running"
            job.stage = "probe"
            job.progress_pct = 5
            job.started_at = _now()
            db.commit()
            profile_id = job.editing_profile

        try:
            signals = collect_signals(source, self._settings)
            with self._session_factory() as db:
                job = db.get(AnalysisJob, job_id)
                if job is None or job.status == "cancelled":
                    return
                job.stage = "transcribe"
                job.progress_pct = 40
                job.duration_seconds = float(signals["duration"])
                job.scenes_json = signals["scenes"]
                job.energy_json = signals["energy"]
                job.motion_json = signals["motion"]
                job.streams_json = signals["streams"]
                db.commit()
            words, device = transcribe_media(source, self._settings)
            profile = _profile(self._settings, profile_id)
            weights = renormalize_weights(profile.get("scoring_weights") or {})
            pacing = str(profile.get("pacing") or "measured")
            duration = float(signals["duration"])
            scenes = list(signals["scenes"])
            energy = list(signals["energy"])
            motion = list(signals["motion"])
            min_len, max_len = pacing_band(pacing)
            with self._session_factory() as db:
                job = db.get(AnalysisJob, job_id)
                if job is None or job.status == "cancelled":
                    return
                prompt = job.prompt
            windows = (
                word_windows(words, duration, min_len, max_len)
                if words
                else _energy_windows(duration, min_len, max_len, scenes)
            )
            if prompt and words:
                for seed in seed_prompt_windows(words, prompt, duration, min_len, max_len, list(windows)):
                    if seed not in windows:
                        windows.append(seed)
            pre_score_weights = scale_weights_for_prompt(weights) if prompt else weights
            energy_median = _median([float(sample["rms"]) for sample in energy])
            motion_median = _median([float(sample["rms"]) for sample in motion])
            pre_scored: list[tuple[tuple[float, float], float]] = []
            for start, end in windows:
                keyword_score: float | None = None
                if prompt:
                    keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
                result = score_window(
                    start=start,
                    end=end,
                    words=words,
                    scenes=scenes,
                    energy=energy,
                    energy_median=energy_median,
                    motion=motion,
                    motion_median=motion_median,
                    weights=pre_score_weights,
                    pull=None,
                    match=blend_match(keyword_score, None) if prompt and keyword_score is not None else None,
                )
                pre_scored.append(((round(start, 3), round(end, 3)), float(result["score"])))
            pre_scored.sort(key=lambda item: item[1], reverse=True)
            top_keys = cull_overlapping_windows([key for key, _ in pre_scored], limit=12)

            pulls: dict[tuple[float, float], float] = {}
            pull_from_gemini = False
            gemini_on = gemini_hook.gemini_allowed(self._settings)
            ollama_on = ollama_hook.ollama_reachable(self._settings)
            if gemini_on or ollama_on:
                with self._session_factory() as db:
                    job = db.get(AnalysisJob, job_id)
                    if job is None or job.status == "cancelled":
                        return
                    job.stage = "opening_pull"
                    job.progress_pct = 90
                    db.commit()
                for start, end in top_keys:
                    with self._session_factory() as db:
                        job = db.get(AnalysisJob, job_id)
                        if job is None or job.status == "cancelled":
                            return
                    opening_mean = mean_rms(energy, start, start + HOOK_SECONDS) or 0.0
                    body_mean = mean_rms(energy, start + HOOK_SECONDS, end) or 0.0
                    words_text = _excerpt(words, start, end)
                    duration_s = end - start
                    pull = None
                    if gemini_on:
                        pull = gemini_hook.score_opening_pull(
                            settings=self._settings,
                            words_text=words_text,
                            duration=duration_s,
                            opening_mean=opening_mean,
                            body_mean=body_mean,
                        )
                        if pull is not None:
                            pull_from_gemini = True
                    if pull is None and ollama_on:
                        pull = ollama_hook.score_opening_pull(
                            settings=self._settings,
                            words_text=words_text,
                            duration=duration_s,
                            opening_mean=opening_mean,
                            body_mean=body_mean,
                        )
                    if pull is not None:
                        pulls[(start, end)] = pull

            matches: dict[tuple[float, float], float] | None = None
            match_tokens: dict[tuple[float, float], str] | None = None
            semantics: dict[tuple[float, float], float | None] | None = None
            match_source = "none"
            if prompt:
                matches = {}
                match_tokens = {}
                semantics = {}
                gemini_on = gemini_hook.gemini_allowed(self._settings)
                ollama_on = ollama_hook.ollama_reachable(self._settings)
                match_from_gemini = False
                saw_semantic = False
                if gemini_on or ollama_on:
                    with self._session_factory() as db:
                        job = db.get(AnalysisJob, job_id)
                        if job is None or job.status == "cancelled":
                            return
                        job.stage = "prompt_match"
                        job.progress_pct = 95
                        db.commit()
                    for start, end in top_keys:
                        with self._session_factory() as db:
                            job = db.get(AnalysisJob, job_id)
                            if job is None or job.status == "cancelled":
                                return
                        key = (round(start, 3), round(end, 3))
                        keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
                        excerpt = _excerpt(words, start, end)
                        semantic = None
                        if gemini_on:
                            semantic = gemini_hook.score_prompt_match(
                                settings=self._settings,
                                prompt=prompt,
                                excerpt=excerpt,
                                start=start,
                                end=end,
                            )
                            if semantic is not None:
                                match_from_gemini = True
                        if semantic is None and ollama_on:
                            semantic = ollama_hook.score_prompt_match(
                                settings=self._settings,
                                prompt=prompt,
                                excerpt=excerpt,
                                start=start,
                                end=end,
                            )
                        if semantic is not None:
                            saw_semantic = True
                        semantics[key] = semantic
                        matches[key] = blend_match(keyword_score, semantic)
                        token = match_token_for_window(prompt=prompt, words=words, start=start, end=end)
                        if token:
                            match_tokens[key] = token
                else:
                    for start, end in top_keys:
                        key = (round(start, 3), round(end, 3))
                        keyword_score = keyword_match(prompt=prompt, words=words, start=start, end=end)
                        semantics[key] = None
                        matches[key] = blend_match(keyword_score, None)
                        token = match_token_for_window(prompt=prompt, words=words, start=start, end=end)
                        if token:
                            match_tokens[key] = token
                if match_from_gemini:
                    match_source = "gemini"
                elif saw_semantic:
                    match_source = "ollama"
                else:
                    match_source = "keywords"

            suggestions = build_suggestions(
                words=words,
                scenes=scenes,
                energy=energy,
                motion=motion,
                duration=duration,
                pacing=pacing,
                weights=weights,
                pulls=pulls or None,
                prompt=prompt,
                matches=matches,
                match_tokens=match_tokens,
                semantics=semantics,
            )
            if pull_from_gemini:
                hook_source = "gemini"
            elif pulls:
                hook_source = "ollama"
            else:
                hook_source = "signals"
            ollama_model = self._settings.ollama_model if hook_source == "ollama" else None
            with self._session_factory() as db:
                job = db.get(AnalysisJob, job_id)
                if job is None or job.status == "cancelled":
                    return
                job.words_json = words
                job.device = device
                job.stage = "score"
                job.progress_pct = 100
                job.status = "completed"
                job.finished_at = _now()
                job.hook_source = hook_source
                job.ollama_model = ollama_model
                job.match_source = match_source
                min_len, _max_len = pacing_band(pacing)
                if not suggestions and float(signals["duration"]) < min_len:
                    job.error_message = "Video is shorter than this profile's clip length."
                elif not suggestions and not words:
                    job.error_message = "No speech detected. Scores use audio energy and motion only."
                elif job.prompt and not suggestions and words:
                    job.error_message = "No clips matched that prompt."
                for rank, item in enumerate(suggestions, start=1):
                    db.add(
                        AnalysisSuggestion(
                            job_id=job.id,
                            asset_id=job.asset_id,
                            rank=rank,
                            start_time=item["start"],
                            end_time=item["end"],
                            score=item["score"],
                            reason=item["reason"],
                            excerpt=item["excerpt"],
                            components_json=item["components"],
                        )
                    )
                db.commit()
        except Exception as exc:
            with self._session_factory() as db:
                job = db.get(AnalysisJob, job_id)
                if job is None or job.status == "cancelled":
                    return
                job.status = "failed"
                job.error_message = str(exc)
                job.finished_at = _now()
                db.commit()

    def cancel(self, db: Session, job_id: str) -> AnalysisJob | None:
        job = db.get(AnalysisJob, job_id)
        if job is None:
            return None
        if job.status in ("queued", "running"):
            job.status = "cancelled"
            job.finished_at = _now()
            db.commit()
            db.refresh(job)
        return job


def _rescore_suggestion(suggestion: AnalysisSuggestion, job: AnalysisJob, profile: dict[str, Any]) -> None:
    weights = renormalize_weights(profile.get("scoring_weights") or {})
    words = list(job.words_json or [])
    energy = list(job.energy_json or [])
    motion = list(job.motion_json or [])
    match: float | None = None
    match_token: str | None = None
    keyword_score: float | None = None
    active_weights = weights
    if job.prompt:
        active_weights = scale_weights_for_prompt(weights)
        keyword_score = keyword_match(
            prompt=job.prompt, words=words, start=suggestion.start_time, end=suggestion.end_time
        )
        match = blend_match(keyword_score, None)
        match_token = match_token_for_window(
            prompt=job.prompt, words=words, start=suggestion.start_time, end=suggestion.end_time
        )
    result = score_window(
        start=suggestion.start_time,
        end=suggestion.end_time,
        words=words,
        scenes=[float(value) for value in (job.scenes_json or [])],
        energy=energy,
        energy_median=_median([float(sample["rms"]) for sample in energy]),
        motion=motion,
        motion_median=_median([float(sample["rms"]) for sample in motion]),
        weights=active_weights,
        pull=None,
        match=match,
        match_token=match_token,
    )
    components = dict(result["components"])
    if job.prompt:
        components["keyword_match"] = keyword_score
        components["semantic"] = None
    suggestion.score = result["score"]
    suggestion.reason = result["reason"]
    suggestion.excerpt = _excerpt(words, suggestion.start_time, suggestion.end_time)
    suggestion.components_json = components


def nudge_suggestion(db: Session, suggestion_id: str, edge: str, settings: Settings) -> tuple[AnalysisSuggestion, str | None]:
    suggestion = db.get(AnalysisSuggestion, suggestion_id)
    if suggestion is None:
        raise LookupError("Suggestion not found")
    job = db.get(AnalysisJob, suggestion.job_id)
    if job is None:
        raise LookupError("Analysis job not found")
    profile = _profile(settings, job.editing_profile)
    min_len, max_len = pacing_band(str(profile.get("pacing") or "measured"))
    moved, message = nudge_range(
        start=suggestion.start_time,
        end=suggestion.end_time,
        edge=edge,
        words=list(job.words_json or []),
        scenes=[float(value) for value in (job.scenes_json or [])],
        min_len=min_len,
        max_len=max_len,
        duration=float(job.duration_seconds or 0),
    )
    if moved is None:
        return suggestion, message
    suggestion.start_time, suggestion.end_time = moved
    _rescore_suggestion(suggestion, job, profile)
    siblings = list(
        db.scalars(select(AnalysisSuggestion).where(AnalysisSuggestion.job_id == job.id)).all()
    )
    siblings.sort(key=lambda item: item.score, reverse=True)
    for rank, item in enumerate(siblings, start=1):
        item.rank = rank
    db.commit()
    db.refresh(suggestion)
    return suggestion, None


def accept_suggestion(
    db: Session,
    suggestion_id: str,
    settings: Settings,
    *,
    reframe_queue: Any | None = None,
) -> tuple[Project, Clip]:
    suggestion = db.get(AnalysisSuggestion, suggestion_id)
    if suggestion is None:
        raise LookupError("Suggestion not found")
    job = db.get(AnalysisJob, suggestion.job_id)
    asset = db.get(MediaAsset, suggestion.asset_id) if suggestion else None
    if job is None or asset is None:
        raise LookupError("Analysis source not found")
    profile = _profile(settings, job.editing_profile)
    project = db.scalar(
        select(Project)
        .where(Project.source_asset_id == asset.id, Project.editing_profile == job.editing_profile)
        .order_by(Project.updated_at.desc())
    )
    if project is None:
        stem = Path(asset.filename).stem or "Video"
        project = Project(
            name=f"{stem} Clips"[:200],
            editing_profile=job.editing_profile,
            target_platform="tiktok",
            source_asset_id=asset.id,
        )
        db.add(project)
        db.flush()

    aspect = str(profile.get("default_aspect_ratio") or "9:16")
    reframe = str(profile.get("default_reframe_mode") or "center_crop")
    title_words = [part for part in (suggestion.excerpt or "").split() if part]
    title = " ".join(title_words[:6]) if title_words else f"Suggestion {suggestion.rank}"
    width, height = ASPECT_RATIO_DIMENSIONS.get(aspect, (1080, 1920))
    captions = build_tiktok_captions(
        words=list(job.words_json or []),
        clip_start=suggestion.start_time,
        clip_end=suggestion.end_time,
        width=width,
        height=height,
        streams=list(job.streams_json or []),
        source_path=Path(asset.source_path),
        burned_in_captions=bool(job.source_has_captions),
    )
    clip = Clip(
        project_id=project.id,
        source_asset_id=asset.id,
        title=title[:200],
        start_time=suggestion.start_time,
        end_time=suggestion.end_time,
        aspect_ratio=aspect,
        reframe_mode=reframe,
        status="draft",
        ai_score=suggestion.score,
        selection_rationale=suggestion.reason,
    )
    if captions is not None:
        settings.ensure_directories()
        db.add(clip)
        db.flush()
        ass_path = ensure_within_directory(settings.captions_dir, settings.captions_dir / f"{clip.id}.ass")
        ass_path.write_text(captions["ass"], encoding="utf-8")
        clip.caption_ass_path = str(ass_path)
        clip.caption_cues_json = {"generated": True, "lines": captions["preview_lines"]}
    else:
        db.add(clip)
    suggestion.accepted_clip_id = clip.id
    db.commit()
    db.refresh(project)
    db.refresh(clip)
    if reframe_queue is not None and clip.reframe_mode == "follow_subject":
        reframe_queue.enqueue(db, clip.id)
    return project, clip
