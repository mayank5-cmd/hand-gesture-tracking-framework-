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
for two-hand control. See **Accuracy & precision** below for the tuning flags.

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

## Accuracy & precision

Several layers work together to reduce false positives and jitter:

1. **Higher input detail** — the camera now defaults to **1280×720**, giving
   MediaPipe more pixels for landmark precision (`--width`, `--height`).
2. **Stricter tracking** — detection/presence confidence is `0.6` and tracking
   confidence `0.7`, rejecting unstable hands.
3. **One Euro landmark smoothing** — every landmark is temporally filtered
   with a speed-adaptive low-pass filter: tremor is removed while fast
   movement still tracks without lag (`--min-cutoff`, `--beta`,
   `--no-landmark-smoothing`).
4. **Joint-angle finger detection** — fingers are classified from the angles
   at consecutive joints, not distances to the wrist. This stays correct when
   the hand is rotated, tilted or viewed in perspective.
5. **Stable hand scale** — normalization uses a blend of palm width and palm
   length instead of a single wrist measurement.
6. **Hysteresis** — pinch and thumbs use Schmitt-trigger thresholds, so they
   no longer flicker when hovering near the boundary.
7. **Temporal debouncing** — gestures need 3 confirming frames
   (`--confirm-frames`), discrete actions have a 0.3 s cooldown, and
   continuous gestures tolerate 2 missed frames (`--release-frames`) so a
   brief tracking dropout doesn't drop a drag or cursor hold.
8. **One Euro cursor filtering** — the cursor position is smoothed
   adaptively (`--smoothing`) and expanded around screen centre (`--gain`).

Tuning guide:

```powershell
# camera can't do 720p / slow machine
.venv\Scripts\python.exe main.py cursor --width 640 --height 480

# too many false detections -> raise confidence via Config.tracker in code,
# or slow things down with more confirmation frames
.venv\Scripts\python.exe main.py cursor --confirm-frames 5 --release-frames 3

# hand landmarks feel laggy -> raise the cutoff / beta
.venv\Scripts\python.exe main.py cursor --min-cutoff 2.0 --beta 0.1

# cursor feels shaky -> lower the cutoff
.venv\Scripts\python.exe main.py cursor --min-cutoff 0.6 --smoothing 0.7
```

Also make sure the hand is well lit, fills a reasonable part of the frame, and
is roughly 30–80 cm from the camera — lighting and distance affect accuracy
more than any parameter.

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
