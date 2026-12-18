from __future__ import annotations

from clipforge.editing.captions import map_source_cues_to_timeline, write_srt


def test_caption_mapping_matches_master_plan_example(tmp_path):
    # MASTER_PLAN §5.2 example
    clips = [
        {"id": "c1", "sourceInMs": 132000, "sourceOutMs": 172000},
        {"id": "c2", "sourceInMs": 186000, "sourceOutMs": 230000},
    ]
    cues = [
        {"id": "q1", "sourceStartMs": 190000, "sourceEndMs": 192000, "text": "We got this!"},
        {"id": "q2", "sourceStartMs": 171000, "sourceEndMs": 187000, "text": "Across the cut"},
    ]
    mapped = map_source_cues_to_timeline(clips, cues)
    pairs = {(c.start_ms, c.end_ms, c.text) for c in mapped}
    assert (44000, 46000, "We got this!") in pairs
    assert (39000, 40000, "Across the cut") in pairs
    assert (40000, 41000, "Across the cut") in pairs
    total = sum(c["sourceOutMs"] - c["sourceInMs"] for c in clips)
    assert total == 84000

    path = write_srt(mapped, tmp_path / "out.srt")
    text = path.read_text(encoding="utf-8")
    assert "We got this!" in text
    assert "-->" in text
