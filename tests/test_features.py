"""Tests for combos, dwell click, JSON config and new actions."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_gestures import make_hand
from hand_gesture import Config, GestureRecognizer
from hand_gesture.actions import BeepAction, SystemAction, build_action
from hand_gesture.gestures import BothFistsGesture, DwellClickGesture
from hand_gesture.input import NullInputBackend


class DwellTests(unittest.TestCase):
    def test_still_index_triggers(self):
        gesture = DwellClickGesture(dwell_time=0.6)
        result = None
        for i in range(30):
            hand = make_hand(curled=("middle", "ring", "pinky"))
            hand.timestamp = i * 0.05
            result = gesture.detect(hand)
        self.assertTrue(result.active)
        self.assertIn("point", result.data)

    def test_moving_index_does_not_trigger(self):
        gesture = DwellClickGesture(dwell_time=0.6, max_speed=0.15)
        hand = make_hand(curled=("middle", "ring", "pinky"))
        result = None
        for i in range(30):
            hand.landmarks[8].x += 0.02  # cumulative motion
            hand.timestamp = i * 0.05
            result = gesture.detect(hand)
        self.assertFalse(result.active)


class ComboTests(unittest.TestCase):
    def test_both_fists(self):
        recognizer = GestureRecognizer(
            gestures=[], combos=[BothFistsGesture()], confirm_frames=2
        )
        left = make_hand(curled=("index", "middle", "ring", "pinky"))
        left.handedness = "Left"
        right = make_hand(curled=("index", "middle", "ring", "pinky"))
        right.handedness = "Right"
        self.assertEqual(recognizer.update([left, right], now=1.0), [])
        events = recognizer.update([left, right], now=1.01)
        self.assertEqual([e.name for e in events], ["BOTH_FISTS"])

    def test_single_hand_does_not_trigger(self):
        recognizer = GestureRecognizer(
            gestures=[], combos=[BothFistsGesture()], confirm_frames=2
        )
        fist = make_hand(curled=("index", "middle", "ring", "pinky"))
        recognizer.update([fist], now=1.0)
        self.assertEqual(recognizer.update([fist], now=1.01), [])


class ConfigTests(unittest.TestCase):
    def test_json_round_trip(self):
        config = Config.for_profile("presentation")
        config.recognizer.confirm_frames = 7
        config.bindings["FIST"] = ["key:ctrl+s"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            config.to_json(path)
            loaded = Config.from_json(path)
        self.assertEqual(loaded.profile, "presentation")
        self.assertEqual(loaded.recognizer.confirm_frames, 7)
        self.assertEqual(loaded.bindings["FIST"], ["key:ctrl+s"])
        self.assertEqual(loaded.camera.width, 1280)

    def test_partial_dict(self):
        loaded = Config.from_dict({"profile": "media", "smoothing": 0.9})
        self.assertEqual(loaded.profile, "media")
        self.assertEqual(loaded.smoothing, 0.9)
        self.assertEqual(loaded.camera.height, 720)


class ActionTests(unittest.TestCase):
    def test_system_action(self):
        backend = NullInputBackend()
        action = build_action("system:alt_tab", backend)
        self.assertIsInstance(action, SystemAction)
        ctx = type("Ctx", (), {"backend": backend})()
        action.execute(ctx)
        self.assertIn("key_down(alt)", backend.log)
        self.assertIn("key_down(tab)", backend.log)
        self.assertIn("key_up(tab)", backend.log)
        self.assertIn("key_up(alt)", backend.log)

    def test_sound_action(self):
        action = build_action("sound:660,0.05", NullInputBackend())
        self.assertIsInstance(action, BeepAction)
        self.assertEqual(action.frequency, 660.0)
        self.assertEqual(action.duration, 0.05)

    def test_unknown_system_action(self):
        with self.assertRaises(ValueError):
            build_action("system:not_a_command", NullInputBackend())


if __name__ == "__main__":
    unittest.main()
