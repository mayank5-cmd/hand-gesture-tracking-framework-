"""Cursor-related actions."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from .base import Action, ActionContext, ThrottledAction


class MoveCursorAction(Action):
    """Map a normalized gesture point onto the screen with smoothing."""

    name = "cursor.move"

    def __init__(self, smoothing: float = 0.4, invert_x: bool = False, gain: float = 1.0):
        self.smoothing = max(0.0, min(1.0, smoothing))
        self.invert_x = invert_x
        self.gain = max(0.1, gain)
        self._positions: Dict[str, Tuple[float, float]] = {}

    def execute(self, ctx: ActionContext) -> None:
        point = ctx.point
        if point is None:
            return
        w, h = ctx.backend.get_screen_size()
        nx, ny = float(point[0]), float(point[1])
        if self.invert_x:
            nx = 1.0 - nx
        # Expand movement around the centre so the whole screen is reachable.
        nx = 0.5 + (nx - 0.5) * self.gain
        ny = 0.5 + (ny - 0.5) * self.gain
        tx, ty = nx * w, ny * h

        key = ctx.hand.key
        previous = self._positions.get(key)
        if previous is None:
            x, y = tx, ty
        else:
            a = self.smoothing
            x = a * tx + (1.0 - a) * previous[0]
            y = a * ty + (1.0 - a) * previous[1]
        self._positions[key] = (x, y)
        ctx.backend.move_to(x, y)

    def release(self, ctx: Optional[ActionContext] = None) -> None:
        if ctx is not None:
            self._positions.pop(ctx.hand.key, None)


class ClickAction(Action):
    """Click a mouse button (one or more times)."""

    name = "cursor.click"

    def __init__(self, button: str = "left", count: int = 1):
        self.button = button
        self.count = count

    def execute(self, ctx: ActionContext) -> None:
        ctx.backend.click(self.button, self.count)


class DragAction(Action):
    """Hold a mouse button while a continuous gesture (pinch) is active."""

    name = "cursor.drag"

    def __init__(self, button: str = "left"):
        self.button = button
        self._pressed: set[str] = set()

    def execute(self, ctx: ActionContext) -> None:
        key = ctx.hand.key
        if key not in self._pressed:
            ctx.backend.mouse_down(self.button)
            self._pressed.add(key)

    def release(self, ctx: Optional[ActionContext] = None) -> None:
        key = ctx.hand.key if ctx is not None else None
        keys = [key] if key is not None else list(self._pressed)
        for k in keys:
            if k in self._pressed:
                ctx.backend.mouse_up(self.button) if ctx is not None else None
                self._pressed.discard(k)

    def shutdown(self) -> None:
        self._pressed.clear()


class ScrollAction(ThrottledAction):
    """Scroll by a fixed number of notches, throttled for continuous gestures."""

    name = "cursor.scroll"

    def __init__(self, amount: int = 3, interval: float = 0.12):
        super().__init__(interval)
        self.amount = amount

    def execute(self, ctx: ActionContext) -> None:
        if self.ready():
            ctx.backend.scroll(self.amount)


class LogAction(Action):
    """Print events (useful in debug mode without a real backend)."""

    name = "log"

    def execute(self, ctx: ActionContext) -> None:
        data = {k: v for k, v in ctx.event.data.items() if k != "point"}
        print(f"[{ctx.event.name}] hand={ctx.hand.handedness} {data}")
