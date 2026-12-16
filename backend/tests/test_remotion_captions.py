from pathlib import Path

from app.services.remotion_captions import (
    remotion_render_argv,
    shift_caption_cues,
    write_remotion_props,
)
from app.services.render import _build_ffmpeg_argv


def test_caption_free_ffmpeg_argv_has_no_subtitles(tmp_path: Path):
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0,
        duration=5,
        aspect_ratio="9:16",
        reframe_mode="center_crop",
        encoder="libx264",
        has_audio=True,
        caption_ass=None,
    )
    assert "subtitles=" not in " ".join(argv)


def test_ass_fallback_argv_includes_subtitles(tmp_path: Path):
    ass = tmp_path / "clip.ass"
    ass.write_text("[Script Info]", encoding="utf-8")
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=0,
        duration=5,
        aspect_ratio="9:16",
        reframe_mode="center_crop",
        encoder="libx264",
        has_audio=True,
        caption_ass=ass,
    )
    assert "subtitles=" in " ".join(argv)


def test_shift_caption_cues_to_clip_timeline():
    cues = {
        "generated": True,
        "lines": [
            {
                "start": 60.0,
                "end": 61.0,
                "words": [{"text": "hi", "start": 60.0, "end": 61.0}],
            }
        ],
    }
    shifted = shift_caption_cues(cues, 60.0)
    assert shifted["lines"][0]["start"] == 0.0
    assert shifted["lines"][0]["end"] == 1.0
    assert shifted["lines"][0]["words"][0]["start"] == 0.0
    assert shifted["lines"][0]["words"][0]["end"] == 1.0


def test_remotion_argv_passes_props_file(tmp_path: Path, monkeypatch):
    node = tmp_path / "node.exe"
    node.write_text("", encoding="utf-8")
    frontend = tmp_path / "frontend"
    cli = frontend / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    cli.parent.mkdir(parents=True)
    cli.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        "app.services.remotion_captions.shutil.which", lambda name: str(node) if name == "node" else None
    )
    props = tmp_path / "job.remotion.json"
    output = tmp_path / "out.mp4"
    public_dir = tmp_path / "exports"
    public_dir.mkdir()
    argv = remotion_render_argv(
        frontend_dir=frontend,
        props_path=props,
        output_path=output,
        public_dir=public_dir,
    )
    assert argv is not None
    assert argv[0] == str(node)
    assert argv[1].endswith("remotion-cli.js")
    assert "render" in argv
    assert "ClipCaptions" in argv
    assert "--props" in argv
    assert "--public-dir" in argv
    assert str(public_dir) in argv
    assert str(props) in argv
    assert str(output) in argv
    joined = " ".join(argv)
    assert "generated" not in joined
    assert "npx" not in joined


def test_write_remotion_props_stays_in_captions_dir(tmp_path: Path):
    captions = tmp_path / "captions"
    captions.mkdir()
    clip = tmp_path / "exports" / "clip.mp4"
    clip.parent.mkdir()
    clip.write_bytes(b"x")
    path = write_remotion_props(
        captions_dir=captions,
        job_id="job-1",
        cues={"generated": True, "lines": []},
        clip_src=clip,
        duration_seconds=4.5,
        width=1080,
        height=1920,
    )
    assert path.parent == captions
    text = path.read_text(encoding="utf-8")
    assert "job-1" in path.name
    assert "4.5" in text
    assert '"clipSrc": "clip.mp4"' in text
    assert "clip.mp4" in text
    assert str(clip) not in text