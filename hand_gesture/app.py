"""The main application: camera -> tracking -> gestures -> actions."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from .actions import Action, ActionContext, resolve_bindings
from .camera import Camera
from .config import Config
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

    Example::

        from hand_gesture import GestureController, Config

        controller = GestureController(Config.for_profile("cursor"))
        controller.run()          # press Q to quit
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

    # -- per-frame API ------------------------------------------------------
    def process_frame(self, frame: np.ndarray) -> ProcessResult:
        """Detect gestures in one BGR frame and dispatch their actions."""
        hands = self.tracker.detect(frame)
        events = self.recognizer.update(hands)

        current: Dict[Tuple[str, str], ActionContext] = {}
        for event in events:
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
        for key, ctx in self._active.items():
            if key not in current:
                for action in self.actions.get(key[1], ()):
                    action.release(ctx)
        self._active = current

        annotated = (
            draw_overlay(frame, hands, events, fps=self._fps)
            if self.config.show_window
            else frame
        )
        return ProcessResult(hands=hands, events=events, frame=annotated)

    # -- blocking loop ------------------------------------------------------
    def run(self, window_name: str = "Hand Gesture Control") -> None:
        """Run until ``q``/``Esc`` is pressed or the loop is stopped."""
        self.camera.open()
        self._running = True
        last = time.perf_counter()
        print("Hand gesture control running. Press 'q' or Esc in the window to quit.")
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

                result = self.process_frame(frame)
                if self.config.show_window:
                    cv2.imshow(window_name, result.frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), 27):
                        break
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
        self.tracker.close()
        self.camera.release()
        if self.config.show_window:
            cv2.destroyAllWindows()

    def __enter__(self) -> "GestureController":
        return self

    def __exit__(self, *exc) -> None:
        self.stop()
