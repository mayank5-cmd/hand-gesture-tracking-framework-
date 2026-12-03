"""hand_gesture: a modular hand-gesture control framework.

High level pipeline:

    Camera -> HandTracker -> GestureRecognizer -> Actions -> InputBackend

Every stage is replaceable, so you can add your own gestures, actions or
input backends without touching the others.
"""

from .config import Config, DEFAULT_MODEL_PATH, PROFILES
from .hand import Hand
from .tracker import HandTracker
from .camera import Camera
from .gestures import (
    Gesture,
    GestureResult,
    GestureMode,
    GestureEvent,
    GestureRecognizer,
    BUILTIN_GESTURES,
)
from .actions import Action, ActionContext, build_action, resolve_bindings
from .app import GestureController

__all__ = [
    "Config",
    "DEFAULT_MODEL_PATH",
    "PROFILES",
    "Hand",
    "HandTracker",
    "Camera",
    "Gesture",
    "GestureResult",
    "GestureMode",
    "GestureEvent",
    "GestureRecognizer",
    "BUILTIN_GESTURES",
    "Action",
    "ActionContext",
    "build_action",
    "resolve_bindings",
    "GestureController",
]
