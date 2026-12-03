"""Core types for the gesture layer."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional

from ..hand import Hand


class GestureMode(str, Enum):
    """How a gesture emits events."""

    CONTINUOUS = "continuous"  # active every frame while held (e.g. cursor)
    DISCRETE = "discrete"      # fires once on activation (e.g. click, swipe)


@dataclass
class GestureResult:
    """Result of evaluating one gesture against one hand."""

    active: bool
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GestureEvent:
    """An event emitted by the recognizer and consumed by actions."""

    gesture: "Gesture"
    hand: Hand
    mode: GestureMode
    data: Dict[str, Any]
    timestamp: float

    @property
    def name(self) -> str:
        return self.gesture.name

    def get(self, key: str, default=None):
        return self.data.get(key, default)


class Gesture(ABC):
    """Base class for a gesture detector.

    Subclasses implement :meth:`detect` and set the class attributes below.
    Detectors should be stateless where possible; the recognizer handles
    debouncing and edge detection.
    """

    name: str = "GESTURE"
    mode: GestureMode = GestureMode.DISCRETE
    priority: int = 0
    #: Gestures in the same group compete; only the highest priority active
    #: gesture in a group is emitted for a given hand.
    group: str = "default"
    #: Seconds before the same discrete gesture can fire again for one hand.
    cooldown: float = 0.25
    #: Consecutive frames a gesture must be active before it is confirmed.
    confirm_frames: int = 2

    @abstractmethod
    def detect(self, hand: Hand) -> Optional[GestureResult]:
        """Return a :class:`GestureResult` for ``hand``."""

    def reset(self) -> None:
        """Optional hook to clear any internal state."""

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"<Gesture {self.name} mode={self.mode.value} priority={self.priority}>"
