"""
visualizer.py
-------------
Draws detection results onto a frame for real-time display.
Keeps all OpenCV drawing code in one place — nothing else should call cv2.rectangle etc.
"""

import cv2
import time


# --- Colour palette (BGR) ---
COLOUR_BOX       = (0, 80, 255)    # vivid orange-red for bounding box
COLOUR_CENTROID  = (0, 255, 255)   # yellow dot at fire centre
COLOUR_LABEL_BG  = (0, 50, 180)    # dark label background
COLOUR_LABEL_FG  = (255, 255, 255) # white label text
COLOUR_FPS       = (180, 255, 100) # green FPS counter
COLOUR_ALERT     = (0, 0, 220)     # red alert banner


class Visualizer:
    """Draws bounding boxes, labels, centroid dots, FPS, and alert banner."""

    def __init__(self):
        self._prev_time = time.time()

    def draw(self, frame, detections: list[dict]) -> None:
        """
        Mutates frame in-place with all detection overlays.

        Args:
            frame:      BGR numpy array (from OpenCV)
            detections: list of dicts from FireDetector.detect()
        """
        fire_detected = len(detections) > 0

        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            cx, cy          = det["centroid"]
            conf            = det["confidence"]
            label_text      = f"FIRE {conf:.0%}"

            # Bounding box
            cv2.rectangle(frame, (x1, y1), (x2, y2), COLOUR_BOX, 2)

            # Centroid dot
            cv2.circle(frame, (cx, cy), 5, COLOUR_CENTROID, -1)

            # Label background + text
            (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(frame, (x1, y1 - th - 8), (x1 + tw + 4, y1), COLOUR_LABEL_BG, -1)
            cv2.putText(
                frame, label_text,
                (x1 + 2, y1 - 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOUR_LABEL_FG, 2
            )

        # Alert banner when fire is present
        if fire_detected:
            h, w = frame.shape[:2]
            cv2.rectangle(frame, (0, 0), (w, 36), COLOUR_ALERT, -1)
            cv2.putText(
                frame, "⚠  FIRE DETECTED  ⚠",
                (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOUR_LABEL_FG, 2
            )

        # FPS counter (top-right corner)
        now  = time.time()
        fps  = 1.0 / (now - self._prev_time + 1e-9)
        self._prev_time = now
        fps_text = f"FPS: {fps:.1f}"
        (fw, _), _ = cv2.getTextSize(fps_text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
        h, w = frame.shape[:2]
        cv2.putText(
            frame, fps_text,
            (w - fw - 10, 24),
            cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOUR_FPS, 1
        )
