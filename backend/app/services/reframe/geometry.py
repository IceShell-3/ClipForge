EMA_ALPHA = 0.35
MAX_CENTER_JUMP_PER_SEC = 0.25


def smooth_centers(
    points: list[tuple[float, float, float]],
    *,
    alpha: float = EMA_ALPHA,
    max_jump: float = MAX_CENTER_JUMP_PER_SEC,
    width: int,
    height: int,
) -> list[tuple[float, float, float]]:
    del width, height  # normalized coords; reserved for callers / future use
    if not points:
        return []

    out: list[tuple[float, float, float]] = []
    t0, cx, cy = points[0]
    out.append((t0, cx, cy))

    for t, raw_cx, raw_cy in points[1:]:
        prev_t, prev_cx, prev_cy = out[-1]
        dt = max(t - prev_t, 0.0)
        max_step = max_jump * dt

        ema_cx = alpha * raw_cx + (1.0 - alpha) * prev_cx
        ema_cy = alpha * raw_cy + (1.0 - alpha) * prev_cy

        dx = ema_cx - prev_cx
        if abs(dx) > max_step:
            ema_cx = prev_cx + max_step if dx > 0 else prev_cx - max_step

        dy = ema_cy - prev_cy
        if abs(dy) > max_step:
            ema_cy = prev_cy + max_step if dy > 0 else prev_cy - max_step

        out.append((t, ema_cx, ema_cy))

    return out


def clamp_crop_center(
    cx: float,
    cy: float,
    *,
    src_w: int,
    src_h: int,
    out_w: int,
    out_h: int,
) -> tuple[float, float]:
    scale = max(out_w / src_w, out_h / src_h)
    half_w = 0.5 * (out_w / scale) / src_w
    half_h = 0.5 * (out_h / scale) / src_h

    if half_w >= 0.5:
        cx = 0.5
    else:
        cx = min(max(cx, half_w), 1.0 - half_w)

    if half_h >= 0.5:
        cy = 0.5
    else:
        cy = min(max(cy, half_h), 1.0 - half_h)

    return cx, cy