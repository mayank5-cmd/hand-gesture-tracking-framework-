"""Turn human-readable binding specs into action instances.

Spec syntax::

    cursor.move
    cursor.click:left
    cursor.double_click
    cursor.drag
    cursor.scroll:3        # notches, negative scrolls down
    key:alt+left
    key:page_down
    type:hello
    system:alt_tab
    sound:880,0.08
    log
    none
"""

from __future__ import annotations

from typing import Dict, Iterable, List

from ..input.base import InputBackend
from .base import Action
from .cursor import ClickAction, DragAction, LogAction, MoveCursorAction, ScrollAction
from .feedback import BeepAction
from .keyboard import KeyAction, TypeAction
from .system import SystemAction


class NoAction(Action):
    name = "none"

    def execute(self, ctx) -> None:
        pass


def build_action(spec: str, backend: InputBackend, smoothing: float = 0.4, gain: float = 1.0) -> Action:
    """Create one action from a spec string."""
    text = str(spec).strip()
    name, sep, arg = text.partition(":")
    name = name.strip().lower()
    arg = arg.strip() if sep else ""

    if name in ("none", "no_action", ""):
        return NoAction()
    if name in ("cursor.move", "move", "move_cursor"):
        return MoveCursorAction(smoothing=smoothing, gain=gain)
    if name in ("cursor.click", "click"):
        return ClickAction(button=arg or "left")
    if name in ("cursor.double_click", "double_click"):
        return ClickAction(button=arg or "left", count=2)
    if name in ("cursor.right_click", "right_click"):
        return ClickAction(button="right")
    if name in ("cursor.middle_click", "middle_click"):
        return ClickAction(button="middle")
    if name in ("cursor.drag", "drag"):
        return DragAction(button=arg or "left")
    if name in ("cursor.scroll", "scroll"):
        try:
            amount = int(arg) if arg else 3
        except ValueError as exc:
            raise ValueError(f"Invalid scroll amount in {spec!r}") from exc
        return ScrollAction(amount=amount)
    if name == "key":
        return KeyAction(arg)
    if name == "type":
        return TypeAction(arg)
    if name == "log":
        return LogAction()
    if name in ("sound", "beep"):
        parts = [p.strip() for p in arg.split(",") if p.strip()]
        try:
            frequency = float(parts[0]) if parts else 880.0
            duration = float(parts[1]) if len(parts) > 1 else 0.08
        except ValueError as exc:
            raise ValueError(f"Invalid sound spec: {spec!r}") from exc
        return BeepAction(frequency=frequency, duration=duration)
    if name == "system":
        return SystemAction(arg)
    raise ValueError(f"Unknown action spec: {spec!r}")


def resolve_bindings(
    bindings: Dict[str, Iterable[str]],
    backend: InputBackend,
    smoothing: float = 0.4,
    gain: float = 1.0,
) -> Dict[str, List[Action]]:
    """Build a ``{gesture_name: [Action, ...]}`` map from a bindings dict."""
    return {
        gesture: [build_action(spec, backend, smoothing=smoothing, gain=gain) for spec in specs]
        for gesture, specs in bindings.items()
    }
