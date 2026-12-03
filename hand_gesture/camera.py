"""Thin OpenCV camera wrapper."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np


@dataclass
class CameraConfig:
    index: int = 0
    # Larger frames give MediaPipe more detail for landmark precision.
    width: int = 1280
    height: int = 720
    fps: int = 30
    flip: bool = True  # mirror the frame so movement feels natural
    api_preference: Optional[int] = None  # e.g. cv2.CAP_DSHOW on Windows


class Camera:
    """Context-managed webcam reader.

    ``read`` returns ``(ok, frame)`` like ``cv2.VideoCapture`` and applies the
    configured horizontal flip. Frames are always BGR.
    """

    def __init__(self, config: Optional[CameraConfig] = None):
        self.config = config or CameraConfig()
        self._cap: Optional[cv2.VideoCapture] = None

    def open(self) -> "Camera":
        if self._cap is not None and self._cap.isOpened():
            return self
        cfg = self.config
        api = cfg.api_preference
        if api is None and os.name == "nt" and hasattr(cv2, "CAP_DSHOW"):
            # DirectShow gives reliable camera-index selection on Windows.
            api = cv2.CAP_DSHOW
        if api is not None:
            self._cap = cv2.VideoCapture(cfg.index, api)
        else:
            self._cap = cv2.VideoCapture(cfg.index)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"Could not open camera {cfg.index}. "
                "Try a different --camera index or check camera permissions."
            )
        if cfg.width:
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, cfg.width)
        if cfg.height:
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg.height)
        if cfg.fps:
            self._cap.set(cv2.CAP_PROP_FPS, cfg.fps)
        return self

    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    def read(self):
        if not self.is_open:
            self.open()
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return False, None
        if self.config.flip:
            frame = cv2.flip(frame, 1)
        return True, np.ascontiguousarray(frame)

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "Camera":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.release()
