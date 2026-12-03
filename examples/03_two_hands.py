"""Two-hand control: right hand moves the cursor, left hand drags.

Shows how actions can filter by handedness using the `hand` in ActionContext.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hand_gesture import Action, ActionContext, Config, GestureController
from hand_gesture.actions import DragAction, MoveCursorAction
from hand_gesture.camera import CameraConfig
from hand_gesture.input import NullInputBackend
from hand_gesture.tracker import TrackerConfig


class ForHand(Action):
    """Only run the wrapped action for one hand."""

    def __init__(self, handedness: str, action: Action):
        self.handedness = handedness.lower()
        self.action = action

    def execute(self, ctx: ActionContext) -> None:
        if ctx.hand.handedness.lower() == self.handedness:
            self.action.execute(ctx)

    def release(self, ctx: ActionContext = None) -> None:
        self.action.release(ctx)

    def shutdown(self) -> None:
        self.action.shutdown()


config = Config.for_profile("debug")
config.camera = CameraConfig(index=0)
config.tracker = TrackerConfig(num_hands=2)  # enable two-hand tracking
config.bindings = {}

with GestureController(config, backend=NullInputBackend()) as controller:
    controller.actions = {
        "POINT": [ForHand("Right", MoveCursorAction(smoothing=0.5))],
        "PINCH": [ForHand("Left", DragAction("left"))],
    }
    controller.run()
