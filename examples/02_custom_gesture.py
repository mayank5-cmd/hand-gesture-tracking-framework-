"""Define a custom gesture and bind it to a custom action.

Three extended fingers (index + middle + ring) print a message.
Swap the PrintAction for KeyAction("ctrl+s") to do something real.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hand_gesture import (
    Action,
    ActionContext,
    Config,
    Gesture,
    GestureController,
    GestureMode,
    GestureRecognizer,
    GestureResult,
)
from hand_gesture.input import NullInputBackend


class ThreeFingers(Gesture):
    name = "THREE_FINGERS"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 8

    def detect(self, hand):
        ext = hand.extended
        active = ext["index"] and ext["middle"] and ext["ring"] and not ext["pinky"]
        return GestureResult(active=active)


class PrintAction(Action):
    def execute(self, ctx: ActionContext) -> None:
        print(f"Three fingers detected on the {ctx.hand.handedness} hand!")


config = Config.for_profile("debug")  # keeps the debug overlay
config.bindings = {}                   # we wire the action manually

recognizer = GestureRecognizer([ThreeFingers()])
with GestureController(
    config,
    backend=NullInputBackend(),
    recognizer=recognizer,
) as controller:
    controller.actions = {"THREE_FINGERS": [PrintAction()]}
    controller.run()
