"""
logger.py
---------
Logs fire detection events, targeting telemetry, and actuation decisions to CSV and console.
Distinguishes raw detections from confirmed pump activation events.
"""

import csv
import logging
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
import yaml


class DetectionLogger:
    """
    Central logging facility for FireGuard telemetry, detections, and actuation decisions.
    """

    CSV_HEADER = [
        "timestamp",
        "event_type",
        "label",
        "confidence",
        "x1", "y1", "x2", "y2",
        "cx", "cy",
        "pan_angle",
        "tilt_angle",
        "pump_active",
        "is_armed",
    ]

    def __init__(self, config_or_path: Any = "config.yaml"):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        log_cfg = cfg.get("logging", {})
        self._to_file = bool(log_cfg.get("log_to_file", True))
        self._log_path = log_cfg.get("log_path", "processing/logs/detections.csv")
        level_str = log_cfg.get("console_level", "INFO").upper()

        # Set up console logging
        logging.basicConfig(
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
            level=getattr(logging, level_str, logging.INFO),
        )
        self._console = logging.getLogger("FireGuard")

        self._csv_file = None
        self._csv_writer = None

        if self._to_file:
            os.makedirs(os.path.dirname(self._log_path), exist_ok=True)
            file_exists = os.path.exists(self._log_path) and os.path.getsize(self._log_path) > 0
            self._csv_file = open(self._log_path, "a", newline="", encoding="utf-8")
            self._csv_writer = csv.DictWriter(self._csv_file, fieldnames=self.CSV_HEADER)

            if not file_exists:
                self._csv_writer.writeheader()
                self._csv_file.flush()
            self._console.info(f"Telemetry and detection log: '{self._log_path}'")

    def log_detection(
        self,
        det: Dict[str, Any],
        pan: float,
        tilt: float,
        pump: bool,
        is_armed: bool,
        is_confirmed: bool,
    ) -> None:
        """Log a single detection along with targeting and actuation telemetry."""
        x1, y1, x2, y2 = det.get("bbox", [0, 0, 0, 0])
        cx, cy = det.get("centroid", (0, 0))
        conf = det.get("confidence", 0.0)
        label = det.get("label", "fire")
        ts = datetime.now().isoformat(timespec="milliseconds")

        event_type = "PUMP_ACTIVE" if pump else ("CONFIRMED" if is_confirmed else "CANDIDATE")

        if pump:
            self._console.warning(
                f"[ACTUATION] PUMP ON | {label} conf={conf:.2f} | centroid=({cx},{cy}) | Aim: X{int(pan)} Y{int(tilt)}"
            )
        elif is_confirmed:
            self._console.info(
                f"[TARGET] Confirmed {label} | conf={conf:.2f} | Aim: X{int(pan)} Y{int(tilt)} | Armed={is_armed}"
            )

        if self._csv_writer and self._csv_file:
            try:
                self._csv_writer.writerow({
                    "timestamp": ts,
                    "event_type": event_type,
                    "label": label,
                    "confidence": round(conf, 4),
                    "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                    "cx": cx, "cy": cy,
                    "pan_angle": round(pan, 1),
                    "tilt_angle": round(tilt, 1),
                    "pump_active": 1 if pump else 0,
                    "is_armed": 1 if is_armed else 0,
                })
                self._csv_file.flush()
            except Exception as e:
                self._console.error(f"Failed to write CSV row: {e}")

    def log_event(self, event_type: str, message: str) -> None:
        """Log system-level safety and communication events."""
        self._console.info(f"[{event_type}] {message}")
        if self._csv_writer and self._csv_file:
            try:
                self._csv_writer.writerow({
                    "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                    "event_type": event_type,
                    "label": message,
                    "confidence": 0.0,
                    "x1": 0, "y1": 0, "x2": 0, "y2": 0,
                    "cx": 0, "cy": 0,
                    "pan_angle": 90.0,
                    "tilt_angle": 90.0,
                    "pump_active": 0,
                    "is_armed": 0,
                })
                self._csv_file.flush()
            except Exception:
                pass

    def close(self) -> None:
        """Close log file."""
        if self._csv_file:
            try:
                self._csv_file.close()
            except Exception:
                pass
            self._csv_file = None
