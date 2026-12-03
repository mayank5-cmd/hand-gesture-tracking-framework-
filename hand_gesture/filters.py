"""Temporal filters used to stabilise landmarks and cursor movement.

The One Euro filter is a low-pass filter whose cutoff rises with speed: slow
movement is smoothed heavily (removes hand tremor) while fast movement follows
closely (no lag). This behaves much better than a fixed exponential average.
"""

from __future__ import annotations

import math
from typing import Optional


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    """Scalar One Euro filter. Call with ``(value, dt_seconds)``."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.05, d_cutoff: float = 1.0):
        self.min_cutoff = max(0.01, min_cutoff)
        self.beta = max(0.0, beta)
        self.d_cutoff = max(0.01, d_cutoff)
        self._x: Optional[float] = None
        self._dx = 0.0

    def __call__(self, value: float, dt: Optional[float] = None) -> float:
        dt = 1.0 / 30.0 if dt is None or dt <= 0 else min(dt, 0.2)
        if self._x is None:
            self._x = value
            return value

        dx = (value - self._x) / dt
        self._dx = self._dx + _alpha(self.d_cutoff, dt) * (dx - self._dx)
        cutoff = self.min_cutoff + self.beta * abs(self._dx)
        self._x = self._x + _alpha(cutoff, dt) * (value - self._x)
        return self._x

    def reset(self) -> None:
        self._x = None
        self._dx = 0.0


class OneEuroFilter2D:
    """Two independent One Euro filters for an (x, y) point."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.05, d_cutoff: float = 1.0):
        self.fx = OneEuroFilter(min_cutoff, beta, d_cutoff)
        self.fy = OneEuroFilter(min_cutoff, beta, d_cutoff)

    def __call__(self, x: float, y: float, dt: Optional[float] = None):
        return self.fx(x, dt), self.fy(y, dt)

    def reset(self) -> None:
        self.fx.reset()
        self.fy.reset()
