"""One-shot system / window management actions (built from keyboard chords)."""

from __future__ import annotations

from .base import Action, ActionContext
from .keyboard import KeyAction

SYSTEM_KEYS = {
    "alt_tab": ("alt+tab",),
    "switch_window": ("alt+tab",),
    "show_desktop": ("win+d",),
    "minimize": ("win+down",),
    "maximize": ("win+up",),
    "close_window": ("alt+f4",),
    "task_manager": ("ctrl+shift+esc",),
    "screenshot": ("win+shift+s",),
    "lock": ("win+l",),
    "refresh": ("f5",),
}


class SystemAction(Action):
    """Run a named sequence of keyboard chords, e.g. ``system:alt_tab``."""

    name = "system"

    def __init__(self, command: str):
        command = command.strip().lower()
        if command not in SYSTEM_KEYS:
            raise ValueError(
                f"Unknown system action {command!r}. "
                f"Available: {', '.join(SYSTEM_KEYS)}"
            )
        self.command = command
        self._keys = [KeyAction(spec) for spec in SYSTEM_KEYS[command]]

    def execute(self, ctx: ActionContext) -> None:
        for key_action in self._keys:
            key_action.execute(ctx)
