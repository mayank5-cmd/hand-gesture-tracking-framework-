"""Multi-hand combo gestures (evaluated on all hands at once)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional, Sequence

from ..hand import Hand
from .base import GestureMode, GestureResult


class ComboGesture(ABC):
    """Base for gestures that require more than one hand."""

    name: str = "COMBO"
    mode: GestureMode = GestureMode.DISCRETE
    priority: int = 20
    group: str = "combo"
    cooldown: float = 0.5
    confirm_frames: int = 2

    @abstractmethod
    def detect(self, hands: Sequence[Hand]) -> Optional[GestureResult]: ...

    def reset(self) -> None:
        pass

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ComboGesture {self.name}>"


class BothFistsGesture(ComboGesture):
    """Both hands closed at the same time."""

    name = "BOTH_FISTS"

    def detect(self, hands: Sequence[Hand]) -> Optional[GestureResult]:
        fists = [h for h in hands if h.extended_count == 0]
        active = len(fists) >= 2 and len({h.key for h in fists}) >= 2
        return GestureResult(active=active, data={"count": len(fists)})


class BothOpenPalmsGesture(ComboGesture):
    """Both hands open and spread at the same time."""

    name = "BOTH_PALMS"

    def detect(self, hands: Sequence[Hand]) -> Optional[GestureResult]:
        palms = [h for h in hands if all(h.extended.values())]
        active = len(palms) >= 2 and len({h.key for h in palms}) >= 2
        return GestureResult(active=active, data={"count": len(palms)})


def default_combos() -> list:
    return [BothFistsGesture(), BothOpenPalmsGesture()]
