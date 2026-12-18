from __future__ import annotations

from typing import Any


def score_window(signals: dict[str, Any]) -> tuple[float, list[str]]:
    """Deterministic window score from §6.2. Missing channels do not invent strength."""
    reasons: list[str] = []
    missing_audio = bool(signals.get("missing_audio"))
    missing_vision = bool(signals.get("missing_vision"))

    audio_excitation = 0.0
    if not missing_audio:
        audio_excitation = 0.5 * float(signals.get("rms_norm", 0.0)) + 0.5 * float(
            signals.get("peak_norm", 0.0)
        )
        if audio_excitation >= 0.45:
            reasons.append("audio_peak")

    speech_activity = 0.0
    if not signals.get("missing_speech"):
        speech_activity = 0.6 * float(signals.get("speech_density", 0.0)) + 0.4 * float(
            signals.get("voice_activity", 0.0)
        )
        if speech_activity >= 0.35:
            reasons.append("speech_activity")

    motion = 0.0 if missing_vision else float(signals.get("motion_norm", 0.0))
    if motion >= 0.35:
        reasons.append("motion_peak")

    scene_interest = 0.0 if missing_vision else float(signals.get("scene_change", 0.0))
    if scene_interest >= 0.35:
        reasons.append("scene_change")

    weights = []
    parts = []
    if not missing_audio:
        weights.append(0.30)
        parts.append(0.30 * audio_excitation)
    if not signals.get("missing_speech"):
        weights.append(0.25)
        parts.append(0.25 * speech_activity)
    if not missing_vision:
        weights.append(0.30)
        parts.append(0.30 * motion)
        weights.append(0.15)
        parts.append(0.15 * scene_interest)

    if not weights:
        return 0.0, ["insufficient_signals"]

    scale = sum(weights)
    base = sum(parts) / scale

    static_or_menu = 0.0 if missing_vision else float(signals.get("static_duration", 0.0)) / 2.0
    static_or_menu = max(0.0, min(1.0, static_or_menu))
    extended_inactivity = 0.0
    if base < 0.2 and (missing_audio or audio_excitation < 0.15) and motion < 0.1:
        extended_inactivity = 0.8
        reasons.append("extended_inactivity")
    if static_or_menu >= 0.5:
        reasons.append("static_or_menu")

    penalty = 0.25 * static_or_menu + 0.20 * extended_inactivity
    score = max(0.0, min(1.0, base - penalty))
    if not reasons and score > 0:
        reasons.append("context_padding")
    return score, reasons
