"""Built-in gesture detectors.

Each detector only decides *whether a pose is currently held*. Edge detection,
debouncing and priority resolution are handled by
:class:`~hand_gesture.gestures.registry.GestureRecognizer`.
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, Optional, Tuple

from .. import geometry as geo
from ..hand import Hand
from .base import Gesture, GestureMode, GestureResult

# Tunables (in hand-scale units unless noted)
PINCH_ON = 0.35
OK_ON = 0.30
SWIPE_WINDOW = 0.35       # seconds of history used to estimate velocity
SWIPE_MIN_SPEED = 1.1     # normalized frame units / second


class PinchGesture(Gesture):
    """Thumb and index finger close together. Used for cursor drag."""

    name = "PINCH"
    mode = GestureMode.CONTINUOUS
    group = "pinch"
    priority = 10
    confirm_frames = 2

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        active = hand.pinch < PINCH_ON
        return GestureResult(
            active=active,
            data={"point": hand.pinch_point(), "distance": hand.pinch},
        )


class PointGesture(Gesture):
    """Only the index finger is up. Used to steer the cursor."""

    name = "POINT"
    mode = GestureMode.CONTINUOUS
    group = "cursor"
    priority = 5
    confirm_frames = 2

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        ext = hand.extended
        active = (
            ext["index"]
            and not ext["middle"]
            and not ext["ring"]
            and not ext["pinky"]
        )
        return GestureResult(active=active, data={"point": hand.fingertip("index")})


class OpenPalmGesture(Gesture):
    """All five fingers spread. Good for 'release' / 'pause'."""

    name = "OPEN_PALM"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 6

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        return GestureResult(active=all(hand.extended.values()), data={})


class FistGesture(Gesture):
    """Closed hand. Good for a mouse click or 'confirm'."""

    name = "FIST"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 6

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        return GestureResult(active=hand.extended_count == 0, data={})


class VictoryGesture(Gesture):
    """Peace / victory sign (index + middle up)."""

    name = "VICTORY"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 8

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        ext = hand.extended
        active = (
            ext["index"]
            and ext["middle"]
            and not ext["ring"]
            and not ext["pinky"]
        )
        return GestureResult(active=active, data={})


class OkSignGesture(Gesture):
    """Thumb + index touching in a circle, other three fingers up."""

    name = "OK_SIGN"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 10

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        ext = hand.extended
        active = (
            hand.pinch < OK_ON
            and ext["middle"]
            and ext["ring"]
            and ext["pinky"]
        )
        return GestureResult(active=active, data={"point": hand.pinch_point()})


class ThumbsUpGesture(Gesture):
    """Thumb up, other fingers folded. Continuous (e.g. hold to scroll)."""

    name = "THUMBS_UP"
    mode = GestureMode.CONTINUOUS
    group = "command"
    priority = 9

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        ext = hand.extended
        tip_y = hand.point(geo.THUMB_TIP)[1]
        wrist_y = hand.point(geo.WRIST)[1]
        active = (
            ext["thumb"]
            and hand.extended_count == 0
            and tip_y < wrist_y - 0.02
        )
        return GestureResult(active=active, data={"point": hand.fingertip("thumb")})


class ThumbsDownGesture(Gesture):
    """Thumb down, other fingers folded."""

    name = "THUMBS_DOWN"
    mode = GestureMode.CONTINUOUS
    group = "command"
    priority = 9

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        ext = hand.extended
        tip_y = hand.point(geo.THUMB_TIP)[1]
        wrist_y = hand.point(geo.WRIST)[1]
        active = (
            ext["thumb"]
            and hand.extended_count == 0
            and tip_y > wrist_y + 0.02
        )
        return GestureResult(active=active, data={"point": hand.fingertip("thumb")})


class SwipeGesture(Gesture):
    """Fast directional hand motion.

    Direction is one of ``left``, ``right``, ``up``, ``down``. Velocity is
    estimated from a short history of palm centres using real timestamps.
    """

    name = "SWIPE"
    mode = GestureMode.DISCRETE
    group = "motion"
    priority = 5
    cooldown = 0.45
    confirm_frames = 1

    def __init__(self, direction: str = "right", min_speed: float = SWIPE_MIN_SPEED):
        direction = direction.lower()
        if direction not in ("left", "right", "up", "down"):
            raise ValueError(f"Unknown swipe direction: {direction}")
        self.name = f"SWIPE_{direction.upper()}"
        self.direction = direction
        self.min_speed = min_speed
        self._history: Dict[str, Deque[Tuple[float, float, float]]] = {}

    def detect(self, hand: Hand) -> Optional[GestureResult]:
        cx, cy = hand.center
        hist = self._history.setdefault(hand.key, deque(maxlen=30))
        hist.append((hand.timestamp, cx, cy))
        cutoff = hand.timestamp - SWIPE_WINDOW
        while len(hist) > 2 and hist[0][0] < cutoff:
            hist.popleft()

        active = False
        info: Dict[str, float] = {}
        if len(hist) >= 2:
            t0, x0, y0 = hist[0]
            t1, x1, y1 = hist[-1]
            dt = t1 - t0
            if dt > 0.02:
                vx, vy = (x1 - x0) / dt, (y1 - y0) / dt
                speed = (vx * vx + vy * vy) ** 0.5
                if abs(vx) > abs(vy) * 1.2:
                    axis, delta = "horizontal", vx
                elif abs(vy) > abs(vx) * 1.2:
                    axis, delta = "vertical", vy
                else:
                    axis, delta = "", 0.0
                expected_axis = "horizontal" if self.direction in ("left", "right") else "vertical"
                sign = 1 if self.direction in ("right", "down") else -1
                active = (
                    speed >= self.min_speed
                    and axis == expected_axis
                    and delta * sign > 0
                )
                info = {"speed": speed, "vx": vx, "vy": vy}

        return GestureResult(active=active, data={**info, "point": (cx, cy)})

    def reset(self) -> None:
        self._history.clear()


BUILTIN_GESTURES = (
    PinchGesture,
    PointGesture,
    OpenPalmGesture,
    FistGesture,
    VictoryGesture,
    OkSignGesture,
    ThumbsUpGesture,
    ThumbsDownGesture,
    SwipeGesture,
)

# Swipes need one instance per direction.
def default_gestures() -> list:
    """Create the standard set of gesture detector instances."""
    return [
        PinchGesture(),
        PointGesture(),
        OpenPalmGesture(),
        FistGesture(),
        VictoryGesture(),
        OkSignGesture(),
        ThumbsUpGesture(),
        ThumbsDownGesture(),
        SwipeGesture("left"),
        SwipeGesture("right"),
        SwipeGesture("up"),
        SwipeGesture("down"),
    ]
