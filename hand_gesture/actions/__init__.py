"""Actions: what happens when a gesture is recognized."""

from .base import Action, ActionContext, ThrottledAction
from .cursor import (
    MoveCursorAction,
    ClickAction,
    DragAction,
    ScrollAction,
    LogAction,
)
from .keyboard import KeyAction, TypeAction
from .feedback import BeepAction
from .system import SystemAction
from .factory import build_action, resolve_bindings

__all__ = [
    "Action",
    "ActionContext",
    "ThrottledAction",
    "MoveCursorAction",
    "ClickAction",
    "DragAction",
    "ScrollAction",
    "LogAction",
    "KeyAction",
    "TypeAction",
    "BeepAction",
    "SystemAction",
    "build_action",
    "resolve_bindings",
]
