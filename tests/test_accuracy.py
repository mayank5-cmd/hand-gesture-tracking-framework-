"""Tests for the accuracy/stability features."""

import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_gestures import make_hand
from hand_gesture import GestureRecognizer, geometry as geo
from hand_gesture.filters import OneEuroFilter
from hand_gesture.gestures.builtin import PinchGesture
from hand_gesture.gestures.hysteresis import Hysteresis
from hand_gesture.hand import Hand


def rotate_hand(hand, degrees):
    cx, cy = hand.point(geo.WRIST)
    a = math.radians(degrees)
    cos_a, sin_a = math.cos(a), math.sin(a)
    landmarks = []
    for lm in hand.landmarks:
        dx, dy = lm.x - cx, lm.y - cy
        landmarks.append(SimpleNamespace(
            x=cx + dx * cos_a - dy * sin_a,
            y=cy + dx * sin_a + dy * cos_a,
            z=0.0,
        ))
    return Hand(landmarks=landmarks, handedness=hand.handedness)


class FilterTests(unittest.TestCase):
    def test_noisy_constant_converges(self):
        flt = OneEuroFilter(min_cutoff=1.0, beta=0.05)
        values = []
        for i in range(60):
            noise = 0.02 if i % 2 else -0.02
            values.append(flt(0.5 + noise, 1.0 / 30.0))
        self.assertLess(abs(values[-1] - 0.5), 0.01)
        self.assertLess(max(values), 0.55)
        self.assertGreater(min(values), 0.45)

    def test_step_response(self):
        flt = OneEuroFilter(min_cutoff=1.0, beta=0.05)
        for _ in range(10):
            flt(0.0, 1.0 / 30.0)
        self.assertGreater(flt(1.0, 1.0 / 30.0), 0.05)


class HysteresisTests(unittest.TestCase):
    def test_dead_band(self):
        h = Hysteresis(on=0.3, off=0.5)
        self.assertFalse(h("hand", 0.4))
        self.assertTrue(h("hand", 0.3))
        self.assertTrue(h("hand", 0.4))   # stays active inside the band
        self.assertFalse(h("hand", 0.5))
        self.assertFalse(h("hand", 0.4))  # stays inactive inside the band


class RotationTests(unittest.TestCase):
    def test_open_hand_stays_open_when_rotated(self):
        hand = make_hand()
        for angle in (30, -45, 90):
            rotated = rotate_hand(hand, angle)
            self.assertTrue(all(rotated.extended.values()), f"failed at {angle} degrees")

    def test_fist_stays_closed_when_rotated(self):
        hand = make_hand(curled=("index", "middle", "ring", "pinky"))
        for angle in (30, -45, 90):
            rotated = rotate_hand(hand, angle)
            self.assertEqual(rotated.extended_count, 0, f"failed at {angle} degrees")


class DropoutTests(unittest.TestCase):
    def test_continuous_gesture_survives_one_dropout(self):
        recognizer = GestureRecognizer([PinchGesture()], confirm_frames=2, release_frames=2)
        pinched = make_hand(curled=("middle", "ring", "pinky"), pinch=True)
        open_hand = make_hand()
        recognizer.update([pinched], now=1.0)
        self.assertEqual([e.name for e in recognizer.update([pinched], now=1.01)], ["PINCH"])
        self.assertEqual([e.name for e in recognizer.update([open_hand], now=1.02)], ["PINCH"])
        self.assertEqual(recognizer.update([open_hand], now=1.03), [])


if __name__ == "__main__":
    unittest.main()
