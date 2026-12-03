"""Download the MediaPipe hand landmarker model into models/.

Usage:  .venv\Scripts\python.exe tools/download_model.py
"""

import sys
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
DEST = Path(__file__).resolve().parent.parent / "models" / "hand_landmarker.task"
EXPECTED_SIZE = 7_819_105


def main() -> int:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists() and DEST.stat().st_size == EXPECTED_SIZE:
        print(f"Model already present: {DEST}")
        return 0
    print(f"Downloading {URL} ...")
    try:
        urllib.request.urlretrieve(URL, DEST)
    except Exception as exc:  # noqa: BLE001
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1
    size = DEST.stat().st_size
    print(f"Saved {DEST} ({size} bytes)")
    if size != EXPECTED_SIZE:
        print(f"Warning: expected {EXPECTED_SIZE} bytes; file may be incomplete.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
