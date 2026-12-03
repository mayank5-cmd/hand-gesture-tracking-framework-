"""Air canvas: pinch in the air to draw with your hand.

Keys in the canvas window: C = clear, S = save PNG, Q = quit.

Usage:  .venv\Scripts\python.exe examples/04_air_canvas.py
"""

import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hand_gesture import Config, GestureController, GestureRecognizer
from hand_gesture.gestures import PinchGesture
from hand_gesture.input import NullInputBackend

config = Config.for_profile("debug", show_window=False)
recognizer = GestureRecognizer([PinchGesture()], confirm_frames=2)

canvas = np.full((720, 1280, 3), 255, dtype=np.uint8)
previous = None
color = (0, 0, 255)

with GestureController(config, backend=NullInputBackend(), recognizer=recognizer) as controller:
    controller.actions = {}
    controller.camera.open()
    print("Pinch to draw. C=clear, S=save, Q=quit.")
    while True:
        ok, frame = controller.camera.read()
        if not ok:
            break
        height, width = frame.shape[:2]
        if canvas.shape[:2] != (height, width):
            canvas = np.full((height, width, 3), 255, dtype=np.uint8)
        result = controller.process_frame(frame)

        drawing = any(e.name == "PINCH" for e in result.events)
        if drawing:
            event = next(e for e in result.events if e.name == "PINCH")
            x, y = event.get("point")
            point = (int(x * width), int(y * height))
            if previous is not None:
                cv2.line(canvas, previous, point, color, 4, cv2.LINE_AA)
            previous = point
        else:
            previous = None

        cv2.imshow("Air Canvas", canvas)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("c"):
            canvas[:] = 255
        if key == ord("s"):
            name = f"air_canvas_{datetime.now():%Y%m%d_%H%M%S}.png"
            cv2.imwrite(name, canvas)
            print(f"Saved {name}")
    cv2.destroyAllWindows()
