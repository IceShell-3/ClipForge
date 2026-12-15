"""Background queue for follow_subject track generation."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import SecurityValidationError, ensure_within_directory
from app.db.models import Clip, MediaAsset
from app.services.ffmpeg import get_ffmpeg_info
from app.services.reframe.track import build_track_for_clip

_INTERRUPT_MSG = "Interrupted by restart."


class ReframeQueue:
    def __init__(self, session_factory: sessionmaker[Session], settings: Settings) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._executor: ThreadPoolExecutor | None = None
        self._lock = threading.Lock()
        self._cancelled_clip_ids: set[str] = set()

    def start(self) -> None:
        self._settings.ensure_directories()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="clipforge-reframe")
        self.recover_interrupted()

    def shutdown(self) -> None:
        if self._executor is not None:
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def recover_interrupted(self) -> None:
        queued_ids: list[str] = []
        with self._session_factory() as db:
            running = list(
                db.scalars(select(Clip).where(Clip.reframe_track_status == "running")).all()
            )
            for clip in running:
                clip.reframe_track_status = "failed"
            queued_ids = [
                clip.id
                for clip in db.scalars(
                    select(Clip).where(Clip.reframe_track_status == "queued")
                ).all()
            ]
            db.commit()
        for clip_id in queued_ids:
            self._submit(clip_id)

    def enqueue(self, db: Session, clip_id: str) -> None:
        clip = db.get(Clip, clip_id)
        if clip is None or clip.reframe_mode != "follow_subject":
            return
        self._cancelled_clip_ids.discard(clip_id)
        clip.reframe_track_status = "queued"
        clip.reframe_track_path = None
        db.commit()
        self._submit(clip_id)

    def cancel_for_clip(self, db: Session, clip_id: str) -> None:
        self._cancelled_clip_ids.add(clip_id)
        clip = db.get(Clip, clip_id)
        if clip is None:
            return
        track_path = clip.reframe_track_path
        clip.reframe_track_status = "none"
        clip.reframe_track_path = None
        db.commit()
        self._unlink_track_files(clip_id, track_path)

    def _unlink_track_files(self, clip_id: str, stored_path: str | None) -> None:
        base = self._settings.reframe_dir
        candidates: list[Path] = []
        if stored_path:
            candidates.append(Path(stored_path))
        default = base / f"{clip_id}.json"
        if default not in candidates:
            candidates.append(default)
        for raw in candidates:
            try:
                safe = ensure_within_directory(base, raw)
            except SecurityValidationError:
                continue
            safe.unlink(missing_ok=True)

    def _reset_cancelled_clip(self, db: Session, clip: Clip) -> str | None:
        track_path = clip.reframe_track_path
        clip.reframe_track_status = "none"
        clip.reframe_track_path = None
        db.commit()
        return track_path

    def _submit(self, clip_id: str) -> None:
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
                    clip_id = db.scalar(
                        select(Clip.id)
                        .where(Clip.reframe_track_status == "queued")
                        .order_by(Clip.updated_at)
                    )
                if clip_id is None:
                    break
                self._execute(clip_id)
        finally:
            self._lock.release()
        with self._session_factory() as db:
            pending = db.scalar(select(Clip.id).where(Clip.reframe_track_status == "queued"))
        if pending:
            self._submit(pending)

    def _execute(self, clip_id: str) -> None:
        if clip_id in self._cancelled_clip_ids:
            with self._session_factory() as db:
                clip = db.get(Clip, clip_id)
                if clip is not None:
                    track_path = self._reset_cancelled_clip(db, clip)
                    self._unlink_track_files(clip_id, track_path)
            return

        with self._session_factory() as db:
            clip = db.get(Clip, clip_id)
            if clip is None or clip.reframe_track_status != "queued":
                return
            if clip.reframe_mode != "follow_subject":
                clip.reframe_track_status = "none"
                db.commit()
                return
            asset = db.get(MediaAsset, clip.source_asset_id)
            if asset is None or not Path(asset.source_path).is_file():
                clip.reframe_track_status = "failed"
                db.commit()
                return
            clip.reframe_track_status = "running"
            db.commit()

        ffmpeg = get_ffmpeg_info()
        if not ffmpeg.available or not ffmpeg.path:
            with self._session_factory() as db:
                clip = db.get(Clip, clip_id)
                if clip is not None and clip.reframe_track_status == "running":
                    clip.reframe_track_status = "failed"
                    db.commit()
            return

        try:
            with self._session_factory() as db:
                clip = db.get(Clip, clip_id)
                asset = db.get(MediaAsset, clip.source_asset_id) if clip else None
                if (
                    clip is None
                    or asset is None
                    or clip_id in self._cancelled_clip_ids
                    or clip.reframe_track_status != "running"
                ):
                    return
            track_path, ok = build_track_for_clip(
                clip=clip,
                asset=asset,
                settings=self._settings,
                ffmpeg_path=ffmpeg.path,
            )
            with self._session_factory() as db:
                clip = db.get(Clip, clip_id)
                if clip is None or clip_id in self._cancelled_clip_ids:
                    if clip is not None:
                        track_path = self._reset_cancelled_clip(db, clip)
                        self._unlink_track_files(clip_id, track_path)
                    return
                if clip.reframe_track_status != "running":
                    return
                clip.reframe_track_path = str(track_path)
                clip.reframe_track_status = "ready" if ok else "failed"
                db.commit()
        except Exception:
            with self._session_factory() as db:
                clip = db.get(Clip, clip_id)
                if clip is not None and clip.reframe_track_status == "running":
                    clip.reframe_track_status = "failed"
                    db.commit()