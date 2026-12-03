#!/usr/bin/env python
"""Command line entry point for the hand gesture framework."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from hand_gesture import Config, GestureController
from hand_gesture.config import PROFILES
from hand_gesture.gestures import default_combos, default_gestures
from hand_gesture.tracker import DEFAULT_MODEL_PATH

DESCRIPTIONS = {
    "PINCH": "thumb + index together (hold to drag)",
    "POINT": "index finger up (steer the cursor)",
    "OPEN_PALM": "all fingers spread (release / pause)",
    "FIST": "closed hand (click / confirm)",
    "VICTORY": "peace sign (double click)",
    "OK_SIGN": "thumb + index circle, other fingers up",
    "THUMBS_UP": "thumbs up (hold to scroll / page up)",
    "THUMBS_DOWN": "thumbs down (hold to scroll / page down)",
    "DWELL_CLICK": "hold the pointed index finger still to click",
    "SWIPE_LEFT": "swipe hand left",
    "SWIPE_RIGHT": "swipe hand right",
    "SWIPE_UP": "swipe hand up",
    "SWIPE_DOWN": "swipe hand down",
    "BOTH_FISTS": "two closed hands at once (combo)",
    "BOTH_PALMS": "two open hands at once (combo)",
}

ACTION_SPECS = {
    "cursor.move": "steer the cursor with the gesture point",
    "cursor.click:left": "left click",
    "cursor.double_click": "double click",
    "cursor.right_click": "right click",
    "cursor.drag": "hold the mouse button while active",
    "cursor.scroll:N": "scroll N notches (negative = down)",
    "key:MOD+KEY": "keyboard chord, e.g. alt+left, ctrl+s, page_down",
    "type:TEXT": "type literal text",
    "system:COMMAND": "alt_tab, show_desktop, minimize, maximize, screenshot, lock, ...",
    "sound:FREQ,DUR": "short audio cue on trigger",
    "log": "print the event",
    "none": "do nothing",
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
    p.add_argument("--config", help="load a JSON config file")
    p.add_argument("--save-config", help="write the effective config to JSON and exit")
    p.add_argument("--no-window", action="store_true", help="hide the debug camera window")
    p.add_argument("--dry-run", action="store_true", help="log actions instead of controlling the OS")
    p.add_argument("--demo", action="store_true", help="debug profile + dry run: see what is detected")
    p.add_argument("--sound", action="store_true", help="beep on every triggered gesture")
    p.add_argument("--log-events", help="save gesture events to a CSV file")
    p.add_argument("--stats", action="store_true", help="print gesture counts on exit")
    p.add_argument("--num-hands", type=int, default=1, help="max hands to track (default: 1)")
    p.add_argument("--width", type=int, default=1280, help="camera frame width (default: 1280)")
    p.add_argument("--height", type=int, default=720, help="camera frame height (default: 720)")
    p.add_argument("--smoothing", type=float, default=0.4, help="cursor smoothing 0..1 (default: 0.4)")
    p.add_argument("--gain", type=float, default=1.2, help="cursor movement gain (default: 1.2)")
    p.add_argument("--confirm-frames", type=int, default=3, help="frames needed to confirm a gesture")
    p.add_argument("--release-frames", type=int, default=2, help="missed frames tolerated before release")
    p.add_argument("--no-landmark-smoothing", action="store_true", help="disable One Euro landmark smoothing")
    p.add_argument("--min-cutoff", type=float, default=1.0, help="landmark filter min cutoff (lower = steadier)")
    p.add_argument("--beta", type=float, default=0.05, help="landmark filter speed response")
    p.add_argument("--list-gestures", action="store_true", help="print all gestures and exit")
    p.add_argument("--list-actions", action="store_true", help="print all action specs and exit")
    p.add_argument("--list-profiles", action="store_true", help="print built-in profiles and exit")
    p.add_argument("--smoke-test", action="store_true", help="verify setup without running the camera loop")
    return p


def main(argv=None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(raw)
    given = {a.split("=")[0] for a in raw if a.startswith("--")}

    if args.list_gestures:
        print("Single-hand gestures:")
        for g in default_gestures():
            print(f"  {g.name:14s} {DESCRIPTIONS.get(g.name, '')}")
        print("Multi-hand combos:")
        for c in default_combos():
            print(f"  {c.name:14s} {DESCRIPTIONS.get(c.name, '')}")
        return 0

    if args.list_actions:
        print("Action specs:")
        for spec, desc in ACTION_SPECS.items():
            print(f"  {spec:22s} {desc}")
        return 0

    if args.list_profiles:
        for name, bindings in PROFILES.items():
            print(f"{name}:")
            for gesture, specs in bindings.items():
                print(f"  {gesture:14s} -> {', '.join(specs)}")
        return 0

    if args.smoke_test:
        print(f"Python: {sys.version.split()[0]}")
        model = Path(args.model)
        print(f"Model: {model} ({'found' if model.exists() else 'MISSING'})")
        from hand_gesture.gestures import GestureRecognizer

        recognizer = GestureRecognizer()
        print(f"Gestures: {', '.join(recognizer.names)}")
        print(f"Combos:   {', '.join(c.name for c in recognizer.combos)}")
        print(f"Profiles: {', '.join(PROFILES)}")
        print("Smoke test OK")
        return 0 if model.exists() else 1

    # -- build the effective configuration ----------------------------------
    if args.demo:
        config = Config.for_profile("debug")
        config.backend = "null"
    elif "--config" in given:
        config = Config.from_json(args.config)
    else:
        config = Config.for_profile(args.profile)
    if args.profile != "cursor" and not args.demo and "--config" not in given:
        config = Config.for_profile(args.profile)

    if "--camera" in given:
        config.camera.index = args.camera
    if "--width" in given:
        config.camera.width = args.width
    if "--height" in given:
        config.camera.height = args.height
    if "--model" in given:
        config.tracker.model_path = args.model
    if "--num-hands" in given:
        config.tracker.num_hands = args.num_hands
    if "--no-landmark-smoothing" in given:
        config.tracker.smooth_landmarks = False
    if "--min-cutoff" in given:
        config.tracker.min_cutoff = args.min_cutoff
    if "--beta" in given:
        config.tracker.beta = args.beta
    if "--confirm-frames" in given:
        config.recognizer.confirm_frames = args.confirm_frames
    if "--release-frames" in given:
        config.recognizer.release_frames = args.release_frames
    if "--smoothing" in given:
        config.smoothing = args.smoothing
    if "--gain" in given:
        config.cursor_gain = args.gain
    if "--no-window" in given:
        config.show_window = False
    if "--log-events" in given:
        config.log_events = args.log_events
    if "--stats" in given:
        config.show_stats = True
    if args.dry_run or args.demo:
        config.backend = "null"
    elif "--backend" in given:
        config.backend = args.backend
    if args.sound:
        for gesture, specs in list(config.bindings.items()):
            cleaned = [s for s in specs if not str(s).startswith(("sound:", "beep:"))]
            config.bindings[gesture] = cleaned + ["sound:880,0.08"]

    if args.save_config:
        path = config.to_json(args.save_config)
        print(f"Config saved to {path}")
        return 0

    print(f"Profile: {config.profile}  |  backend: {config.backend}")
    print(f"Gestures bound: {len(config.bindings)}")
    try:
        with GestureController(config) as controller:
            controller.run()
    except KeyboardInterrupt:
        print("\nInterrupted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
