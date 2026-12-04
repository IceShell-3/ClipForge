from pathlib import Path

from app.services.analysis.captions import (
    build_tiktok_captions,
    ffmpeg_subtitles_filter,
    source_has_captions,
)


WORDS = [
    {"text": "The", "start": 1.0, "end": 1.2},
    {"text": "thing", "start": 1.2, "end": 1.6},
    {"text": "nobody", "start": 1.6, "end": 2.1},
    {"text": "tells", "start": 2.1, "end": 2.5},
]


def test_source_subtitle_stream_counts_as_captions():
    assert source_has_captions([{"codec_type": "subtitle"}], Path("video.mp4")) is True


def test_sidecar_srt_counts_as_captions(tmp_path: Path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"x")
    (tmp_path / "clip.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    assert source_has_captions([], video) is True


def test_skips_generation_when_captions_already_exist():
    result = build_tiktok_captions(
        words=WORDS,
        clip_start=1.0,
        clip_end=3.0,
        width=1080,
        height=1920,
        streams=[{"codec_type": "subtitle", "codec_name": "mov_text"}],
        source_path=Path("video.mp4"),
    )
    assert result is None


def test_skips_generation_when_the_user_says_captions_are_burned_in():
    result = build_tiktok_captions(
        words=WORDS,
        clip_start=1.0,
        clip_end=3.0,
        width=1080,
        height=1920,
        streams=[{"codec_type": "video"}],
        source_path=Path("video.mp4"),
        burned_in_captions=True,
    )
    assert result is None


def test_no_words_makes_no_captions():
    result = build_tiktok_captions(
        words=[],
        clip_start=0.0,
        clip_end=10.0,
        width=1080,
        height=1920,
        streams=[{"codec_type": "video"}],
        source_path=Path("video.mp4"),
    )
    assert result is None


def test_builds_centered_karaoke_ass_in_groups_of_three():
    result = build_tiktok_captions(
        words=WORDS,
        clip_start=1.0,
        clip_end=3.0,
        width=1080,
        height=1920,
        streams=[{"codec_type": "video"}],
        source_path=Path("video.mp4"),
    )
    assert result is not None
    assert result["generated"] is True
    ass = result["ass"]
    assert "Style: TikTok,Arial" in ass
    assert "&H0000FFFF" in ass
    assert "&H00FFFFFF" in ass
    assert ",5," in ass.split("Style: TikTok", 1)[1].splitlines()[0]
    assert r"{\kf20}THE" in ass
    assert r"{\kf40}THING" in ass
    assert len(result["lines"]) == 2
    assert [w["text"] for w in result["lines"][0]["words"]] == ["The", "thing", "nobody"]
    assert result["lines"][0]["start"] == 0.0
    assert result["preview_lines"][0]["words"][0]["start"] == 1.0


def test_ffmpeg_filter_escapes_drive_colon():
    filt = ffmpeg_subtitles_filter(Path("C:/Users/jubra/data/clip.ass"))
    assert filt.startswith("subtitles='")
    assert "C\\:" in filt


def test_render_argv_burns_ass_file(tmp_path: Path):
    from app.services.render import _build_ffmpeg_argv

    ass = tmp_path / "clip.ass"
    ass.write_text("dummy", encoding="utf-8")
    argv = _build_ffmpeg_argv(
        ffmpeg_path="ffmpeg",
        source_path=tmp_path / "in.mp4",
        output_path=tmp_path / "out.mp4",
        start_time=1.0,
        duration=2.0,
        aspect_ratio="9:16",
        reframe_mode="center_crop",
        encoder="libx264",
        has_audio=True,
        caption_ass=ass,
    )
    assert "subtitles=" in " ".join(argv)
