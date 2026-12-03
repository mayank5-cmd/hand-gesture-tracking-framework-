"""Schmitt-trigger style hysteresis for noisy continuous signals."""

from __future__ import annotations

from typing import Dict, Hashable


class Hysteresis:
    """Turn a noisy scalar into a stable boolean.

    A value at or below ``on`` activates the state; it only deactivates once
    the value rises to ``off``. The dead band prevents flicker at the boundary.
    State is tracked independently per key (e.g. per hand).
    """

    def __init__(self, on: float, off: float):
        if off < on:
            raise ValueError("Hysteresis 'off' threshold must be >= 'on'")
        self.on = on
        self.off = off
        self._state: Dict[Hashable, bool] = {}

    def __call__(self, key: Hashable, value: float) -> bool:
        active = self._state.get(key, False)
        if not active and value <= self.on:
            active = True
        elif active and value >= self.off:
            active = False
        self._state[key] = active
        return active

    def reset(self) -> None:
        self._state.clear()
