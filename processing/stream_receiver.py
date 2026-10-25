"""
stream_receiver.py
------------------
Robust video capture pipeline supporting:
  - Laptop webcams (DirectShow backend on Windows to prevent buffer lag)
  - Android IP Webcam app (HTTP MJPEG stream)
  - iPhone stream apps (DroidCam / RTSP / HTTP)
  - ESP32-CAM MJPEG streams
  - Local video files for testing

Features:
  - Automatic background frame grabbing to eliminate OpenCV buffer accumulation (zero lag).
  - Controlled reconnection with backoff on network dropouts.
  - Safe URL credential sanitization for logs.
  - Connection state tracking: DISCONNECTED, CONNECTING, CONNECTED, RECONNECTING, ERROR.
"""

import time
import re
import threading
import logging
from enum import Enum
from typing import Any, Tuple, Optional
import cv2
import yaml


logger = logging.getLogger("FireGuard.StreamReceiver")


class StreamState(Enum):
    DISCONNECTED = "DISCONNECTED"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    RECONNECTING = "RECONNECTING"
    ERROR = "CAMERA ERROR"


def sanitize_url(url: Any) -> str:
    """Mask username/password credentials in stream URLs before logging."""
    if not isinstance(url, str):
        return str(url)
    # Mask pattern ://user:password@
    return re.sub(r"://([^:@]+):([^@]+)@", r"://\1:****@", url)


class StreamReceiver:
    """
    Manages low-latency video capture from webcams or network streams
    with automated background frame pumping and reconnection handling.
    """

    def __init__(self, config_or_path: Any = "config.yaml", source_override: Any = None):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        stream_cfg = cfg.get("stream", {})

        # Source override from CLI takes highest precedence
        raw_source = source_override if source_override is not None else stream_cfg.get("source", 0)

        # Parse source: integer if webcam index, else string
        if isinstance(raw_source, str) and raw_source.strip().isdigit():
            self.source = int(raw_source.strip())
        else:
            self.source = raw_source

        self.source_type = stream_cfg.get("source_type", "webcam").lower()
        self.target_width = int(stream_cfg.get("width", 640))
        self.target_height = int(stream_cfg.get("height", 480))
        self.fps_target = int(stream_cfg.get("fps_target", 30))

        self.reconnect_enabled = bool(stream_cfg.get("reconnect_enabled", True))
        self.reconnect_delay = float(stream_cfg.get("reconnect_delay_seconds", 2.0))
        self.max_reconnect_attempts = int(stream_cfg.get("max_reconnect_attempts", 10))

        self.cap: Optional[cv2.VideoCapture] = None
        self.state = StreamState.DISCONNECTED
        self.status_message = "Not initialized"
        self.reconnect_count = 0

        # Background frame grabber thread to prevent buffer buildup
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_frame: Optional[Any] = None
        self._latest_frame_time: float = 0.0
        self._frame_count = 0
        self._fps_actual = 0.0
        self._last_fps_time = time.time()
        self._fps_counter = 0

        # Frame resolution confirmed from hardware
        self.actual_width = self.target_width
        self.actual_height = self.target_height

    def open(self) -> bool:
        """
        Open the video source and start the background capture thread.
        Returns True on successful open, False if failed.
        """
        self.state = StreamState.CONNECTING
        sanitized = sanitize_url(self.source)
        logger.info(f"Opening video source: '{sanitized}' (type: {self.source_type})")
        print(f"[INFO] Connecting to camera source: '{sanitized}'...")

        success = self._connect()
        if success:
            self.state = StreamState.CONNECTED
            self.status_message = f"CONNECTED ({sanitized})"
            self.reconnect_count = 0

            # Start background reader thread
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._capture_worker, daemon=True, name="StreamGrabber")
            self._thread.start()
            return True
        else:
            self.state = StreamState.ERROR
            self.status_message = f"Failed to connect to '{sanitized}'"
            logger.error(self.status_message)
            return False

    def _connect(self) -> bool:
        """Internal helper to initialize cv2.VideoCapture."""
        try:
            if self.cap is not None:
                self.cap.release()
                self.cap = None

            if isinstance(self.source, int):
                # On Windows, DirectShow (CAP_DSHOW) avoids MSMF buffering delay
                self.cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
            else:
                self.cap = cv2.VideoCapture(self.source)

            if not self.cap or not self.cap.isOpened():
                return False

            # Request desired resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.target_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.target_height)

            # Test-read one frame to verify active stream
            ok, test_frame = self.cap.read()
            if not ok or test_frame is None or test_frame.size == 0:
                self.cap.release()
                self.cap = None
                return False

            self.actual_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or test_frame.shape[1]
            self.actual_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or test_frame.shape[0]

            with self._lock:
                self._latest_frame = test_frame
                self._latest_frame_time = time.time()

            sanitized = sanitize_url(self.source)
            print(f"[INFO] Camera connected successfully: '{sanitized}' [{self.actual_width}x{self.actual_height}]")
            return True

        except Exception as e:
            logger.error(f"Exception during camera connect: {e}")
            return False

    def _capture_worker(self) -> None:
        """Background thread continuously pulling frames to discard stale buffer."""
        consecutive_read_failures = 0

        while not self._stop_event.is_set():
            if self.cap is None or not self.cap.isOpened():
                if self.reconnect_enabled and self.reconnect_count < self.max_reconnect_attempts:
                    self._attempt_reconnect()
                else:
                    self.state = StreamState.ERROR
                    self.status_message = "Stream lost - max retries reached"
                    time.sleep(0.5)
                continue

            try:
                ok, frame = self.cap.read()
                if ok and frame is not None and frame.size > 0:
                    consecutive_read_failures = 0
                    with self._lock:
                        self._latest_frame = frame
                        self._latest_frame_time = time.time()

                    # FPS measurement
                    self._frame_count += 1
                    self._fps_counter += 1
                    now = time.time()
                    elapsed = now - self._last_fps_time
                    if elapsed >= 1.0:
                        self._fps_actual = self._fps_counter / elapsed
                        self._fps_counter = 0
                        self._last_fps_time = now
                else:
                    consecutive_read_failures += 1
                    if consecutive_read_failures > 5:
                        logger.warning("Multiple frame read failures; attempting reconnect...")
                        self._attempt_reconnect()

            except Exception as e:
                logger.error(f"Error in capture loop: {e}")
                self._attempt_reconnect()

            # Slight sleep to match target FPS and not starve CPU
            sleep_time = max(0.001, (1.0 / max(1, self.fps_target)) - 0.005)
            time.sleep(sleep_time)

    def _attempt_reconnect(self) -> None:
        """Handle controlled reconnection sequence."""
        if not self.reconnect_enabled:
            self.state = StreamState.ERROR
            self.status_message = "Stream interrupted (reconnect disabled)"
            return

        self.state = StreamState.RECONNECTING
        self.reconnect_count += 1
        sanitized = sanitize_url(self.source)
        self.status_message = f"RECONNECTING ({self.reconnect_count}/{self.max_reconnect_attempts})..."
        logger.warning(f"Stream interrupted. Attempt {self.reconnect_count}/{self.max_reconnect_attempts} for '{sanitized}' in {self.reconnect_delay}s...")

        time.sleep(self.reconnect_delay)

        if self._connect():
            self.state = StreamState.CONNECTED
            self.status_message = f"CONNECTED ({sanitized})"
            self.reconnect_count = 0
            logger.info(f"Stream re-established successfully with '{sanitized}'.")
        elif self.reconnect_count >= self.max_reconnect_attempts:
            self.state = StreamState.ERROR
            self.status_message = f"CAMERA ERROR: Unable to reconnect to '{sanitized}'"
            logger.error(self.status_message)

    def read(self) -> Tuple[bool, Optional[Any]]:
        """
        Read the latest available frame.
        Returns:
            (ok, frame): True and current frame if active; False and None if camera error/disconnected.
        """
        with self._lock:
            if self._latest_frame is not None:
                # Return a copy to avoid concurrency issues during visualizer drawing
                frame = self._latest_frame.copy()
                return True, frame

        # If not connected yet or reconnecting
        if self.state in (StreamState.CONNECTED, StreamState.RECONNECTING):
            # Short wait for first frame
            time.sleep(0.02)
            with self._lock:
                if self._latest_frame is not None:
                    return True, self._latest_frame.copy()

        return False, None

    def get_status(self) -> Tuple[StreamState, str, float]:
        """Return (state, display_status_message, current_fps)."""
        return self.state, self.status_message, self._fps_actual

    def release(self) -> None:
        """Cleanly stop background thread and release OpenCV resources."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
            self._thread = None

        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

        self.state = StreamState.DISCONNECTED
        self.status_message = "Stream released"
        logger.info("Stream released cleanly.")
