"""Non-visual feedback actions (audio cues)."""

from __future__ import annotations

from .base import ActionContext, ThrottledAction


class BeepAction(ThrottledAction):
    """Play a short tone when a gesture fires.

    Uses ``sounddevice`` if available; silently does nothing if no audio
    device is present, so it is safe to enable on any machine.
    """

    name = "sound"

    def __init__(self, frequency: float = 880.0, duration: float = 0.08,
                 volume: float = 0.08, interval: float = 0.15):
        super().__init__(interval)
        self.frequency = frequency
        self.duration = duration
        self.volume = volume

    def execute(self, ctx: ActionContext) -> None:
        if not self.ready():
            return
        try:
            import numpy as np
            import sounddevice as sd

            rate = 44100
            samples = int(rate * self.duration)
            t = np.arange(samples) / rate
            envelope = min(1.0, samples / (rate * 0.005))
            tone = self.volume * np.sin(2 * np.pi * self.frequency * t)
            sd.play(tone, rate, blocking=False)
        except Exception:
            pass  # audio is optional
