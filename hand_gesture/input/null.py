"""Logging-only input backend for dry runs and tests."""

from __future__ import annotations

from typing import List, Tuple

from .base import InputBackend


class NullInputBackend(InputBackend):
    """Records every input call instead of touching the real OS."""

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.log: List[str] = []

    def _record(self, entry: str) -> None:
        self.log.append(entry)
        if self.verbose:
            print(f"[input] {entry}")

    def move_to(self, x: float, y: float) -> None:
        self._record(f"move_to({x:.0f}, {y:.0f})")

    def move_rel(self, dx: float, dy: float) -> None:
        self._record(f"move_rel({dx:.0f}, {dy:.0f})")

    def mouse_down(self, button: str = "left") -> None:
        self._record(f"mouse_down({button})")

    def mouse_up(self, button: str = "left") -> None:
        self._record(f"mouse_up({button})")

    def scroll(self, amount: int) -> None:
        self._record(f"scroll({amount})")

    def key_down(self, key: str) -> None:
        self._record(f"key_down({key})")

    def key_up(self, key: str) -> None:
        self._record(f"key_up({key})")

    def get_screen_size(self) -> Tuple[int, int]:
        return 1920, 1080

    def get_cursor_pos(self) -> Tuple[int, int]:
        return 0, 0
