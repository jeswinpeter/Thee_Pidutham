"""
visualizer.py
-------------
High-clarity video overlay visualizer for FireGuard.

Displays:
  - Detection bounding boxes with true class name and confidence
  - Target center dot, optical center crosshair, and aim vector
  - Calculated pan & tilt angles vs raw pixel coordinates
  - System HUD: Camera status, FPS, Inference latency (ms)
  - Hardware status: Simulation / Live, Dispatcher status, ACK
  - Safety status: ARMED / DISARMED, PUMP ON / OFF, Cooldown
  - Interactive Calibration Mode ('C' key): concentric circles, grid, normalized coordinates
  - Keyboard control hints
"""

import time
from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np


# Palette (BGR format)
COLOR_FIRE_BOX     = (0, 69, 255)    # Orange-red
COLOR_CENTROID     = (0, 255, 255)   # Yellow
COLOR_CENTER_CROSS = (255, 255, 255) # White
COLOR_AIM_VECTOR   = (0, 255, 128)   # Bright green
COLOR_TEXT_WHITE   = (255, 255, 255)
COLOR_TEXT_GREEN   = (0, 255, 120)
COLOR_TEXT_RED     = (40, 40, 255)
COLOR_TEXT_YELLOW  = (0, 220, 255)
COLOR_TEXT_CYAN    = (255, 220, 0)
COLOR_BG_DARK      = (20, 20, 20)
COLOR_ALERT_BG     = (0, 0, 200)
COLOR_CALIB_GRID   = (100, 100, 100)
COLOR_CALIB_CIRCLE = (180, 180, 0)


class Visualizer:
    """
    Renders targeting overlays, safety telemetry, and calibration graphics on OpenCV frames.
    """

    def __init__(self):
        self._prev_frame_time = time.time()
        self.calibration_mode = False

    def toggle_calibration(self) -> bool:
        """Toggle calibration view overlay. Returns new state."""
        self.calibration_mode = not self.calibration_mode
        return self.calibration_mode

    def draw(
        self,
        frame: np.ndarray,
        detections: List[Dict[str, Any]],
        target_det: Optional[Dict[str, Any]],
        pan_angle: float,
        tilt_angle: float,
        pump_state: bool,
        is_armed: bool,
        is_simulation: bool,
        camera_status: str,
        tracker_status: str,
        inference_ms: float = 0.0,
        last_ack: str = "",
        mapper_details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Render all detection annotations and dashboard telemetry in-place.
        """
        if frame is None or frame.size == 0:
            return

        h, w = frame.shape[:2]
        cx_img = w // 2
        cy_img = h // 2

        # 1. Optical Center Crosshair
        cv2.line(frame, (cx_img - 15, cy_img), (cx_img + 15, cy_img), COLOR_CENTER_CROSS, 1)
        cv2.line(frame, (cx_img, cy_img - 15), (cx_img, cy_img + 15), COLOR_CENTER_CROSS, 1)
        cv2.circle(frame, (cx_img, cy_img), 4, COLOR_CENTER_CROSS, 1)

        # 2. Calibration Mode Overlay
        if self.calibration_mode:
            self._draw_calibration_overlay(frame, cx_img, cy_img, mapper_details)

        # 3. Detection Bounding Boxes
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            cx, cy = det["centroid"]
            conf = det["confidence"]
            label = det.get("label", "fire")

            # Draw bbox
            cv2.rectangle(frame, (x1, y1), (x2, y2), COLOR_FIRE_BOX, 2)
            # Centroid point
            cv2.circle(frame, (cx, cy), 5, COLOR_CENTROID, -1)

            # Label banner
            label_text = f"{label.upper()} {conf:.0%}"
            (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(frame, (x1, y1 - th - 6), (x1 + tw + 6, y1), COLOR_FIRE_BOX, -1)
            cv2.putText(
                frame, label_text, (x1 + 3, y1 - 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_TEXT_WHITE, 1, cv2.LINE_AA
            )

        # 4. Target Lock Vector (if confirmed target exists)
        if target_det is not None:
            tcx, tcy = target_det["centroid"]
            # Draw line from camera optical center to target centroid
            cv2.line(frame, (cx_img, cy_img), (tcx, tcy), COLOR_AIM_VECTOR, 2)
            # Highlight locked target with reticle
            cv2.circle(frame, (tcx, tcy), 12, COLOR_AIM_VECTOR, 2)

            # Aiming readout directly next to target
            target_info = f"Pixel:({tcx},{tcy}) -> Aim: X{int(pan_angle)} Y{int(tilt_angle)}"
            cv2.putText(
                frame, target_info, (tcx + 15, tcy + 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_TEXT_YELLOW, 1, cv2.LINE_AA
            )

        # 5. Top Alert Banner if Pump is Active or Fire Confirmed
        if pump_state:
            cv2.rectangle(frame, (0, 0), (w, 32), COLOR_ALERT_BG, -1)
            cv2.putText(
                frame, f"[!] FIRE SUPPRESSION ACTIVE [!]  Target: Pan {pan_angle:.1f}deg, Tilt {tilt_angle:.1f}deg",
                (12, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_TEXT_WHITE, 2, cv2.LINE_AA
            )
        elif len(detections) > 0:
            cv2.rectangle(frame, (0, 0), (w, 28), (0, 100, 200), -1)
            cv2.putText(
                frame, f"FIRE DETECTED - {tracker_status}",
                (12, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_TEXT_WHITE, 1, cv2.LINE_AA
            )

        # 6. Top-Right Telemetry & HUD Panel
        now = time.time()
        fps = 1.0 / max(1e-5, now - self._prev_frame_time)
        self._prev_frame_time = now

        hud_lines = [
            (f"FPS: {fps:.1f} | Latency: {inference_ms:.1f}ms", COLOR_TEXT_GREEN),
            (f"Camera: {camera_status}", COLOR_TEXT_CYAN),
            (f"Mode: {'SIMULATION' if is_simulation else 'HARDWARE LIVE'}", COLOR_TEXT_YELLOW if is_simulation else COLOR_TEXT_GREEN),
            (f"Safety: {'ARMED' if is_armed else 'DISARMED (SAFE)'}", COLOR_TEXT_RED if is_armed else COLOR_TEXT_CYAN),
            (f"Pump: {'ON (ACTIVE)' if pump_state else 'OFF'}", COLOR_TEXT_RED if pump_state else COLOR_TEXT_WHITE),
            (f"Servo: Pan {pan_angle:.1f}deg | Tilt {tilt_angle:.1f}deg", COLOR_TEXT_YELLOW),
            (f"Status: {tracker_status}", COLOR_TEXT_WHITE),
        ]
        if last_ack:
            hud_lines.append((f"Resp: {last_ack}", COLOR_TEXT_CYAN))

        # Draw HUD background
        hud_h = len(hud_lines) * 18 + 10
        hud_w = 310
        cv2.rectangle(frame, (w - hud_w - 8, 35), (w - 8, 35 + hud_h), COLOR_BG_DARK, -1)
        cv2.rectangle(frame, (w - hud_w - 8, 35), (w - 8, 35 + hud_h), (80, 80, 80), 1)

        y_offset = 52
        for line_text, col in hud_lines:
            cv2.putText(
                frame, line_text, (w - hud_w, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, col, 1, cv2.LINE_AA
            )
            y_offset += 18

        # 7. Bottom Keyboard Hint Bar
        bar_text = "[Q] Quit | [C] Calib Mode | [S] Toggle Sim | [A] Arm/Disarm | [E] Emergency Stop"
        cv2.rectangle(frame, (0, h - 22), (w, h), COLOR_BG_DARK, -1)
        cv2.putText(
            frame, bar_text, (10, h - 6),
            cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 200, 200), 1, cv2.LINE_AA
        )

    def _draw_calibration_overlay(
        self, frame: np.ndarray, cx: int, cy: int, details: Optional[Dict[str, Any]]
    ) -> None:
        """Render calibration grid, alignment rings, and coordinate readouts."""
        h, w = frame.shape[:2]

        # Alignment Circles
        cv2.circle(frame, (cx, cy), 60, COLOR_CALIB_CIRCLE, 1)
        cv2.circle(frame, (cx, cy), 130, COLOR_CALIB_CIRCLE, 1)
        cv2.circle(frame, (cx, cy), 200, COLOR_CALIB_CIRCLE, 1)

        # 1/4 Grid Lines
        cv2.line(frame, (w // 4, 0), (w // 4, h), COLOR_CALIB_GRID, 1)
        cv2.line(frame, (3 * w // 4, 0), (3 * w // 4, h), COLOR_CALIB_GRID, 1)
        cv2.line(frame, (0, h // 4), (w, h // 4), COLOR_CALIB_GRID, 1)
        cv2.line(frame, (0, 3 * h // 4), (w, 3 * h // 4), COLOR_CALIB_GRID, 1)

        # Calibration Box Readout in Lower-Left
        calib_text = [
            "--- CALIBRATION VIEW ---",
            f"Frame Center: ({cx}, {cy}) px",
            "Normalized Space: [-0.5, +0.5]",
            "Step 1: Aim camera at centered target (Crosshair)",
            "Step 2: Check Pan=90deg, Tilt=90deg",
            "Step 3: Move target to corners, verify limits",
        ]

        if details:
            nx, ny = details.get("normalized_coords", (0.0, 0.0))
            calib_text.insert(3, f"Normalized: nx={nx:+.3f}, ny={ny:+.3f}")
            fov = details.get("camera_fov", (60, 45))
            calib_text.insert(4, f"HFOV: {fov[0]}deg, VFOV: {fov[1]}deg")

        box_h = len(calib_text) * 16 + 10
        cv2.rectangle(frame, (8, h - 30 - box_h), (290, h - 26), COLOR_BG_DARK, -1)
        cv2.rectangle(frame, (8, h - 30 - box_h), (290, h - 26), COLOR_CALIB_CIRCLE, 1)

        y_txt = h - 20 - box_h + 14
        for line in calib_text:
            cv2.putText(
                frame, line, (14, y_txt),
                cv2.FONT_HERSHEY_SIMPLEX, 0.38, COLOR_TEXT_YELLOW, 1, cv2.LINE_AA
            )
            y_txt += 16
