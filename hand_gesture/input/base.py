"""Abstract input backend: everything actions are allowed to do."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Tuple


class InputBackend(ABC):
    """OS-level mouse and keyboard control.

    Implementing this interface lets the framework drive anything: Windows,
    macOS, a virtual machine, a game engine, or just a log for testing.
    """

    @abstractmethod
    def move_to(self, x: float, y: float) -> None: ...

    @abstractmethod
    def move_rel(self, dx: float, dy: float) -> None: ...

    @abstractmethod
    def mouse_down(self, button: str = "left") -> None: ...

    @abstractmethod
    def mouse_up(self, button: str = "left") -> None: ...

    def click(self, button: str = "left", count: int = 1) -> None:
        for _ in range(count):
            self.mouse_down(button)
            self.mouse_up(button)

    def scroll(self, amount: int) -> None:
        """Scroll by ``amount`` notches (positive = up)."""
        raise NotImplementedError

    @abstractmethod
    def key_down(self, key: str) -> None: ...

    @abstractmethod
    def key_up(self, key: str) -> None: ...

    def key_press(self, key: str) -> None:
        self.key_down(key)
        self.key_up(key)

    def type_text(self, text: str) -> None:
        for char in text:
            self.key_press(char)

    @abstractmethod
    def get_screen_size(self) -> Tuple[int, int]: ...

    def get_cursor_pos(self) -> Tuple[int, int]:
        raise NotImplementedError

    def shutdown(self) -> None:
        """Release anything still held (called on exit)."""
        for button in ("left", "right", "middle"):
            try:
                self.mouse_up(button)
            except Exception:
                pass
