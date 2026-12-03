"""Gesture recognition: priority resolution, debouncing and event emission."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from ..hand import Hand
from .base import Gesture, GestureEvent, GestureMode
from .builtin import default_gestures


@dataclass
class _State:
    streak: int = 0
    active: bool = False
    last_trigger: float = 0.0

    def reset(self) -> None:
        self.streak = 0
        self.active = False


class GestureRecognizer:
    """Runs gesture detectors and turns raw poses into clean events.

    * Only the highest-priority active gesture **per group per hand** wins,
      so conflicting commands (fist vs. victory) never fire together.
    * A gesture must be active for ``confirm_frames`` consecutive frames,
      which removes single-frame jitter.
    * Discrete gestures fire once on rising edge and respect a cooldown.
    * Continuous gestures fire once per frame while held.
    """

    def __init__(
        self,
        gestures: Optional[Iterable[Gesture]] = None,
        confirm_frames: int = 2,
        cooldown: float = 0.25,
    ):
        self.gestures: List[Gesture] = list(gestures) if gestures is not None else default_gestures()
        self.confirm_frames = confirm_frames
        self.cooldown = cooldown
        self._states: Dict[Tuple[str, str], _State] = {}

    @classmethod
    def from_names(cls, names: Sequence[str], **kwargs) -> "GestureRecognizer":
        """Build a recognizer containing only the named built-in gestures."""
        available = {g.name: g for g in default_gestures()}
        missing = [n for n in names if n not in available]
        if missing:
            raise ValueError(
                f"Unknown gesture(s): {', '.join(missing)}. "
                f"Available: {', '.join(sorted(available))}"
            )
        return cls([available[n] for n in names], **kwargs)

    @property
    def names(self) -> List[str]:
        return [g.name for g in self.gestures]

    def update(self, hands: Sequence[Hand], now: Optional[float] = None) -> List[GestureEvent]:
        """Evaluate ``hands`` and return the events for this frame."""
        now = time.perf_counter() if now is None else now
        events: List[GestureEvent] = []

        # 1. Evaluate every detector against every hand.
        candidates = []
        for hand in hands:
            for gesture in self.gestures:
                result = gesture.detect(hand)
                if result is not None and result.active:
                    candidates.append((hand, gesture, result.data))

        # 2. One winner per (hand, group), chosen by priority.
        winners: Dict[Tuple[str, str], Tuple] = {}
        for item in candidates:
            hand, gesture, _ = item
            key = (hand.key, gesture.group)
            current = winners.get(key)
            if current is None or gesture.priority > current[1].priority:
                winners[key] = item

        # 3. Reset states for gestures that are no longer the winner.
        seen = {(hk, g.name) for (hk, _), (_, g, _) in winners.items()}
        for key, state in self._states.items():
            if key not in seen:
                state.reset()

        # 4. Debounce / edge-detect and emit.
        for (hand_key, _group), (hand, gesture, data) in winners.items():
            state = self._states.setdefault((hand_key, gesture.name), _State())
            state.streak += 1
            if state.streak < max(1, gesture.confirm_frames):
                continue

            if gesture.mode == GestureMode.CONTINUOUS:
                state.active = True
                events.append(
                    GestureEvent(
                        gesture=gesture,
                        hand=hand,
                        mode=GestureMode.CONTINUOUS,
                        data=data,
                        timestamp=now,
                    )
                )
            else:  # discrete: rising edge + cooldown
                if not state.active and (now - state.last_trigger) >= max(gesture.cooldown, self.cooldown):
                    state.active = True
                    state.last_trigger = now
                    events.append(
                        GestureEvent(
                            gesture=gesture,
                            hand=hand,
                            mode=GestureMode.DISCRETE,
                            data=data,
                            timestamp=now,
                        )
                    )

        return events

    def reset(self) -> None:
        """Clear all per-hand state (call when the camera pauses, etc.)."""
        for state in self._states.values():
            state.reset()
        for gesture in self.gestures:
            gesture.reset()
