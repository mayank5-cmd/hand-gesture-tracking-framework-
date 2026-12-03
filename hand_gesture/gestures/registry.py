"""Gesture recognition: priority resolution, debouncing and event emission."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from ..hand import Hand
from .base import Gesture, GestureEvent, GestureMode
from .builtin import default_gestures
from .combos import ComboGesture, default_combos


@dataclass
class _State:
    streak: int = 0
    active: bool = False
    last_trigger: float = 0.0
    missed: int = 0
    last_event: Optional[GestureEvent] = None

    def reset(self) -> None:
        self.streak = 0
        self.active = False
        self.missed = 0
        self.last_event = None


class GestureRecognizer:
    """Runs gesture detectors and turns raw poses into clean events.

    Accuracy features:

    * Only the highest-priority active gesture **per group per hand** wins,
      so conflicting commands never fire together.
    * A gesture must be active for ``confirm_frames`` consecutive frames.
    * A continuous gesture survives up to ``release_frames`` missed frames
      (brief tracking dropouts) before it is considered released.
    * Discrete gestures fire once on rising edge and respect a cooldown.
    """

    def __init__(
        self,
        gestures: Optional[Iterable[Gesture]] = None,
        confirm_frames: int = 3,
        cooldown: float = 0.3,
        release_frames: int = 2,
        combos: Optional[Iterable[ComboGesture]] = None,
    ):
        self.gestures: List[Gesture] = list(gestures) if gestures is not None else default_gestures()
        self.combos: List[ComboGesture] = list(combos) if combos is not None else default_combos()
        self.confirm_frames = confirm_frames
        self.cooldown = cooldown
        self.release_frames = max(1, release_frames)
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

        # Multi-hand combos are evaluated against the whole hand list.
        if hands:
            for combo in self.combos:
                result = combo.detect(hands)
                if result is not None and result.active:
                    candidates.append((hands[0], combo, result.data))

        # 2. One winner per (hand, group), chosen by priority.
        winners: Dict[Tuple[str, str], Tuple] = {}
        for item in candidates:
            hand, gesture, _ = item
            key = (hand.key, gesture.group)
            current = winners.get(key)
            if current is None or gesture.priority > current[1].priority:
                winners[key] = item

        # 3. Hold continuous gestures briefly through dropouts, then release.
        seen = {(hk, g.name) for (hk, _), (_, g, _) in winners.items()}
        for key, state in self._states.items():
            if key in seen:
                continue
            state.missed += 1
            if state.missed >= self.release_frames:
                state.reset()
            elif state.last_event is not None and state.last_event.mode == GestureMode.CONTINUOUS:
                held = state.last_event
                events.append(
                    GestureEvent(
                        gesture=held.gesture,
                        hand=held.hand,
                        mode=GestureMode.CONTINUOUS,
                        data=held.data,
                        timestamp=now,
                    )
                )

        # 4. Debounce / edge-detect and emit for current winners.
        for (hand_key, _group), (hand, gesture, data) in winners.items():
            state = self._states.setdefault((hand_key, gesture.name), _State())
            state.missed = 0
            state.streak += 1
            if state.streak < max(1, gesture.confirm_frames):
                continue

            if gesture.mode == GestureMode.CONTINUOUS:
                state.active = True
                event = GestureEvent(
                    gesture=gesture,
                    hand=hand,
                    mode=GestureMode.CONTINUOUS,
                    data=data,
                    timestamp=now,
                )
                state.last_event = event
                events.append(event)
            else:  # discrete: rising edge + cooldown
                if not state.active and (now - state.last_trigger) >= max(gesture.cooldown, self.cooldown):
                    state.active = True
                    state.last_trigger = now
                    state.last_event = GestureEvent(
                        gesture=gesture,
                        hand=hand,
                        mode=GestureMode.DISCRETE,
                        data=data,
                        timestamp=now,
                    )
                    events.append(state.last_event)

        return events

    def reset(self) -> None:
        """Clear all per-hand state (call when the camera pauses, etc.)."""
        for state in self._states.values():
            state.reset()
        for gesture in self.gestures:
            gesture.reset()
        for combo in self.combos:
            combo.reset()
