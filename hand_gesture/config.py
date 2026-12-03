"""Configuration and ready-made control profiles."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union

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
    "SWIPE_UP": ["system:alt_tab"],
    "SWIPE_DOWN": ["system:show_desktop"],
}

PRESENTATION_BINDINGS: Dict[str, List[str]] = {
    "POINT": ["cursor.move"],
    "PINCH": ["cursor.click:left"],
    "FIST": ["key:b"],              # black screen
    "OPEN_PALM": ["key:esc"],
    "SWIPE_LEFT": ["key:page_up"],
    "SWIPE_RIGHT": ["key:page_down"],
    "SWIPE_UP": ["system:alt_tab"],
    "SWIPE_DOWN": ["key:esc"],
    "THUMBS_UP": ["key:page_up"],
    "THUMBS_DOWN": ["key:page_down"],
    "DWELL_CLICK": ["cursor.click:left"],
    "BOTH_FISTS": ["key:esc"],
    "BOTH_PALMS": ["key:b"],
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

_ALL_NAMES = [g.name for g in default_gestures()] + ["BOTH_FISTS", "BOTH_PALMS"]
DEBUG_BINDINGS: Dict[str, List[str]] = {name: ["log"] for name in _ALL_NAMES}

PROFILES: Dict[str, Dict[str, List[str]]] = {
    "cursor": CURSOR_BINDINGS,
    "presentation": PRESENTATION_BINDINGS,
    "media": MEDIA_BINDINGS,
    "debug": DEBUG_BINDINGS,
}


@dataclass
class RecognizerConfig:
    confirm_frames: int = 3       # frames needed to confirm a gesture
    cooldown: float = 0.30        # min seconds between discrete triggers
    release_frames: int = 2       # missed frames tolerated before release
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
    log_events: Optional[str] = None  # CSV path for event logging
    show_stats: bool = False          # print gesture counts on exit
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

    # -- JSON persistence ---------------------------------------------------
    def to_dict(self) -> dict:
        """Serialize the whole configuration (safe for ``json.dumps``)."""
        tracker = asdict(self.tracker)
        tracker["model_path"] = str(self.tracker.model_path)
        return {
            "camera": asdict(self.camera),
            "tracker": tracker,
            "recognizer": asdict(self.recognizer),
            "backend": self.backend,
            "smoothing": self.smoothing,
            "cursor_gain": self.cursor_gain,
            "show_window": self.show_window,
            "max_fps": self.max_fps,
            "profile": self.profile,
            "log_events": self.log_events,
            "show_stats": self.show_stats,
            "bindings": {k: list(v) for k, v in self.bindings.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        """Build a config from a (possibly partial) dictionary."""
        base = cls()
        camera = CameraConfig(**{**asdict(base.camera), **data.get("camera", {})})
        tracker_data = {**asdict(base.tracker), **data.get("tracker", {})}
        tracker_data["model_path"] = str(tracker_data["model_path"])
        tracker = TrackerConfig(**tracker_data)
        recognizer = RecognizerConfig(
            **{**asdict(base.recognizer), **data.get("recognizer", {})}
        )
        return cls(
            camera=camera,
            tracker=tracker,
            recognizer=recognizer,
            backend=data.get("backend", base.backend),
            smoothing=data.get("smoothing", base.smoothing),
            cursor_gain=data.get("cursor_gain", base.cursor_gain),
            show_window=data.get("show_window", base.show_window),
            max_fps=data.get("max_fps", base.max_fps),
            profile=data.get("profile", base.profile),
            log_events=data.get("log_events", base.log_events),
            show_stats=data.get("show_stats", base.show_stats),
            bindings={
                k: list(v)
                for k, v in data.get("bindings", base.bindings).items()
            },
        )

    def to_json(self, path: Union[str, Path]) -> Path:
        path = Path(path)
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return path

    @classmethod
    def from_json(cls, path: Union[str, Path]) -> "Config":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
