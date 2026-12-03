"""Synthetic-landmark tests: no camera or model required."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hand_gesture import GestureRecognizer
from hand_gesture.gestures.builtin import (
    FistGesture,
    OpenPalmGesture,
    PinchGesture,
    PointGesture,
    ThumbsUpGesture,
    VictoryGesture,
)
from hand_gesture.hand import Hand

# Wrist, thumb(4), index(4), middle(4), ring(4), pinky(4)
OPEN = [
    (0.50, 0.90),
    (0.42, 0.82), (0.36, 0.74), (0.31, 0.67), (0.26, 0.62),
    (0.46, 0.73), (0.45, 0.60), (0.44, 0.50), (0.43, 0.42),
    (0.50, 0.71), (0.50, 0.58), (0.50, 0.47), (0.50, 0.39),
    (0.54, 0.72), (0.55, 0.61), (0.56, 0.52), (0.57, 0.45),
    (0.58, 0.76), (0.61, 0.67), (0.63, 0.59), (0.65, 0.53),
]

# Replacement PIP/DIP/TIP positions when a finger is curled into the palm.
CURL = {
    "index": ((0.46, 0.68), (0.47, 0.71), (0.47, 0.75)),
    "middle": ((0.50, 0.66), (0.51, 0.70), (0.51, 0.75)),
    "ring": ((0.54, 0.67), (0.55, 0.71), (0.55, 0.76)),
    "pinky": ((0.58, 0.71), (0.59, 0.75), (0.59, 0.79)),
}
RANGES = {"index": (6, 7, 8), "middle": (10, 11, 12),
          "ring": (14, 15, 16), "pinky": (18, 19, 20)}


def make_hand(curled=(), pinch=False):
    points = list(OPEN)
    for finger in curled:
        for index, (x, y) in zip(RANGES[finger], CURL[finger]):
            points[index] = (x, y)
    if pinch:
        points[4] = (0.42, 0.55)
        points[8] = (0.42, 0.55)
    landmarks = [SimpleNamespace(x=x, y=y, z=0.0) for x, y in points]
    return Hand(landmarks=landmarks, handedness="Right", handedness_score=0.99)


class GestureTests(unittest.TestCase):
    def test_open_palm(self):
        hand = make_hand()
        self.assertTrue(all(hand.extended.values()))
        self.assertTrue(OpenPalmGesture().detect(hand).active)

    def test_fist(self):
        hand = make_hand(curled=("index", "middle", "ring", "pinky"))
        self.assertEqual(hand.extended_count, 0)
        self.assertTrue(FistGesture().detect(hand).active)

    def test_point(self):
        hand = make_hand(curled=("middle", "ring", "pinky"))
        result = PointGesture().detect(hand)
        self.assertTrue(result.active)
        self.assertIn("point", result.data)

    def test_victory(self):
        hand = make_hand(curled=("ring", "pinky"))
        self.assertTrue(VictoryGesture().detect(hand).active)

    def test_pinch(self):
        hand = make_hand(curled=("middle", "ring", "pinky"), pinch=True)
        self.assertLess(hand.pinch, 0.35)
        self.assertTrue(PinchGesture().detect(hand).active)

    def test_thumbs_up(self):
        hand = make_hand(curled=("index", "middle", "ring", "pinky"))
        self.assertTrue(ThumbsUpGesture().detect(hand).active)


class RecognizerTests(unittest.TestCase):
    def test_debounce_and_single_fire(self):
        recognizer = GestureRecognizer([FistGesture()], confirm_frames=2, cooldown=0.25)
        fist = make_hand(curled=("index", "middle", "ring", "pinky"))
        self.assertEqual(recognizer.update([fist], now=1.0), [])
        events = recognizer.update([fist], now=1.01)
        self.assertEqual([e.name for e in events], ["FIST"])
        self.assertEqual(recognizer.update([fist], now=1.02), [])  # no spam

        recognizer.update([make_hand()], now=1.10)  # 1 missed frame: still held
        recognizer.update([make_hand()], now=1.15)  # released after 2 missed frames
        self.assertEqual(recognizer.update([fist], now=1.40), [])
        self.assertEqual([e.name for e in recognizer.update([fist], now=1.41)], ["FIST"])

    def test_priority_resolves_conflict(self):
        recognizer = GestureRecognizer([FistGesture(), ThumbsUpGesture()])
        hand = make_hand(curled=("index", "middle", "ring", "pinky"))
        recognizer.update([hand], now=1.0)
        events = recognizer.update([hand], now=1.01)
        self.assertEqual([e.name for e in events], ["THUMBS_UP"])


if __name__ == "__main__":
    unittest.main()
