"""Configuration and ready-made control profiles."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .camera import CameraConfig
from .gestures.builtin import default_gestures
from .tracker import DEFAULT_MODEL_PATH, TrackerConfig

# -- Gesture -> action bindings --------------------------------------------
CURSOR_BINDINGS: Dict[str, List[str]] = {
    "POINT": ["cursor.move"],
    "PINCH": ["cursor.drag"],
    "FIST": ["cursor.click:left"],
    "VICTORY": ["cursor.double_click"],
    "OK_SIGN": ["cursor.right_click"],
    "THUMBS_UP": ["cursor.scroll:2"],
    "THUMBS_DOWN": ["cursor.scroll:-2"],
    "SWIPE_LEFT": ["key:alt+left"],
    "SWIPE_RIGHT": ["key:alt+right"],
}

PRESENTATION_BINDINGS: Dict[str, List[str]] = {
    "POINT": ["cursor.move"],
    "PINCH": ["cursor.click:left"],
    "FIST": ["key:b"],              # black screen
    "OPEN_PALM": ["key:esc"],
    "SWIPE_LEFT": ["key:page_up"],
    "SWIPE_RIGHT": ["key:page_down"],
    "THUMBS_UP": ["key:page_up"],
    "THUMBS_DOWN": ["key:page_down"],
}

MEDIA_BINDINGS: Dict[str, List[str]] = {
    "POINT": ["cursor.move"],
    "PINCH": ["cursor.click:left"],
    "SWIPE_LEFT": ["key:media_prev"],
    "SWIPE_RIGHT": ["key:media_next"],
    "THUMBS_UP": ["key:volume_up"],
    "THUMBS_DOWN": ["key:volume_down"],
    "OK_SIGN": ["key:play_pause"],
}

_ALL_NAMES = [g.name for g in default_gestures()]
DEBUG_BINDINGS: Dict[str, List[str]] = {name: ["log"] for name in _ALL_NAMES}

PROFILES: Dict[str, Dict[str, List[str]]] = {
    "cursor": CURSOR_BINDINGS,
    "presentation": PRESENTATION_BINDINGS,
    "media": MEDIA_BINDINGS,
    "debug": DEBUG_BINDINGS,
}


@dataclass
class RecognizerConfig:
    confirm_frames: int = 2
    cooldown: float = 0.25
    gestures: Optional[List[str]] = None  # None = all built-ins


@dataclass
class Config:
    camera: CameraConfig = field(default_factory=CameraConfig)
    tracker: TrackerConfig = field(default_factory=TrackerConfig)
    recognizer: RecognizerConfig = field(default_factory=RecognizerConfig)
    backend: str = "auto"            # auto | windows | null
    smoothing: float = 0.4           # cursor exponential smoothing
    cursor_gain: float = 1.2          # expand hand motion to reach screen edges
    show_window: bool = True         # debug camera window with overlay
    max_fps: int = 0                 # 0 = uncapped
    profile: str = "cursor"
    bindings: Dict[str, List[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in CURSOR_BINDINGS.items()}
    )

    @classmethod
    def for_profile(cls, name: str = "cursor", **overrides) -> "Config":
        """Create a config pre-populated with a named profile's bindings."""
        name = name.lower()
        if name not in PROFILES:
            raise ValueError(
                f"Unknown profile {name!r}. Choose from: {', '.join(PROFILES)}"
            )
        cfg = cls(
            profile=name,
            bindings={k: list(v) for k, v in PROFILES[name].items()},
        )
        for key, value in overrides.items():
            setattr(cfg, key, value)
        return cfg

    def used_gesture_names(self) -> List[str]:
        """Gesture names that actually have an action bound (excluding 'none')."""
        names = set()
        for gesture, specs in self.bindings.items():
            if any(str(s).strip().lower() not in ("none", "no_action", "") for s in specs):
                names.add(gesture)
        if self.recognizer.gestures:
            names.update(self.recognizer.gestures)
        return sorted(names)
