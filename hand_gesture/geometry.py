"""Pure geometry helpers for MediaPipe hand landmarks.

Landmarks are the normalized (x, y) points in [0, 1] relative to the frame.
Image coordinates are used (y grows downwards), which matches OpenCV frames.
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Sequence, Tuple

Point = Tuple[float, float]

# -- MediaPipe hand landmark indices ---------------------------------------
WRIST = 0
THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP = 1, 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_DIP, INDEX_TIP = 5, 6, 7, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_DIP, MIDDLE_TIP = 9, 10, 11, 12
RING_MCP, RING_PIP, RING_DIP, RING_TIP = 13, 14, 15, 16
PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP = 17, 18, 19, 20

FINGER_TIPS = {
    "thumb": THUMB_TIP,
    "index": INDEX_TIP,
    "middle": MIDDLE_TIP,
    "ring": RING_TIP,
    "pinky": PINKY_TIP,
}
FINGER_MCPS = {
    "thumb": THUMB_MCP,
    "index": INDEX_MCP,
    "middle": MIDDLE_MCP,
    "ring": RING_MCP,
    "pinky": PINKY_MCP,
}
FINGER_PIPS = {
    "thumb": THUMB_IP,
    "index": INDEX_PIP,
    "middle": MIDDLE_PIP,
    "ring": RING_PIP,
    "pinky": PINKY_PIP,
}
FINGER_DIPS = {
    "thumb": THUMB_IP,
    "index": INDEX_DIP,
    "middle": MIDDLE_DIP,
    "ring": RING_DIP,
    "pinky": PINKY_DIP,
}
FINGERS = tuple(FINGER_TIPS)

# Connections used for the debug overlay.
HAND_CONNECTIONS: Tuple[Tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
)


def xy(landmark) -> Point:
    """Return the (x, y) pair of a MediaPipe landmark-like object."""
    return float(landmark.x), float(landmark.y)


def distance(a, b) -> float:
    """Euclidean distance between two landmarks (2D)."""
    ax, ay = xy(a)
    bx, by = xy(b)
    return math.hypot(ax - bx, ay - by)


def hand_scale(landmarks: Sequence) -> float:
    """Scale-invariant unit based on the palm (stable under finger curl).

    Combining palm width and palm length is more robust than a single wrist
    measurement, which changes a lot with hand tilt and perspective.
    """
    width = distance(landmarks[INDEX_MCP], landmarks[PINKY_MCP])
    length = distance(landmarks[WRIST], landmarks[MIDDLE_MCP])
    value = 0.6 * width + 0.4 * length
    return value if value > 1e-6 else 1e-6


def cosine_at_joint(a, b, c) -> float:
    """Cosine of the angle at joint ``b`` between vectors b->a and b->c.

    For a straight chain a-b-c the two vectors point in opposite directions,
    so the cosine is ~-1.0; a fully folded chain gives a positive value.
    Negating it yields a "straightness" score that is far more pose-independent
    than comparing distances to the wrist.
    """
    ax, ay = xy(a)
    bx, by = xy(b)
    cx, cy = xy(c)
    v1x, v1y = ax - bx, ay - by
    v2x, v2y = cx - bx, cy - by
    denom = math.hypot(v1x, v1y) * math.hypot(v2x, v2y)
    if denom < 1e-9:
        return 1.0
    return (v1x * v2x + v1y * v2y) / denom


def normalized_distance(a, b, landmarks: Sequence) -> float:
    """Distance between two landmarks expressed in hand-scale units."""
    return distance(a, b) / hand_scale(landmarks)


def pinch_distance(landmarks: Sequence) -> float:
    """Normalized thumb-tip to index-tip distance (0 = touching)."""
    return normalized_distance(landmarks[THUMB_TIP], landmarks[INDEX_TIP], landmarks)


def finger_extended(landmarks: Sequence, finger: str, min_cos: float = 0.55) -> bool:
    """Whether a finger is extended, based on joint angles.

    Two consecutive joints must both be nearly straight. For non-thumb
    fingers that means MCP->PIP->DIP and PIP->DIP->TIP; for the thumb the
    single MCP->IP->TIP chain is used. Joint-angle tests remain correct when
    the hand is rotated, unlike distance-to-wrist heuristics.
    """
    mcp = landmarks[FINGER_MCPS[finger]]
    pip = landmarks[FINGER_PIPS[finger]]
    dip = landmarks[FINGER_DIPS[finger]]
    tip = landmarks[FINGER_TIPS[finger]]
    if finger == "thumb":
        return -cosine_at_joint(mcp, pip, tip) >= min_cos
    return (
        -cosine_at_joint(mcp, pip, dip) >= min_cos
        and -cosine_at_joint(pip, dip, tip) >= min_cos
    )


def extended_fingers(landmarks: Sequence) -> Dict[str, bool]:
    """Return {finger_name: is_extended} for all five fingers."""
    return {f: finger_extended(landmarks, f) for f in FINGERS}


def extended_count(landmarks: Sequence, exclude_thumb: bool = True) -> int:
    """Number of extended fingers, optionally ignoring the thumb."""
    states = extended_fingers(landmarks)
    names = FINGERS[1:] if exclude_thumb else FINGERS
    return sum(1 for n in names if states[n])


def center(landmarks: Sequence) -> Point:
    """Palm centre: mean of the wrist and the five MCP joints."""
    idxs = (WRIST, INDEX_MCP, MIDDLE_MCP, RING_MCP, PINKY_MCP)
    xs = [landmarks[i].x for i in idxs]
    ys = [landmarks[i].y for i in idxs]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def midpoint(a, b) -> Point:
    ax, ay = xy(a)
    bx, by = xy(b)
    return (ax + bx) / 2.0, (ay + by) / 2.0


def to_pixels(landmarks: Iterable, width: int, height: int) -> List[Tuple[int, int]]:
    """Convert normalized landmarks into integer pixel coordinates."""
    return [(int(lm.x * width), int(lm.y * height)) for lm in landmarks]
