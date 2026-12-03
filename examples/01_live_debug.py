"""See what gestures are detected without controlling the OS.

Usage:  .venv\Scripts\python.exe examples/01_live_debug.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hand_gesture import Config, GestureController
from hand_gesture.input import NullInputBackend

config = Config.for_profile("debug")
with GestureController(config, backend=NullInputBackend(verbose=True)) as controller:
    controller.run()
