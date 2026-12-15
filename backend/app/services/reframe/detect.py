import cv2
import numpy as np

_MOTION_THRESHOLD = 25
_MIN_MOTION_PIXELS = 50

_FACE_CASCADE: cv2.CascadeClassifier | None = None


def _face_cascade() -> cv2.CascadeClassifier:
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        _FACE_CASCADE = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
    return _FACE_CASCADE


def _to_gray(img: np.ndarray) -> np.ndarray:
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def detect_face_center(gray_bgr_or_gray: np.ndarray) -> tuple[float, float] | None:
    gray = _to_gray(gray_bgr_or_gray)
    h, w = gray.shape[:2]
    faces = _face_cascade().detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
    if len(faces) == 0:
        return None
    x, y, fw, fh = max(faces, key=lambda r: r[2] * r[3])
    return ((x + fw / 2.0) / w, (y + fh / 2.0) / h)


def detect_motion_center(prev_gray: np.ndarray, cur_gray: np.ndarray) -> tuple[float, float] | None:
    diff = cv2.absdiff(prev_gray, cur_gray)
    _, mask = cv2.threshold(diff, _MOTION_THRESHOLD, 255, cv2.THRESH_BINARY)
    if cv2.countNonZero(mask) < _MIN_MOTION_PIXELS:
        return None
    m = cv2.moments(mask)
    if m["m00"] == 0:
        return None
    h, w = prev_gray.shape[:2]
    return (m["m10"] / m["m00"] / w, m["m01"] / m["m00"] / h)


def pick_sample_center(
    frame_bgr: np.ndarray,
    prev_gray: np.ndarray | None,
) -> tuple[float, float, str]:
    face = detect_face_center(frame_bgr)
    if face is not None:
        return (*face, "face")
    gray = _to_gray(frame_bgr)
    if prev_gray is not None:
        motion = detect_motion_center(prev_gray, gray)
        if motion is not None:
            return (*motion, "motion")
    return (0.5, 0.5, "center")