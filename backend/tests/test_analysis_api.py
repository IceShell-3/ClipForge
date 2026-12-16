import time
from pathlib import Path

from app.services.ffmpeg import get_ffmpeg_info, run_safe_subprocess
from app.services.reframe.track import SAMPLE_FPS, write_track_file
from app.services.system import load_editing_profiles


def _sample_video(tmp_path: Path) -> Path:
    ffmpeg = get_ffmpeg_info()
    assert ffmpeg.available and ffmpeg.path
    out = tmp_path / "talk.mp4"
    proc = run_safe_subprocess(
        [
            ffmpeg.path,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1280x720:rate=30:duration=6",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=6",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(out),
        ],
        timeout_seconds=30.0,
    )
    assert proc.returncode == 0
    return out


def test_burned_in_captions_flag_skips_tiktok_captions(client, tmp_path: Path, monkeypatch):
    video = _sample_video(tmp_path)
    imported = client.post("/api/media/import", json={"path": str(video)})
    assert imported.status_code == 200, imported.text
    asset_id = imported.json()["asset"]["id"]

    words = [{"text": "ship", "start": round(i * 0.4, 3), "end": round(i * 0.4 + 0.3, 3)} for i in range(60)]

    monkeypatch.setattr("app.services.analysis.jobs.transcribe_media", lambda _p, _s: (words, "cpu"))
    monkeypatch.setattr(
        "app.services.analysis.jobs.collect_signals",
        lambda _p, _s: {
            "duration": 30.0,
            "scenes": [0.2],
            "energy": [{"t": i * 0.5, "rms": 0.5} for i in range(60)],
            "motion": [{"t": float(i), "rms": 0.2} for i in range(30)],
            "streams": [{"codec_type": "video"}, {"codec_type": "audio"}],
        },
    )

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "source_has_captions": True},
    )
    assert created.status_code == 200, created.text
    job = created.json()
    assert job["source_has_captions"] is True
    for _ in range(100):
        if job["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)
        job = client.get(f"/api/analysis/{job['id']}").json()
    assert job["status"] == "completed", job

    accepted = client.post(f"/api/analysis/suggestions/{job['suggestions'][0]['id']}/accept")
    assert accepted.status_code == 200, accepted.text
    clip = accepted.json()["clip"]
    assert clip["caption_cues"] is None
    assert clip["caption_ass_path"] is None
    assert job["suggestions"][0]["caption_lines"] == []


def test_accept_adds_tiktok_captions_when_the_source_has_none(client, tmp_path: Path, monkeypatch):
    video = _sample_video(tmp_path)
    imported = client.post("/api/media/import", json={"path": str(video)})
    assert imported.status_code == 200, imported.text
    asset_id = imported.json()["asset"]["id"]

    words = []
    t = 0.0
    for i in range(60):
        words.append({"text": "ship" if i % 7 else "The", "start": round(t, 3), "end": round(t + 0.3, 3)})
        t += 0.4

    def fake_transcribe(_path, _settings):
        return words, "cpu"

    def fake_signals(_path, _settings):
        return {
            "duration": 30.0,
            "scenes": [0.2],
            "energy": [{"t": i * 0.5, "rms": 0.5} for i in range(60)],
            "motion": [{"t": float(i), "rms": 0.2} for i in range(30)],
            "streams": [{"codec_type": "video"}, {"codec_type": "audio"}],
        }

    monkeypatch.setattr("app.services.analysis.jobs.transcribe_media", fake_transcribe)
    monkeypatch.setattr("app.services.analysis.jobs.collect_signals", fake_signals)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = created.json()
    for _ in range(50):
        if job["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.05)
        fetched = client.get(f"/api/analysis/{job['id']}")
        assert fetched.status_code == 200, fetched.text
        job = fetched.json()
    assert job["status"] == "completed", job
    assert job["device"] == "cpu"
    assert job["suggestions"]
    suggestion_id = job["suggestions"][0]["id"]

    accepted = client.post(f"/api/analysis/suggestions/{suggestion_id}/accept")
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["project_id"]
    assert body["clip"]["ai_score"] is not None
    assert body["clip"]["caption_cues"]
    assert body["clip"]["caption_cues"]["generated"] is True
    assert "TikTok" in Path(body["clip"]["caption_ass_path"]).read_text(encoding="utf-8")

    renders = client.get("/api/renders")
    assert renders.status_code == 200
    assert renders.json() == []


def _poll_analysis_job(client, job_id: str, *, attempts: int = 100) -> dict:
    job = client.get(f"/api/analysis/{job_id}").json()
    for _ in range(attempts):
        if job["status"] in ("completed", "failed", "cancelled"):
            return job
        time.sleep(0.05)
        job = client.get(f"/api/analysis/{job_id}").json()
    return job


def _analysis_fixture(client, tmp_path: Path, monkeypatch) -> str:
    video = _sample_video(tmp_path)
    imported = client.post("/api/media/import", json={"path": str(video)})
    assert imported.status_code == 200, imported.text
    asset_id = imported.json()["asset"]["id"]

    words = [{"text": "ship", "start": round(i * 0.4, 3), "end": round(i * 0.4 + 0.3, 3)} for i in range(60)]
    monkeypatch.setattr("app.services.analysis.jobs.transcribe_media", lambda _p, _s: (words, "cpu"))
    monkeypatch.setattr(
        "app.services.analysis.jobs.collect_signals",
        lambda _p, _s: {
            "duration": 30.0,
            "scenes": [0.2],
            "energy": [{"t": i * 0.5, "rms": 0.5} for i in range(60)],
            "motion": [{"t": float(i), "rms": 0.2} for i in range(30)],
            "streams": [{"codec_type": "video"}, {"codec_type": "audio"}],
        },
    )
    return asset_id


def test_accept_follow_subject_profile_enqueues(client, tmp_path: Path, monkeypatch):
    def _build(*, clip, asset, settings, ffmpeg_path: str):
        del asset, ffmpeg_path
        points = [{"t": i / SAMPLE_FPS, "cx": 0.5, "cy": 0.5, "source": "face"} for i in range(4)]
        path = settings.reframe_dir / f"{clip.id}.json"
        write_track_file(
            path,
            clip_id=clip.id,
            src_w=160,
            src_h=90,
            sample_fps=SAMPLE_FPS,
            points=points,
        )
        return path, True

    monkeypatch.setattr("app.services.reframe.queue.build_track_for_clip", _build)

    def _profiles(settings):
        return [
            {**p, "default_reframe_mode": "follow_subject"} if p.get("id") == "gaming" else p
            for p in load_editing_profiles(settings)
        ]

    monkeypatch.setattr("app.services.analysis.jobs.load_editing_profiles", _profiles)

    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job

    accepted = client.post(f"/api/analysis/suggestions/{job['suggestions'][0]['id']}/accept")
    assert accepted.status_code == 200, accepted.text
    clip = accepted.json()["clip"]
    assert clip["reframe_mode"] == "follow_subject"
    assert clip["reframe_track_status"] in ("queued", "running", "ready")


def test_completed_job_records_signals_hook_source_when_ollama_down(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: False)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "signals"
    assert job["ollama_model"] is None


def test_completed_job_records_ollama_when_pulls_return(client, tmp_path: Path, monkeypatch):
    from app.core.config import get_settings

    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: False)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr(
        "app.services.analysis.ollama_hook.score_opening_pull",
        lambda **kwargs: 0.9,
    )

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "ollama"
    assert job["ollama_model"] == get_settings().ollama_model
    assert job["suggestions"]
    assert job["suggestions"][0]["components"].get("pull") == 0.9


def test_gemini_pull_sets_hook_source(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_opening_pull", lambda **kwargs: 0.77)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr(
        "app.services.analysis.ollama_hook.score_opening_pull",
        lambda **kwargs: (_ for _ in ()).throw(AssertionError("ollama used")),
    )

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "gemini"
    assert job["suggestions"][0]["components"].get("pull") == 0.77


def test_gemini_miss_falls_back_to_ollama(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_opening_pull", lambda **kwargs: None)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.ollama_hook.score_opening_pull", lambda **kwargs: 0.4)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "ollama"
    assert job["suggestions"][0]["components"].get("pull") == 0.4


def test_prompt_match_records_gemini(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.gemini_hook.gemini_allowed", lambda settings: True)
    monkeypatch.setattr("app.services.analysis.gemini_hook.score_prompt_match", lambda **kwargs: 0.66)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "prompt": "dunks"},
    )
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["match_source"] == "gemini"


def test_nudge_clears_pull_and_skips_ollama(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)

    pull_calls = {"nudge": 0}

    def counting_score(**kwargs):
        pull_calls["nudge"] += 1
        return 0.9

    monkeypatch.setattr("app.services.analysis.ollama_hook.score_opening_pull", counting_score)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["suggestions"][0]["components"].get("pull") == 0.9

    pull_calls["nudge"] = 0
    suggestion_id = job["suggestions"][0]["id"]
    nudged = client.post(f"/api/analysis/suggestions/{suggestion_id}/nudge", json={"edge": "end"})
    assert nudged.status_code == 200, nudged.text
    body = nudged.json()
    nudged_suggestion = next(s for s in body["suggestions"] if s["id"] == suggestion_id)
    assert nudged_suggestion["components"].get("pull") is None
    assert pull_calls["nudge"] == 0


def test_analysis_stores_prompt_and_keywords_match_source(client, tmp_path: Path, monkeypatch):
    video = _sample_video(tmp_path)
    imported = client.post("/api/media/import", json={"path": str(video)})
    assert imported.status_code == 200, imported.text
    asset_id = imported.json()["asset"]["id"]

    words = []
    t = 0.0
    for i in range(60):
        words.append({"text": "dunks" if i % 5 == 0 else "play", "start": round(t, 3), "end": round(t + 0.3, 3)})
        t += 0.4

    monkeypatch.setattr("app.services.analysis.jobs.transcribe_media", lambda _p, _s: (words, "cpu"))
    monkeypatch.setattr(
        "app.services.analysis.jobs.collect_signals",
        lambda _p, _s: {
            "duration": 30.0,
            "scenes": [0.2],
            "energy": [{"t": i * 0.5, "rms": 0.5} for i in range(60)],
            "motion": [{"t": float(i), "rms": 0.2} for i in range(30)],
            "streams": [{"codec_type": "video"}, {"codec_type": "audio"}],
        },
    )
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "prompt": "dunks"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["prompt"] == "dunks"
    assert job["match_source"] == "keywords"
    assert job["suggestions"]


def test_overlong_prompt_returns_400(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "prompt": "x" * 201},
    )
    assert created.status_code == 400, created.text


def test_no_match_sets_banner_message(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: False)

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming", "prompt": "xyzzyimpossible"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["suggestions"] == []
    assert job["error_message"] == "No clips matched that prompt."


def test_completed_job_signals_when_ollama_returns_no_pulls(client, tmp_path: Path, monkeypatch):
    asset_id = _analysis_fixture(client, tmp_path, monkeypatch)
    monkeypatch.setattr("app.services.analysis.ollama_hook.ollama_reachable", lambda settings: True)
    monkeypatch.setattr(
        "app.services.analysis.ollama_hook.score_opening_pull",
        lambda **kwargs: None,
    )

    created = client.post(
        "/api/analysis",
        json={"media_asset_id": asset_id, "editing_profile": "gaming"},
    )
    assert created.status_code == 200, created.text
    job = _poll_analysis_job(client, created.json()["id"])
    assert job["status"] == "completed", job
    assert job["hook_source"] == "signals"
    assert job["ollama_model"] is None
