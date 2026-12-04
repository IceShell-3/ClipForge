from app.services.analysis.candidates import build_suggestions, nudge_range, pacing_band, word_windows
from app.services.analysis.score import renormalize_weights, score_window

PODCAST_WEIGHTS = {
    "opening_hook": 0.25,
    "entertainment_value": 0.15,
    "retention_potential": 0.20,
    "narrative_completeness": 0.25,
    "visual_interest": 0.05,
    "campaign_relevance": 0.10,
}


def _words(start: float, count: int, step: float = 0.4) -> list[dict]:
    words = []
    t = start
    for i in range(count):
        words.append({"text": f"w{i}", "start": round(t, 3), "end": round(t + 0.3, 3)})
        t += step
    return words


def test_campaign_weight_is_dropped_and_the_rest_sum_to_one():
    weights = renormalize_weights(PODCAST_WEIGHTS)
    assert "campaign" not in weights
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    assert abs(weights["hook"] - (0.25 / 0.90)) < 1e-9


def test_reason_names_signals_and_not_entertainment():
    words = _words(0.0, 40, step=0.5)
    energy = [{"t": i * 0.5, "rms": 0.2} for i in range(80)]
    energy[2]["rms"] = 0.9
    motion = [{"t": float(i), "rms": 0.1} for i in range(40)]
    result = score_window(
        start=0.0,
        end=20.0,
        words=words,
        scenes=[0.0],
        energy=energy,
        energy_median=0.2,
        motion=motion,
        motion_median=0.1,
        weights=renormalize_weights(PODCAST_WEIGHTS),
    )
    assert 0 <= result["score"] <= 100
    assert "entertainment" not in result["reason"].lower()
    assert "viral" not in result["reason"].lower()
    lowered = result["reason"].lower()
    assert "hook in the opening" in lowered


def test_flat_opening_gets_no_hook_credit_even_with_words_everywhere():
    words = _words(0.0, 40, step=0.5)
    energy = [{"t": i * 0.5, "rms": 0.2} for i in range(80)]
    result = score_window(
        start=0.0,
        end=20.0,
        words=words,
        scenes=[0.0],
        energy=energy,
        energy_median=0.2,
        motion=[{"t": float(i), "rms": 0.1} for i in range(40)],
        motion_median=0.1,
        weights=renormalize_weights(PODCAST_WEIGHTS),
    )
    assert result["components"]["hook"] == 0.0
    assert "hook in the opening" not in result["reason"].lower()


def test_loud_opening_scores_hook_and_quiet_opening_does_not():
    loud = [{"t": i * 0.5, "rms": 0.6 if i < 4 else 0.2} for i in range(80)]
    quiet = [{"t": i * 0.5, "rms": 0.2 if i < 4 else 0.6} for i in range(80)]
    common = dict(start=0.0, end=20.0, words=_words(0.0, 40, step=0.5), scenes=[0.0],
                  energy_median=0.3, motion=[{"t": float(i), "rms": 0.1} for i in range(40)],
                  motion_median=0.1, weights=renormalize_weights(PODCAST_WEIGHTS))
    assert score_window(energy=loud, **common)["components"]["hook"] == 1.0
    assert score_window(energy=quiet, **common)["components"]["hook"] == 0.0


def test_measured_profile_keeps_top_windows_inside_the_band():
    words = _words(0.0, 80, step=0.5)
    suggestions = build_suggestions(
        words=words,
        scenes=[0.0, 20.0],
        energy=[{"t": i * 0.5, "rms": 0.4} for i in range(160)],
        motion=[{"t": float(i), "rms": 0.2} for i in range(80)],
        duration=40.0,
        pacing="measured",
        weights=renormalize_weights(PODCAST_WEIGHTS),
    )
    assert suggestions
    assert len(suggestions) <= 8
    for item in suggestions:
        length = item["end"] - item["start"]
        assert 15.0 - 0.05 <= length <= 45.0 + 0.05
        assert item["excerpt"]
    assert suggestions[0]["score"] >= suggestions[-1]["score"]


def test_every_candidate_window_starts_at_a_sentence_or_a_pause():
    words = _words(0.0, 90, step=0.5)
    for index in (9, 29, 49, 69):
        words[index]["text"] = words[index]["text"] + "."
    allowed = {0.0} | {round(float(words[i]["start"]), 3) for i in range(1, len(words)) if words[i - 1]["text"].endswith(".")}
    windows = word_windows(words, duration=45.0, min_len=15.0, max_len=45.0)
    assert windows
    for start, _end in windows:
        assert round(start, 3) in allowed, start


def test_video_shorter_than_profile_minimum_has_no_suggestions():
    suggestions = build_suggestions(
        words=_words(0.0, 6, step=0.4),
        scenes=[],
        energy=[{"t": 0.0, "rms": 0.5}],
        motion=[{"t": 0.0, "rms": 0.2}],
        duration=6.0,
        pacing="measured",
        weights=renormalize_weights(PODCAST_WEIGHTS),
    )
    assert suggestions == []


def test_nudge_out_moves_the_end_to_the_next_word_edge():
    words = _words(0.0, 80, step=0.5)
    start, end = 0.0, words[39]["end"]
    moved, message = nudge_range(
        start=start,
        end=end,
        edge="end",
        words=words,
        scenes=[],
        min_len=15.0,
        max_len=45.0,
        duration=40.0,
    )
    assert message is None
    assert moved is not None
    assert moved[0] == start
    assert moved[1] > end


def test_pacing_bands():
    assert pacing_band("fast") == (8.0, 20.0)
    assert pacing_band("measured") == (15.0, 45.0)


def test_no_words_still_builds_energy_windows():
    suggestions = build_suggestions(
        words=[],
        scenes=[1.0],
        energy=[{"t": i * 0.5, "rms": 0.8 if 10 <= i <= 40 else 0.1} for i in range(80)],
        motion=[{"t": float(i), "rms": 0.1} for i in range(40)],
        duration=40.0,
        pacing="fast",
        weights=renormalize_weights(PODCAST_WEIGHTS),
    )
    assert suggestions
    assert suggestions[0]["excerpt"] == ""
