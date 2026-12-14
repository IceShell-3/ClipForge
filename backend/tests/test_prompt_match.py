from app.services.analysis.prompt_match import (
    MATCH_MIN,
    blend_match,
    keyword_match,
    scale_weights_for_prompt,
    tokenize_prompt,
)

def test_tokenize_drops_stopwords_and_lowercases():
    assert tokenize_prompt("  The Dunks and the funny bit ") == ["dunks", "funny", "bit"]

def test_keyword_match_counts_token_hits_in_window():
    words = [
        {"text": "What", "start": 0.0, "end": 0.2},
        {"text": "a", "start": 0.3, "end": 0.4},
        {"text": "dunks", "start": 0.5, "end": 0.8},
        {"text": "Amazing", "start": 1.0, "end": 1.3},
    ]
    assert abs(keyword_match(prompt="the dunks", words=words, start=0.0, end=2.0) - 1.0) < 1e-9

def test_phrase_bonus_raises_floor():
    words = [
        {"text": "funny", "start": 0.0, "end": 0.3},
        {"text": "bit", "start": 0.4, "end": 0.6},
        {"text": "here", "start": 0.7, "end": 0.9},
    ]
    # single-token prompts after stopword drop still get contiguous phrase check on full normalized prompt
    score = keyword_match(prompt="funny bit", words=words, start=0.0, end=2.0)
    assert score >= 0.85

def test_phrase_bonus_does_not_match_inside_tokens():
    words = [
        {"text": "the", "start": 0.0, "end": 0.2},
        {"text": "human", "start": 0.3, "end": 0.6},
        {"text": "race", "start": 0.7, "end": 0.9},
    ]
    assert keyword_match(prompt="man", words=words, start=0.0, end=1.0) == 0.0


def test_blend_match_and_weight_scale():
    assert blend_match(0.0, None) == 0.0
    assert abs(blend_match(0.0, 1.0) - 0.6) < 1e-9
    scaled = scale_weights_for_prompt({"hook": 0.5, "energy": 0.5, "speech": 0.0, "boundary": 0.0, "motion": 0.0})
    assert abs(scaled["match"] - 0.35) < 1e-9
    assert abs(sum(v for k, v in scaled.items() if k != "match") - 0.65) < 1e-9
    assert MATCH_MIN == 0.25