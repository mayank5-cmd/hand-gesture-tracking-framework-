"""Debug visualization drawn on the camera frame."""

from __future__ import annotations

from typing import Iterable, Optional, Sequence

import cv2
import numpy as np

from . import geometry as geo
from .gestures.base import GestureEvent
from .hand import Hand

_COLORS = [
    (0, 255, 0),    # green
    (255, 128, 0),  # orange
    (0, 200, 255),  # cyan
    (200, 100, 255) # purple
]


def draw_overlay(
    frame: np.ndarray,
    hands: Sequence[Hand],
    events: Iterable[GestureEvent] = (),
    fps: Optional[float] = None,
    extra_lines: Optional[Sequence[str]] = None,
) -> np.ndarray:
    """Return a copy of ``frame`` with landmarks and gesture labels drawn."""
    out = frame.copy()
    h, w = out.shape[:2]
    events = list(events)

    for index, hand in enumerate(hands):
        color = _COLORS[index % len(_COLORS)]
        points = hand.pixels
        if not points:
            continue

        for a, b in geo.HAND_CONNECTIONS:
            if a < len(points) and b < len(points):
                cv2.line(out, points[a], points[b], color, 2, cv2.LINE_AA)
        for x, y in points:
            cv2.circle(out, (x, y), 4, color, -1, cv2.LINE_AA)

        cx = int(hand.center[0] * w)
        cy = int(hand.center[1] * h)
        cv2.circle(out, (cx, cy), 6, (255, 255, 255), 2, cv2.LINE_AA)

        labels = [e.name for e in events if e.hand is hand]
        text = f"{hand.handedness}: {', '.join(labels) if labels else '-'}"
        cv2.putText(
            out, text, (10, 24 + index * 24),
            cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2, cv2.LINE_AA,
        )

    lines = list(extra_lines or [])
    if fps is not None:
        lines.insert(0, f"FPS: {fps:.1f}")
    for i, line in enumerate(lines):
        cv2.putText(
            out, line, (10, h - 12 - i * 22),
            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA,
        )
    return out
