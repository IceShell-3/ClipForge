import numpy as np

from app.services.reframe.detect import detect_motion_center, pick_sample_center


def test_motion_center_shifts_toward_bright_diff_blob():
    prev = np.zeros((90, 160), dtype=np.uint8)
    cur = np.zeros((90, 160), dtype=np.uint8)
    cur[20:40, 100:130] = 255
    c = detect_motion_center(prev, cur)
    assert c is not None
    assert c[0] > 0.5  # toward the right blob


def test_pick_falls_back_to_center_on_flat_frame():
    frame = np.full((90, 160, 3), 40, dtype=np.uint8)
    cx, cy, source = pick_sample_center(frame, None)
    assert source == "center"
    assert abs(cx - 0.5) < 1e-6 and abs(cy - 0.5) < 1e-6


def test_pick_prefers_face_when_detector_returns_box(monkeypatch):
    import app.services.reframe.detect as d

    monkeypatch.setattr(d, "detect_face_center", lambda img: (0.3, 0.4))
    cx, cy, source = d.pick_sample_center(np.zeros((90, 160, 3), np.uint8), None)
    assert (cx, cy, source) == (0.3, 0.4, "face")