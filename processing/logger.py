"""
logger.py
---------
Logs fire detection events to both the console and a CSV file.
Each row captures: timestamp, confidence, bounding box, and centroid.
"""

import csv
import logging
import os
import yaml
from datetime import datetime


class DetectionLogger:
    """
    Logs fire detection events.

    Usage:
        logger = DetectionLogger("config.yaml")
        logger.log(detections)   # call once per frame
    """

    CSV_HEADER = ["timestamp", "confidence", "x1", "y1", "x2", "y2", "cx", "cy"]

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        log_cfg        = cfg["logging"]
        self._to_file  = log_cfg["log_to_file"]
        self._log_path = log_cfg["log_path"]
        level_str      = log_cfg.get("console_level", "INFO")

        # Console logger
        logging.basicConfig(
            format="%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
            level=getattr(logging, level_str, logging.INFO),
        )
        self._console = logging.getLogger("FireGuard")

        # CSV file logger
        self._csv_file   = None
        self._csv_writer = None
        if self._to_file:
            os.makedirs(os.path.dirname(self._log_path), exist_ok=True)
            self._csv_file   = open(self._log_path, "a", newline="")
            self._csv_writer = csv.DictWriter(self._csv_file, fieldnames=self.CSV_HEADER)
            # Write header only if file is new/empty
            if os.path.getsize(self._log_path) == 0:
                self._csv_writer.writeheader()
            self._console.info(f"Detection log: {self._log_path}")

    def log(self, detections: list[dict]) -> None:
        """Log all detections from a single frame. No-op if list is empty."""
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            cx, cy          = det["centroid"]
            conf            = det["confidence"]
            ts              = datetime.now().isoformat(timespec="milliseconds")

            self._console.warning(
                f"FIRE | conf={conf:.2f} | bbox=({x1},{y1},{x2},{y2}) | centroid=({cx},{cy})"
            )

            if self._csv_writer:
                self._csv_writer.writerow({
                    "timestamp":  ts,
                    "confidence": round(conf, 4),
                    "x1": x1, "y1": y1, "x2": x2, "y2": y2,
                    "cx": cx, "cy": cy,
                })
                self._csv_file.flush()

    def close(self):
        """Close the CSV file cleanly on shutdown."""
        if self._csv_file:
            self._csv_file.close()
