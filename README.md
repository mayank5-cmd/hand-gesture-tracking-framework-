# hand_gesture

A modular **hand gesture tracking framework** that turns webcam hand poses into
cursor movement, clicks, keyboard shortcuts and application control. Built on
MediaPipe Tasks + OpenCV. Runs on Windows with **no pyautogui/pywin32 dependency**
(mouse and keyboard are driven through Win32 `SendInput` via `ctypes`).

## Quick start

```powershell
# 1. install dependencies (already present in .venv here)
.venv\Scripts\pip.exe install -r requirements.txt

# 2. make sure the MediaPipe model exists (models/hand_landmarker.task)
.venv\Scripts\python.exe tools/download_model.py   # fetches it if missing

# 3. run
.venv\Scripts\python.exe main.py cursor                 # cursor + clicks + scroll
.venv\Scripts\python.exe main.py presentation           # slides: swipe / thumbs
.venv\Scripts\python.exe main.py media                  # media keys + volume
.venv\Scripts\python.exe main.py --demo                 # see detections, no OS input
.venv\Scripts\python.exe main.py --smoke-test           # verify setup
.venv\Scripts\python.exe main.py --list-gestures
```

Press **Q** or **Esc** in the camera window to quit. Use `--gain` if the cursor
cannot reach screen edges, `--smoothing` to reduce jitter, and `--num-hands 2`
for two-hand control.

## Built-in gestures

| Gesture | Pose | Default (cursor profile) |
|---|---|---|
| `POINT` | index finger up | move cursor |
| `PINCH` | thumb + index together | hold to drag |
| `FIST` | closed hand | left click |
| `VICTORY` | peace sign | double click |
| `OK_SIGN` | thumb/index circle | right click |
| `THUMBS_UP` / `THUMBS_DOWN` | thumb up / down | hold to scroll up / down |
| `SWIPE_LEFT` / `SWIPE_RIGHT` | fast sideways swipe | Alt+Left / Alt+Right |
| `OPEN_PALM` | all fingers spread | (presentation: Esc) |
| `SWIPE_UP` / `SWIPE_DOWN` | fast vertical swipe | available, unbound by default |

Actions are throttled/debounced so a held gesture does not spam clicks. Only the
highest-priority gesture in a group is emitted for each hand, so conflicting
poses never fire at once.

## Architecture

```
Camera ──▶ HandTracker ──▶ GestureRecognizer ──▶ Actions ──▶ InputBackend
 (cv2)      (MediaPipe)     (debounce/priority)   (bindings)   (Win32 ctypes)
```

| Module | Responsibility |
|---|---|
| `hand_gesture/camera.py` | Webcam reader, horizontal mirror, resolution/fps |
| `hand_gesture/tracker.py` | MediaPipe `HandLandmarker`, produces `Hand` objects |
| `hand_gesture/hand.py` | Hand value object with gesture-friendly properties |
| `hand_gesture/geometry.py` | Landmark math: distances, finger-extension tests |
| `hand_gesture/gestures/` | Detectors, priority groups, edge detection, cooldowns |
| `hand_gesture/actions/` | Cursor, click, drag, scroll, keyboard actions + spec parser |
| `hand_gesture/input/` | `InputBackend` interface + Windows and null backends |
| `hand_gesture/config.py` | Config dataclasses and named profiles |
| `hand_gesture/overlay.py` | Debug drawing of landmarks and labels |
| `hand_gesture/app.py` | `GestureController`: the main loop |

## Programmatic use

```python
from hand_gesture import Config, GestureController

controller = GestureController(Config.for_profile("cursor"))
with controller:
    controller.run()          # blocks until q / Esc
```

Process frames yourself (e.g. from a video file or your own GUI):

```python
result = controller.process_frame(bgr_frame)
print(result.hands, result.events)
```

## Adding a gesture

```python
from hand_gesture import Gesture, GestureResult, GestureMode

class ThreeFingers(Gesture):
    name = "THREE_FINGERS"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 8

    def detect(self, hand):
        ext = hand.extended
        active = ext["index"] and ext["middle"] and ext["ring"] and not ext["pinky"]
        return GestureResult(active=active)
```

Register it with `GestureRecognizer([ThreeFingers(), ...])` and bind it in
`Config.bindings`, e.g. `{"THREE_FINGERS": ["key:ctrl+s"]}`.

## Adding an action

Subclass `Action` (see `hand_gesture/actions/base.py`), implement
`execute(ctx)` where `ctx.backend` is the `InputBackend` and `ctx.point` is the
normalized gesture point. Then register it in `actions/factory.py` so it can be
used in binding specs.

Action spec syntax: `cursor.move`, `cursor.click:left`, `cursor.double_click`,
`cursor.right_click`, `cursor.drag`, `cursor.scroll:3`, `key:alt+left`,
`type:hello`, `log`, `none`.

## Backends

* `auto` (default): Windows `SendInput` on Windows, otherwise logs only.
* `windows`: force the Win32 backend.
* `null` / `--dry-run`: record calls without touching the OS (safe for testing).

Implement `InputBackend` to target macOS, Linux (X11/Wayland), a browser, a
game engine, etc.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Safety

Start with `--demo` (no OS input) to verify detection before enabling real
control. Keep `--num-hands 1` initially so stray hands do not trigger actions.
Use `--no-window` only once you trust the setup.
