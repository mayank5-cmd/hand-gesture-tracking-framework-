#!/usr/bin/env python
"""Command line entry point for the hand gesture framework."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from hand_gesture import Config, GestureController
from hand_gesture.camera import CameraConfig
from hand_gesture.gestures import default_gestures
from hand_gesture.tracker import DEFAULT_MODEL_PATH, TrackerConfig

DESCRIPTIONS = {
    "PINCH": "thumb + index together (hold to drag)",
    "POINT": "index finger up (steer the cursor)",
    "OPEN_PALM": "all fingers spread (pause / release)",
    "FIST": "closed hand (click / confirm)",
    "VICTORY": "peace sign (double click)",
    "OK_SIGN": "thumb + index circle, other fingers up",
    "THUMBS_UP": "thumbs up (hold to scroll / page up)",
    "THUMBS_DOWN": "thumbs down (hold to scroll / page down)",
    "SWIPE_LEFT": "swipe hand left",
    "SWIPE_RIGHT": "swipe hand right",
    "SWIPE_UP": "swipe hand up",
    "SWIPE_DOWN": "swipe hand down",
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Control the cursor, keyboard and applications with hand gestures."
    )
    p.add_argument(
        "profile", nargs="?", default="cursor",
        help="control profile: cursor, presentation, media or debug (default: cursor)",
    )
    p.add_argument("--camera", type=int, default=0, help="camera index (default: 0)")
    p.add_argument("--model", default=str(DEFAULT_MODEL_PATH), help="path to hand_landmarker.task")
    p.add_argument("--backend", default="auto", help="input backend: auto, windows or null")
    p.add_argument("--no-window", action="store_true", help="hide the debug camera window")
    p.add_argument("--dry-run", action="store_true", help="log actions instead of controlling the OS")
    p.add_argument("--demo", action="store_true", help="debug profile + dry run: see what is detected")
    p.add_argument("--num-hands", type=int, default=1, help="max hands to track (default: 1)")
    p.add_argument("--smoothing", type=float, default=0.4, help="cursor smoothing 0..1 (default: 0.4)")
    p.add_argument("--gain", type=float, default=1.2, help="cursor movement gain (default: 1.2)")
    p.add_argument("--confirm-frames", type=int, default=2, help="frames needed to confirm a gesture")
    p.add_argument("--list-gestures", action="store_true", help="print all built-in gestures and exit")
    p.add_argument("--smoke-test", action="store_true", help="verify setup without running the camera loop")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_gestures:
        print("Built-in gestures:")
        for g in default_gestures():
            print(f"  {g.name:14s} {DESCRIPTIONS.get(g.name, '')}")
        return 0

    if args.smoke_test:
        print(f"Python: {sys.version.split()[0]}")
        model = Path(args.model)
        print(f"Model: {model} ({'found' if model.exists() else 'MISSING'})")
        from hand_gesture.input import NullInputBackend
        from hand_gesture.gestures import GestureRecognizer

        recognizer = GestureRecognizer()
        print(f"Recognizer gestures: {', '.join(recognizer.names)}")
        print(f"Input specs accepted: {sorted(Config().bindings)}")
        NullInputBackend().click("left")
        print("Smoke test OK")
        return 0 if model.exists() else 1

    profile = "debug" if args.demo else args.profile
    backend = "null" if (args.dry_run or args.demo) else args.backend
    config = Config.for_profile(
        profile,
        camera=CameraConfig(index=args.camera),
        tracker=TrackerConfig(model_path=args.model, num_hands=args.num_hands),
        recognizer=config_recognizer(args),
        backend=backend,
        smoothing=args.smoothing,
        cursor_gain=args.gain,
        show_window=not args.no_window,
    )

    print(f"Profile: {profile}  |  backend: {backend}")
    print(f"Bindings: {config.bindings}")
    try:
        with GestureController(config) as controller:
            controller.run()
    except KeyboardInterrupt:
        print("\nInterrupted.")
    return 0


def config_recognizer(args):
    from hand_gesture.config import RecognizerConfig

    return RecognizerConfig(confirm_frames=args.confirm_frames)


if __name__ == "__main__":
    raise SystemExit(main())
