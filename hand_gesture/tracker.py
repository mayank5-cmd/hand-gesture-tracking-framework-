"""MediaPipe hand landmark detection wrapper (Tasks API, MediaPipe >= 1.x)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from . import geometry as geo
from .filters import OneEuroFilter2D
from .hand import Hand

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"


@dataclass
class _Point3D:
    x: float
    y: float
    z: float = 0.0


@dataclass
class TrackerConfig:
    model_path: Union[str, Path] = DEFAULT_MODEL_PATH
    num_hands: int = 2
    # Higher thresholds reject false hands and unstable landmark jumps.
    min_detection_confidence: float = 0.6
    min_presence_confidence: float = 0.6
    min_tracking_confidence: float = 0.7
    delegate: str = "CPU"  # "CPU" or "GPU"
    # One Euro smoothing applied to every landmark before gesture evaluation.
    smooth_landmarks: bool = True
    min_cutoff: float = 1.0
    beta: float = 0.05
    d_cutoff: float = 1.0


class HandTracker:
    """Detect hands in BGR frames and return :class:`~hand_gesture.hand.Hand` objects."""

    def __init__(self, config: Optional[TrackerConfig] = None):
        self.config = config or TrackerConfig()
        model_path = Path(self.config.model_path)
        if not model_path.exists():
            raise FileNotFoundError(
                f"Hand landmarker model not found at {model_path}. "
                "Download hand_landmarker.task into the models/ folder "
                "(see README)."
            )
        delegate_name = str(self.config.delegate).upper()
        delegate = getattr(BaseOptions.Delegate, delegate_name, BaseOptions.Delegate.CPU)
        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(
                model_asset_path=str(model_path),
                delegate=delegate,
            ),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=self.config.num_hands,
            min_hand_detection_confidence=self.config.min_detection_confidence,
            min_hand_presence_confidence=self.config.min_presence_confidence,
            min_tracking_confidence=self.config.min_tracking_confidence,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._timestamp_ms = 0
        self.last_result = None
        self._smoothers: Dict[str, List[OneEuroFilter2D]] = {}
        self._last_time: Dict[str, float] = {}

    def _filters_for(self, label: str, count: int) -> List[OneEuroFilter2D]:
        filters = self._smoothers.get(label)
        if filters is None or len(filters) != count:
            filters = [
                OneEuroFilter2D(
                    min_cutoff=self.config.min_cutoff,
                    beta=self.config.beta,
                    d_cutoff=self.config.d_cutoff,
                )
                for _ in range(count)
            ]
            self._smoothers[label] = filters
        return filters

    def detect(self, frame_bgr, timestamp: Optional[float] = None) -> List[Hand]:
        """Run detection on one BGR frame.

        ``timestamp`` is an optional seconds value used by motion gestures.
        The MediaPipe VIDEO-mode timestamp is generated internally and is
        guaranteed to be monotonically increasing.
        """
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        self._timestamp_ms += 1
        result = self._landmarker.detect_for_video(image, self._timestamp_ms)
        self.last_result = result

        h, w = frame_bgr.shape[:2]
        ts = timestamp if timestamp is not None else time.perf_counter()
        hands: List[Hand] = []
        seen_labels = set()

        for index, landmarks in enumerate(result.hand_landmarks):
            categories = result.handedness[index]
            best = categories[0] if categories else None
            label = "Unknown"
            score = 0.0
            if best is not None:
                label = str(
                    getattr(best, "category_name", None)
                    or getattr(best, "display_name", None)
                    or "Unknown"
                )
                score = float(getattr(best, "score", 0.0))
            if label in seen_labels:  # disambiguate duplicate labels
                label = f"{label}#{index}"
            seen_labels.add(label)

            if self.config.smooth_landmarks:
                dt = ts - self._last_time.get(label, ts - 1.0 / 30.0)
                if dt <= 0:
                    dt = 1.0 / 30.0
                filters = self._filters_for(label, len(landmarks))
                landmarks = [
                    _Point3D(*f(lm.x, lm.y, dt), getattr(lm, "z", 0.0))
                    for lm, f in zip(landmarks, filters)
                ]
                self._last_time[label] = ts

            hands.append(
                Hand(
                    landmarks=landmarks,
                    handedness=label,
                    handedness_score=score,
                    pixels=geo.to_pixels(landmarks, w, h),
                    timestamp=ts,
                )
            )

        # A hand that vanished must not carry stale filter state when it returns.
        for label in list(self._smoothers):
            if label not in seen_labels:
                self._smoothers.pop(label, None)
                self._last_time.pop(label, None)
        return hands

    def reset(self) -> None:
        self._smoothers.clear()
        self._last_time.clear()

    def close(self) -> None:
        self.reset()
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
