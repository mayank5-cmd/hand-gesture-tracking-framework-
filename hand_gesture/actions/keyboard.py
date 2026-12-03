"""Keyboard actions, including modifier combinations."""

from __future__ import annotations

from .base import Action, ActionContext, ThrottledAction


class KeyAction(Action):
    """Press a key or a chord, e.g. ``alt+left`` or ``ctrl+shift+tab``.

    The spec string is parsed once at construction time.
    """

    name = "key"

    def __init__(self, spec: str, interval: float = 0.0):
        parts = [p.strip().lower() for p in str(spec).split("+") if p.strip()]
        if not parts:
            raise ValueError("Empty key specification")
        self.modifiers = parts[:-1]
        self.key = parts[-1]
        self._throttle = ThrottledAction(interval) if interval > 0 else None

    def execute(self, ctx: ActionContext) -> None:
        if self._throttle is not None and not self._throttle.ready():
            return
        for mod in self.modifiers:
            ctx.backend.key_down(mod)
        try:
            ctx.backend.key_press(self.key)
        finally:
            for mod in reversed(self.modifiers):
                ctx.backend.key_up(mod)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<KeyAction {'+'.join(self.modifiers + [self.key])}>"


class TypeAction(Action):
    """Type a literal string of text."""

    name = "type"

    def __init__(self, text: str):
        self.text = text

    def execute(self, ctx: ActionContext) -> None:
        ctx.backend.type_text(self.text)
