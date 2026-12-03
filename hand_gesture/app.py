"""The main application: camera -> tracking -> gestures -> actions."""

from __future__ import annotations

import csv
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from .actions import Action, ActionContext, resolve_bindings
from .camera import Camera
from .config import PROFILES, Config
from .gestures.base import GestureEvent, GestureMode
from .gestures.registry import GestureRecognizer
from .hand import Hand
from .input import create_backend
from .overlay import draw_overlay
from .tracker import HandTracker


@dataclass
class ProcessResult:
    """Output of processing one frame (handy for tests / custom apps)."""

    hands: Sequence[Hand]
    events: Sequence[GestureEvent]
    frame: np.ndarray


class GestureController:
    """End-to-end hand gesture controller.

    Runtime keys in the camera window:

    * ``q`` / ``Esc`` — quit
    * ``p`` — pause / resume gesture control
    * ``h`` — show / hide the landmark overlay
    * ``1`` / ``2`` / ``3`` / ``4`` — switch profile
      (cursor / presentation / media / debug)
    """

    def __init__(
        self,
        config: Optional[Config] = None,
        backend=None,
        tracker: Optional[HandTracker] = None,
        camera: Optional[Camera] = None,
        recognizer: Optional[GestureRecognizer] = None,
    ):
        self.config = config or Config()
        self.backend = backend or create_backend(self.config.backend)
        self.tracker = tracker or HandTracker(self.config.tracker)
        self.camera = camera or Camera(self.config.camera)

        if recognizer is None:
            names = self.config.recognizer.gestures
            kwargs = dict(
                confirm_frames=self.config.recognizer.confirm_frames,
                cooldown=self.config.recognizer.cooldown,
                release_frames=self.config.recognizer.release_frames,
            )
            self.recognizer = (
                GestureRecognizer.from_names(names, **kwargs)
                if names
                else GestureRecognizer(**kwargs)
            )
        else:
            self.recognizer = recognizer

        self.actions: Dict[str, List[Action]] = resolve_bindings(
            self.config.bindings,
            self.backend,
            smoothing=self.config.smoothing,
            gain=self.config.cursor_gain,
        )
        self._active: Dict[Tuple[str, str], ActionContext] = {}
        self._running = False
        self._fps = 0.0
        self.paused = False
        self._overlay_enabled = True
        self.stats: Counter = Counter()
        self._log_file = None
        self._log_writer = None
        if self.config.log_events:
            path = Path(self.config.log_events)
            path.parent.mkdir(parents=True, exist_ok=True)
            self._log_file = path.open("w", newline="", encoding="utf-8")
            self._log_writer = csv.writer(self._log_file)
            self._log_writer.writerow(["time", "gesture", "hand", "mode", "data"])

    # -- logging ------------------------------------------------------------
    def _record(self, event: GestureEvent) -> None:
        self.stats[event.name] += 1
        if self._log_writer is not None:
            data = {
                k: (tuple(round(v, 4) for v in value) if isinstance(value, (tuple, list)) else value)
                for k, value in event.data.items()
            }
            self._log_writer.writerow(
                [f"{event.timestamp:.4f}", event.name, event.hand.handedness,
                 event.mode.value, data]
            )

    # -- per-frame API ------------------------------------------------------
    def process_frame(self, frame: np.ndarray) -> ProcessResult:
        """Detect gestures in one BGR frame and dispatch their actions."""
        hands = self.tracker.detect(frame)
        events = self.recognizer.update(hands)

        current: Dict[Tuple[str, str], ActionContext] = {}
        for event in events:
            self._record(event)
            ctx = ActionContext(
                controller=self,
                event=event,
                hand=event.hand,
                backend=self.backend,
                frame=frame,
            )
            for action in self.actions.get(event.name, ()):
                action.execute(ctx)
            if event.mode == GestureMode.CONTINUOUS:
                current[(event.hand.key, event.name)] = ctx

        # A continuous gesture that disappeared must release held resources
        # (e.g. let go of the mouse button after a pinch).
        self._release_missing(current)
        self._active = current

        annotated = (
            draw_overlay(frame, hands, events, fps=self._fps)
            if self.config.show_window and self._overlay_enabled
            else frame
        )
        return ProcessResult(hands=hands, events=events, frame=annotated)

    def _release_missing(self, current: Dict[Tuple[str, str], ActionContext]) -> None:
        for key, ctx in self._active.items():
            if key not in current:
                for action in self.actions.get(key[1], ()):
                    action.release(ctx)

    def _release_all(self) -> None:
        self._release_missing({})
        self._active.clear()

    # -- runtime controls ---------------------------------------------------
    def toggle_pause(self) -> bool:
        """Pause or resume gesture control. Returns the new paused state."""
        self.paused = not self.paused
        if self.paused:
            self._release_all()
        self.recognizer.reset()
        self.tracker.reset()
        print("PAUSED - press P to resume" if self.paused else "RESUMED")
        return self.paused

    def toggle_overlay(self) -> bool:
        self._overlay_enabled = not self._overlay_enabled
        print("Overlay ON" if self._overlay_enabled else "Overlay OFF")
        return self._overlay_enabled

    def set_profile(self, name: str) -> None:
        """Switch control profile at runtime: cursor/presentation/media/debug."""
        name = name.lower()
        if name not in PROFILES:
            raise ValueError(f"Unknown profile {name!r}")
        self._release_all()
        for actions in self.actions.values():
            for action in actions:
                try:
                    action.shutdown()
                except Exception:
                    pass
        self.config.profile = name
        self.config.bindings = {k: list(v) for k, v in PROFILES[name].items()}
        self.actions = resolve_bindings(
            self.config.bindings,
            self.backend,
            smoothing=self.config.smoothing,
            gain=self.config.cursor_gain,
        )
        print(f"Profile: {name}")

    # -- blocking loop ------------------------------------------------------
    def run(self, window_name: str = "Hand Gesture Control") -> None:
        """Run until ``q``/``Esc`` is pressed or the loop is stopped."""
        self.camera.open()
        self._running = True
        last = time.perf_counter()
        print("Running. Keys: Q=quit  P=pause  H=overlay  1-4=profile")
        try:
            while self._running:
                ok, frame = self.camera.read()
                if not ok:
                    print("Camera frame unavailable; stopping.")
                    break

                now = time.perf_counter()
                dt = now - last
                last = now
                if dt > 0:
                    instant = 1.0 / dt
                    self._fps = instant if self._fps == 0 else self._fps * 0.9 + instant * 0.1

                if self.paused:
                    shown = (
                        draw_overlay(frame, [], [], fps=self._fps, extra_lines=["PAUSED - press P"])
                        if self.config.show_window
                        else frame
                    )
                else:
                    shown = self.process_frame(frame).frame

                if self.config.show_window:
                    cv2.imshow(window_name, shown)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), 27):
                        break
                    if key == ord("p"):
                        self.toggle_pause()
                    elif key == ord("h"):
                        self.toggle_overlay()
                    elif key in (ord("1"), ord("2"), ord("3"), ord("4")):
                        self.set_profile(("cursor", "presentation", "media", "debug")[key - ord("1")])
                if self.config.max_fps:
                    elapsed = time.perf_counter() - now
                    remaining = 1.0 / self.config.max_fps - elapsed
                    if remaining > 0:
                        time.sleep(remaining)
        finally:
            self.stop()

    def stop(self) -> None:
        """Stop the loop and release all held inputs and resources."""
        self._running = False
        self._release_all()
        for actions in self.actions.values():
            for action in actions:
                try:
                    action.shutdown()
                except Exception:
                    pass
        try:
            self.backend.shutdown()
        except Exception:
            pass
        if self._log_file is not None:
            self._log_file.close()
            self._log_file = None
            self._log_writer = None
        if self.config.show_stats and self.stats:
            print("Gesture counts:")
            for name, count in self.stats.most_common():
                print(f"  {name:14s} {count}")
        self.tracker.close()
        self.camera.release()
        if self.config.show_window:
            cv2.destroyAllWindows()

    def __enter__(self) -> "GestureController":
        return self

    def __exit__(self, *exc) -> None:
        self.stop()
