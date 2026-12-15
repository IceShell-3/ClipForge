from app.services.reframe.geometry import clamp_crop_center, smooth_centers


def test_smooth_centers_pulls_toward_new_sample():
    pts = [(0.0, 0.5, 0.5), (0.25, 0.8, 0.5), (0.5, 0.8, 0.5)]
    out = smooth_centers(pts, width=1920, height=1080)
    assert out[0] == (0.0, 0.5, 0.5)
    assert out[1][1] > 0.5  # moved toward 0.8
    assert out[1][1] < 0.8  # not fully there (EMA)


def test_clamp_crop_center_keeps_9x16_box_in_frame():
    cx, cy = clamp_crop_center(0.0, 0.0, src_w=1920, src_h=1080, out_w=1080, out_h=1920)
    assert 0.0 < cx < 1.0 and 0.0 < cy < 1.0