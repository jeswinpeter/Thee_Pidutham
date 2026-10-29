"""
stream_receiver.py
------------------
Wraps OpenCV VideoCapture to provide a unified interface for:
  - Laptop webcam (source = 0)
  - Video file   (source = "path/to/video.mp4")
  - ESP32-CAM    (source = "http://192.168.x.x:81/stream")
"""

import sys
import cv2
import yaml


class StreamReceiver:
    """
    Opens and reads frames from any video source.

    Usage:
        stream = StreamReceiver("config.yaml")
        stream.open()
        while True:
            ok, frame = stream.read()
            if not ok:
                break
        stream.release()
    """

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        stream_cfg    = cfg["stream"]
        self.source   = stream_cfg["source"]   # int or str
        self.width    = stream_cfg["width"]
        self.height   = stream_cfg["height"]
        self.cap      = None

    def open(self):
        """Open the video source. Raises RuntimeError if it fails."""
        # On Windows, use DirectShow (CAP_DSHOW) for webcams to prevent MSMF buffering/delays
        if isinstance(self.source, int):
            if sys.platform.startswith("win"):
                self.cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
            else:
                self.cap = cv2.VideoCapture(self.source)
        else:
            self.cap = cv2.VideoCapture(self.source)

        if not self.cap.isOpened():
            raise RuntimeError(
                f"[ERROR] Cannot open video source: '{self.source}'\n"
                f"        - For webcam: make sure source=0 in config.yaml\n"
                f"        - For ESP32-CAM: confirm the device is streaming and IP is correct"
            )

        # Request desired resolution (camera may not honour it exactly)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)

        actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"[INFO] Stream opened: source='{self.source}' | resolution={actual_w}x{actual_h}")

    def read(self):
        """
        Read one frame.
        Returns (True, frame) on success, (False, None) on failure/end.
        """
        if self.cap is None:
            raise RuntimeError("Stream not opened. Call stream.open() first.")
        ok, frame = self.cap.read()
        return ok, frame

    def release(self):
        """Release the video capture resource."""
        if self.cap:
            self.cap.release()
            print("[INFO] Stream released.")
