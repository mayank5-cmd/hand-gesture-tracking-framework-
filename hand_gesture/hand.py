"""The :class:`Hand` value object passed through the whole pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from . import geometry as geo


@dataclass
class Hand:
    """One detected hand, with convenient gesture-oriented properties.

    Attributes:
        landmarks: MediaPipe normalized landmarks (x/y in [0, 1]).
        handedness: ``"Left"`` or ``"Right"`` as reported by MediaPipe.
        handedness_score: Confidence of the handedness classification.
        pixels: Landmarks converted to frame pixel coordinates.
        timestamp: Frame timestamp in seconds (used by motion gestures).
    """

    landmarks: list
    handedness: str = "Unknown"
    handedness_score: float = 0.0
    pixels: List[Tuple[int, int]] = field(default_factory=list)
    timestamp: float = 0.0

    @property
    def scale(self) -> float:
        return geo.hand_scale(self.landmarks)

    @property
    def extended(self) -> Dict[str, bool]:
        return geo.extended_fingers(self.landmarks)

    @property
    def extended_count(self) -> int:
        return geo.extended_count(self.landmarks, exclude_thumb=True)

    @property
    def pinch(self) -> float:
        return geo.pinch_distance(self.landmarks)

    @property
    def center(self) -> geo.Point:
        return geo.center(self.landmarks)

    def point(self, index: int) -> geo.Point:
        return geo.xy(self.landmarks[index])

    def fingertip(self, finger: str) -> geo.Point:
        return geo.xy(self.landmarks[geo.FINGER_TIPS[finger]])

    def pinch_point(self) -> geo.Point:
        return geo.midpoint(self.landmarks[geo.THUMB_TIP], self.landmarks[geo.INDEX_TIP])

    @property
    def key(self) -> str:
        """Stable-ish identifier for per-hand gesture state."""
        return self.handedness
