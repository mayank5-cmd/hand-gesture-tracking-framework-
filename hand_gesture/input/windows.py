"""Windows input backend using the Win32 ``SendInput`` API via ctypes.

No pyautogui / pywin32 dependency is required.
"""

from __future__ import annotations

import os
from ctypes import Structure, Union, WinDLL, byref, c_int, c_void_p, sizeof, wintypes

from .base import InputBackend

if os.name != "nt":  # pragma: no cover - platform guard
    raise ImportError("hand_gesture.input.windows is only available on Windows")

user32 = WinDLL("user32", use_last_error=True)

# -- Win32 structures -------------------------------------------------------
class MOUSEINPUT(Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", c_void_p),
    ]


class KEYBDINPUT(Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", c_void_p),
    ]


class HARDWAREINPUT(Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, wintypes.LPVOID, c_int]
user32.SendInput.restype = wintypes.UINT
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = wintypes.SHORT
user32.GetSystemMetrics.argtypes = [c_int]
user32.GetSystemMetrics.restype = c_int

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_ABSOLUTE = 0x8000
KEYEVENTF_KEYUP = 0x0002

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12
VK_LWIN = 0x5B

MODIFIERS = {"shift": VK_SHIFT, "ctrl": VK_CONTROL, "control": VK_CONTROL,
             "alt": VK_MENU, "win": VK_LWIN, "super": VK_LWIN}

KEY_MAP = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "return": 0x0D,
    "shift": VK_SHIFT, "ctrl": VK_CONTROL, "control": VK_CONTROL,
    "alt": VK_MENU, "win": VK_LWIN, "super": VK_LWIN,
    "esc": 0x1B, "escape": 0x1B, "space": 0x20, " ": 0x20,
    "page_up": 0x21, "pageup": 0x21, "page_down": 0x22, "pagedown": 0x22,
    "home": 0x24, "end": 0x23,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "insert": 0x2D, "delete": 0x2E,
    "volume_mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
    "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2,
    "play_pause": 0xB3,
    "semicolon": 0xBA, "plus": 0xBB, "comma": 0xBC, "minus": 0xBD,
    "period": 0xBE, "slash": 0xBF, "grave": 0xC0,
    "open_bracket": 0xDB, "backslash": 0xDC, "close_bracket": 0xDD,
    "quote": 0xDE,
}
for _i in range(1, 25):  # F1 .. F24
    KEY_MAP[f"f{_i}"] = 0x6F + _i
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
    KEY_MAP[_c.lower()] = ord(_c)
for _c, _vk in {
    ";": 0xBA, "=": 0xBB, ",": 0xBC, "-": 0xBD, ".": 0xBE, "/": 0xBF,
    "`": 0xC0, "[": 0xDB, "\\": 0xDC, "]": 0xDD, "'": 0xDE,
}.items():
    KEY_MAP[_c] = _vk


class WindowsInputBackend(InputBackend):
    """Drive the mouse and keyboard through ``SendInput``."""

    def __init__(self):
        self._shift_for: set[str] = set()
        self._held_buttons: set[str] = set()

    # -- low level ----------------------------------------------------------
    @staticmethod
    def _send(*inputs: INPUT) -> None:
        if not inputs:
            return
        array = (INPUT * len(inputs))(*inputs)
        sent = user32.SendInput(len(inputs), byref(array), sizeof(INPUT))
        if sent != len(inputs):
            # Non-fatal: another process may have a UIPI integrity barrier.
            pass

    @staticmethod
    def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> INPUT:
        return INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dx=dx, dy=dy, mouseData=data, dwFlags=flags))

    @staticmethod
    def _key(vk: int, down: bool) -> INPUT:
        scan = user32.MapVirtualKeyW(vk, 0)
        flags = 0 if down else KEYEVENTF_KEYUP
        return INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags))

    def _resolve(self, key: str) -> tuple[int, bool]:
        name = str(key).lower()
        if name in KEY_MAP:
            return KEY_MAP[name], False
        if len(name) == 1:
            result = user32.VkKeyScanW(name)
            if result != -1:
                return result & 0xFF, bool(result & 0x100)
        raise ValueError(f"Unsupported key: {key!r}")

    # -- InputBackend -------------------------------------------------------
    def move_to(self, x: float, y: float) -> None:
        w, h = self.get_screen_size()
        sx = int(max(0, min(w - 1, x)) / max(1, w - 1) * 65535)
        sy = int(max(0, min(h - 1, y)) / max(1, h - 1) * 65535)
        self._send(self._mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, sx, sy))

    def move_rel(self, dx: float, dy: float) -> None:
        self._send(self._mouse(MOUSEEVENTF_MOVE, int(dx), int(dy)))

    def mouse_down(self, button: str = "left") -> None:
        flag = {"left": MOUSEEVENTF_LEFTDOWN, "right": MOUSEEVENTF_RIGHTDOWN,
                "middle": MOUSEEVENTF_MIDDLEDOWN}.get(button.lower())
        if flag is None:
            raise ValueError(f"Unsupported mouse button: {button!r}")
        self._send(self._mouse(flag))
        self._held_buttons.add(button.lower())

    def mouse_up(self, button: str = "left") -> None:
        flag = {"left": MOUSEEVENTF_LEFTUP, "right": MOUSEEVENTF_RIGHTUP,
                "middle": MOUSEEVENTF_MIDDLEUP}.get(button.lower())
        if flag is None:
            raise ValueError(f"Unsupported mouse button: {button!r}")
        self._send(self._mouse(flag))
        self._held_buttons.discard(button.lower())

    def click(self, button: str = "left", count: int = 1) -> None:
        for _ in range(count):
            self.mouse_down(button)
            self.mouse_up(button)

    def scroll(self, amount: int) -> None:
        notches = int(amount)
        if notches:
            self._send(self._mouse(MOUSEEVENTF_WHEEL, data=notches * 120))

    def key_down(self, key: str) -> None:
        vk, needs_shift = self._resolve(key)
        if needs_shift:
            self._send(self._key(VK_SHIFT, True))
            self._shift_for.add(key.lower())
        self._send(self._key(vk, True))

    def key_up(self, key: str) -> None:
        vk, _ = self._resolve(key)
        self._send(self._key(vk, False))
        if key.lower() in self._shift_for:
            self._send(self._key(VK_SHIFT, False))
            self._shift_for.discard(key.lower())

    def type_text(self, text: str) -> None:
        for char in text:
            self.key_press(char)

    def get_screen_size(self) -> tuple[int, int]:
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    def get_cursor_pos(self) -> tuple[int, int]:
        point = wintypes.POINT()
        user32.GetCursorPos(byref(point))
        return int(point.x), int(point.y)

    def shutdown(self) -> None:
        for button in list(self._held_buttons):
            self.mouse_up(button)
        for key in list(self._shift_for):
            self._send(self._key(VK_SHIFT, False))
        self._shift_for.clear()
