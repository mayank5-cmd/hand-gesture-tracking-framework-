"""Action interface and the context handed to each action."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from ..gestures.base import GestureEvent
from ..hand import Hand
from ..input.base import InputBackend

if TYPE_CHECKING:  # avoid a circular import at runtime
    from ..app import GestureController


@dataclass
class ActionContext:
    """Everything an action needs to affect the outside world."""

    controller: "GestureController"
    event: GestureEvent
    hand: Hand
    backend: InputBackend
    frame: object = None

    @property
    def point(self):
        """Normalized (x, y) point of the gesture, if it has one."""
        return self.event.data.get("point")


class Action(ABC):
    """A single effect bound to a gesture."""

    name: str = "action"

    @abstractmethod
    def execute(self, ctx: ActionContext) -> None: ...

    def release(self, ctx: Optional[ActionContext] = None) -> None:
        """Called when a continuous gesture stops being active."""

    def shutdown(self) -> None:
        """Called once when the controller stops."""


class ThrottledAction(Action):
    """Base for continuous actions that should not run on every frame."""

    def __init__(self, interval: float = 0.12):
        self.interval = interval
        self._last_run = 0.0

    def ready(self) -> bool:
        now = time.perf_counter()
        if now - self._last_run < self.interval:
            return False
        self._last_run = now
        return True
