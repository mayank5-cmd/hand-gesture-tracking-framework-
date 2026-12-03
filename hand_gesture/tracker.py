"""MediaPipe hand landmark detection wrapper (Tasks API, MediaPipe >= 1.x)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from . import geometry as geo
from .hand import Hand

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"


@dataclass
class TrackerConfig:
    model_path: Union[str, Path] = DEFAULT_MODEL_PATH
    num_hands: int = 2
    min_detection_confidence: float = 0.5
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5
    delegate: str = "CPU"  # "CPU" or "GPU"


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

    def detect(self, frame_bgr, timestamp: Optional[float] = None) -> List[Hand]:
        """Run detection on one BGR frame.

        ``timestamp`` is an optional seconds value (used by motion gestures).
        The MediaPipe VIDEO-mode timestamp is generated internally and is
        guaranteed to be monotonically increasing.
        """
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # VIDEO mode requires strictly increasing timestamps in milliseconds.
        self._timestamp_ms += 1
        result = self._landmarker.detect_for_video(image, self._timestamp_ms)
        self.last_result = result

        h, w = frame_bgr.shape[:2]
        ts = timestamp if timestamp is not None else time.perf_counter()
        hands: List[Hand] = []
        for index, landmarks in enumerate(result.hand_landmarks):
            categories = result.handedness[index]
            best = categories[0] if categories else None
            label = "Unknown"
            score = 0.0
            if best is not None:
                label = getattr(best, "category_name", None) or getattr(best, "display_name", None) or "Unknown"
                score = float(getattr(best, "score", 0.0))
            hands.append(
                Hand(
                    landmarks=landmarks,
                    handedness=str(label),
                    handedness_score=score,
                    pixels=geo.to_pixels(landmarks, w, h),
                    timestamp=ts,
                )
            )
        return hands

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
