# hand_gesture

A modular **hand gesture tracking framework** that turns webcam hand poses into
cursor movement, mouse clicks, keyboard shortcuts and application control.
Built on MediaPipe Tasks + OpenCV. On Windows the mouse/keyboard are driven
through native Win32 `SendInput` via `ctypes` — **no pyautogui or pywin32**.

---

## Quick start

```powershell
cd C:\Users\mayan\Downloads\hand_gesture

# 1. install dependencies (already installed in .venv here)
.venv\Scripts\pip.exe install -r requirements.txt

# 2. fetch the MediaPipe model if it is missing
.venv\Scripts\python.exe tools/download_model.py

# 3. verify setup
.venv\Scripts\python.exe main.py --smoke-test

# 4. SAFE demo: see detections, no OS control
.venv\Scripts\python.exe main.py --demo

# 5. real control
.venv\Scripts\python.exe main.py cursor
```

Press **Q** or **Esc** in the camera window to quit. Start with `--demo` before
giving the framework control of your mouse.

---

## Complete feature list

### 1. Hand tracking & sensing
- MediaPipe **Hand Landmarker** (Tasks API) with 21 normalized landmarks per hand
- Configurable **one- or two-hand** tracking (`--num-hands`)
- **1280×720** camera input by default for landmark precision (`--width`, `--height`)
- Configurable camera index, FPS, API preference and horizontal mirror
- Adjustable detection / presence / tracking confidence thresholds
- **One Euro landmark smoothing** — speed-adaptive filtering removes tremor without lag
- CPU/GPU delegate selection
- Duplicate hand-label disambiguation
- Debug overlay with landmark dots, connections, palm centre, gesture labels and FPS

### 2. Gesture recognition — 13 single-hand gestures
| Gesture | Pose | Typical use |
|---|---|---|
| `POINT` | index finger up | steer the cursor |
| `PINCH` | thumb + index together | hold to drag |
| `FIST` | closed hand | click / confirm |
| `OPEN_PALM` | all five fingers spread | release / pause |
| `VICTORY` | peace sign | double click |
| `OK_SIGN` | thumb + index circle, other fingers up | right click |
| `THUMBS_UP` | thumb up, others folded | hold to scroll / page up |
| `THUMBS_DOWN` | thumb down, others folded | hold to scroll / page down |
| `DWELL_CLICK` | hold the pointed index finger still | accessibility click |
| `SWIPE_LEFT` | fast swipe left | back / previous |
| `SWIPE_RIGHT` | fast swipe right | forward / next |
| `SWIPE_UP` | fast swipe up | window switching |
| `SWIPE_DOWN` | fast swipe down | show desktop |

### 3. Multi-hand combos
- `BOTH_FISTS` — both hands closed simultaneously
- `BOTH_PALMS` — both hands open simultaneously
- Combo recognizer evaluates all hands together with its own priority group and cooldown
- Requires `--num-hands 2`

### 4. Recognition quality features
- **Joint-angle finger classification** — rotation/perspective independent
- **Stable hand scale** from palm width + palm length
- **Hysteresis** on pinch and thumbs gestures (no boundary flicker)
- **Velocity-based swipe detection** with direction and speed thresholds
- **Dwell timing** for accessibility clicks
- **Priority groups** — only the highest-priority gesture per group per hand fires
- **Confirmation frames** and **cooldowns** for discrete gestures
- **Release tolerance** — continuous gestures survive brief tracking dropouts
- User-defined gestures, combos and thresholds

### 5. Cursor & mouse actions
- Cursor movement with **One Euro smoothing**, **gain**, and optional X inversion
- Left click, right click, middle click, double click
- Press-and-hold **drag** that reliably releases when the gesture ends
- **Throttled scroll** (positive or negative notches)
- Per-hand state so two hands do not fight over the cursor

### 6. Keyboard & system actions
- Arbitrary key chords: `alt+left`, `ctrl+shift+tab`, `page_down`, `f5`, media keys, volume keys
- Literal text typing
- One-shot system actions:
  `alt_tab`, `switch_window`, `show_desktop`, `minimize`, `maximize`,
  `close_window`, `task_manager`, `screenshot`, `lock`, `refresh`
- Actions can be chained — one gesture can trigger several actions

### 7. Profiles & configuration
- Four built-in profiles:
  - **cursor** — pointer, click, drag, scroll, browser navigation, window switching
  - **presentation** — slide navigation, black screen, Esc, dwell click, combos
  - **media** — play/pause, next/previous track, volume
  - **debug** — log every gesture without acting
- **JSON configuration** — export with `--save-config`, load with `--config`
- Partial JSON configs are merged with defaults
- Runtime profile switching with number keys
- Declarative gesture → action binding map; edit bindings without touching code
- All CLI flags override config-file values

### 8. Feedback, logging & diagnostics
- Live debug window with landmarks and recognized gesture names
- `log` action prints every event to the terminal
- **CSV event logging** with timestamps, hand, mode and data (`--log-events`)
- **Gesture count statistics** printed on exit (`--stats`)
- **Audio cue** on every triggered gesture (`--sound`, optional `sounddevice`)
- `--smoke-test`, `--list-gestures`, `--list-actions`, `--list-profiles`
- **Dry-run / null backend** — record actions without touching the OS
- FPS indicator

### 9. Runtime controls (in the camera window)
| Key | Action |
|---|---|
| `Q` / `Esc` | quit |
| `P` | pause / resume gesture control |
| `H` | show / hide overlay |
| `1` | cursor profile |
| `2` | presentation profile |
| `3` | media profile |
| `4` | debug profile |

### 10. Extensibility
- Replaceable pipeline stages: `Camera`, `HandTracker`, `GestureRecognizer`, `Action`, `InputBackend`
- `InputBackend` implementations: **Windows** (`ctypes`/SendInput) and **Null** (dry run)
- Easy to add macOS/Linux/browser/game backends
- Custom gestures subclass `Gesture`; custom combos subclass `ComboGesture`
- Custom actions subclass `Action` and register a spec in `actions/factory.py`

---

## CLI reference

```
main.py [profile] [options]

profile                 cursor | presentation | media | debug

Camera/tracking
  --camera N            camera index
  --width N --height N  frame size (default 1280x720)
  --num-hands N         1 or 2
  --model PATH          hand_landmarker.task path
  --min-cutoff F        landmark filter cutoff (lower = steadier)
  --beta F              landmark filter speed response
  --no-landmark-smoothing

Recognition
  --confirm-frames N    frames needed to confirm (default 3)
  --release-frames N    missed frames tolerated before release (default 2)

Control
  --backend NAME        auto | windows | null
  --smoothing F         cursor smoothing 0..1
  --gain F              cursor movement gain
  --no-window           hide debug window

Configuration
  --config FILE         load JSON config
  --save-config FILE    write effective config and exit
  --sound               beep on gesture trigger
  --log-events FILE     CSV event log
  --stats               print gesture counts on exit
  --dry-run             no OS input
  --demo                debug profile + dry run

Information
  --list-gestures  --list-actions  --list-profiles  --smoke-test
```

---

## Action spec syntax

| Spec | Effect |
|---|---|
| `cursor.move` | move cursor |
| `cursor.click:left` | click (also `right`, `middle`) |
| `cursor.double_click` | double click |
| `cursor.right_click` | right click |
| `cursor.drag` | hold button while active |
| `cursor.scroll:3` | scroll 3 notches (negative scrolls down) |
| `key:alt+left` | keyboard chord |
| `type:hello` | type text |
| `system:alt_tab` | system action |
| `sound:880,0.08` | audio cue (frequency, duration) |
| `log` | print event |
| `none` | no-op |

Example custom binding in JSON:

```json
{
  "profile": "media",
  "bindings": {
    "FIST": ["cursor.click:left", "sound:660,0.05"],
    "VICTORY": ["system:screenshot"],
    "BOTH_FISTS": ["key:ctrl+s"]
  }
}
```

---

## Architecture

```
Camera ──▶ HandTracker ──▶ GestureRecognizer ──▶ Actions ──▶ InputBackend
 (cv2)      (MediaPipe)     (debounce/priority)   (bindings)   (Win32 ctypes)
```

| Module | Responsibility |
|---|---|
| `hand_gesture/camera.py` | Webcam reader, mirror, resolution/fps |
| `hand_gesture/tracker.py` | MediaPipe landmarker, per-landmark smoothing |
| `hand_gesture/filters.py` | One Euro filter |
| `hand_gesture/hand.py` | Hand value object |
| `hand_gesture/geometry.py` | Landmark math and joint-angle tests |
| `hand_gesture/gestures/` | Detectors, combos, hysteresis, debounce |
| `hand_gesture/actions/` | Cursor, keyboard, system, sound actions + spec parser |
| `hand_gesture/input/` | `InputBackend` interface + Windows / null backends |
| `hand_gesture/config.py` | Config dataclasses, profiles, JSON persistence |
| `hand_gesture/overlay.py` | Debug drawing |
| `hand_gesture/app.py` | `GestureController` main loop, hotkeys, logging |
| `main.py` | CLI |

---

## Programmatic use

```python
from hand_gesture import Config, GestureController

with GestureController(Config.for_profile("cursor")) as controller:
    controller.run()          # blocks until q / Esc
```

Process frames yourself:

```python
result = controller.process_frame(bgr_frame)
print(result.hands, result.events)
```

Runtime control from code:

```python
controller.toggle_pause()
controller.toggle_overlay()
controller.set_profile("presentation")
print(controller.stats)
```

---

## Adding your own pieces

**Gesture**

```python
from hand_gesture import Gesture, GestureResult, GestureMode

class ThreeFingers(Gesture):
    name = "THREE_FINGERS"
    mode = GestureMode.DISCRETE
    group = "command"
    priority = 8

    def detect(self, hand):
        ext = hand.extended
        return GestureResult(
            active=ext["index"] and ext["middle"] and ext["ring"] and not ext["pinky"]
        )
```

Register it with `GestureRecognizer([ThreeFingers(), ...])` and bind it, e.g.
`{"THREE_FINGERS": ["key:ctrl+s"]}`.

**Action** — subclass `Action`, implement `execute(ctx)` (`ctx.backend` is the
`InputBackend`, `ctx.point` is the normalized gesture point), then register the
spec in `actions/factory.py`.

**Backend** — implement `InputBackend` (`move_to`, `mouse_down/up`, `key_down/up`,
`get_screen_size`, …).

---

## Examples

| File | What it shows |
|---|---|
| `examples/01_live_debug.py` | watch detections without controlling the OS |
| `examples/02_custom_gesture.py` | custom gesture + custom action |
| `examples/03_two_hands.py` | two-hand control with handedness filtering |
| `examples/04_air_canvas.py` | **air canvas** — pinch to draw (C=clear, S=save) |
| `tools/download_model.py` | download the MediaPipe model |

---

## Accuracy tuning

1. Lighting matters most: hand 30–80 cm from the camera, well lit.
2. False detections → raise confidence in `Config.tracker`, use `--confirm-frames 5`.
3. Flicker → increase `--release-frames 3`, lower `--min-cutoff 0.6`.
4. Lag → raise `--min-cutoff 2.0 --beta 0.1`.
5. Cursor can't reach edges → `--gain 1.6`.
6. Slow CPU → `--width 640 --height 480`.
7. Use `--log-events events.csv --stats` to review what actually fired.

---

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

23 tests cover gesture geometry, rotation invariance, filters, hysteresis,
dropout tolerance, combos, dwell clicks, JSON config and action specs.

---

## Safety

Always try `--demo` first. Keep `POINT` as the only cursor gesture and use
`--num-hands 1` until detection is reliable. The `P` hotkey pauses all control
instantly if something behaves unexpectedly.
