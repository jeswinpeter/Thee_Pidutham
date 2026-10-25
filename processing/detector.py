"""
detector.py
-----------
FireDetector class: loads a YOLO model, validates its classes, and runs fire detection
on video frames with strict class filtering and comprehensive diagnostics.
"""

import os
import sys
import logging
from typing import List, Dict, Any, Optional, Tuple, Set
import numpy as np
import yaml
from ultralytics import YOLO


logger = logging.getLogger("FireGuard.Detector")


class ModelValidationError(Exception):
    """Raised when a model file is missing, incompatible, or lacks required fire classes."""
    pass


class FireDetector:
    """
    Wraps an Ultralytics YOLO model for fire and smoke detection.

    Validates that the model exists, contains recognized fire classes,
    filters out unrelated classes, and provides detailed startup diagnostics.
    """

    def __init__(self, config_or_path: Any = "config.yaml", camera_source: Any = None):
        """
        Initialize the FireDetector.

        Args:
            config_or_path: Path to YAML config file, or an already-loaded dict.
            camera_source: Optional camera source description for diagnostic display.
        """
        if isinstance(config_or_path, str):
            if not os.path.exists(config_or_path):
                raise FileNotFoundError(f"Configuration file not found: {config_or_path}")
            with open(config_or_path, "r", encoding="utf-8") as f:
                self.cfg = yaml.safe_load(f)
        else:
            self.cfg = config_or_path

        model_cfg = self.cfg.get("model", {})
        self.model_path = model_cfg.get("path", "processing/models/fire_model.pt")
        self.conf_threshold = float(model_cfg.get("confidence_threshold", 0.45))
        self.iou_threshold = float(model_cfg.get("iou_threshold", 0.45))
        self.imgsz = int(model_cfg.get("imgsz", 640))
        self.device = model_cfg.get("device", "") or None
        self.allow_demo_fallback = bool(model_cfg.get("allow_demo_fallback", False))

        # Target class configuration
        self.fire_class_names = [c.lower() for c in model_cfg.get("fire_classes", ["fire", "flame"])]
        self.smoke_class_names = [c.lower() for c in model_cfg.get("smoke_classes", ["smoke"])]
        self.target_class_names = set(self.fire_class_names + self.smoke_class_names)

        # Camera source for startup diagnostics
        if camera_source is None:
            stream_cfg = self.cfg.get("stream", {})
            self.camera_source = stream_cfg.get("source", 0)
        else:
            self.camera_source = camera_source

        self.model = None
        self.model_type = "Unknown"
        self.available_classes: Dict[int, str] = {}
        self.recognized_fire_ids: Dict[int, str] = {}
        self.is_demo_mode = False

        self._load_and_validate_model()
        self.print_startup_diagnostics()

    def _load_and_validate_model(self) -> None:
        """Validate path, load weights, and verify required fire classes."""
        target_path = self.model_path

        # Check if custom model exists
        if not os.path.exists(target_path):
            if not self.allow_demo_fallback:
                raise ModelValidationError(
                    f"\n[ERROR] Fire detection model weights not found at: '{target_path}'\n"
                    f"Corrective Actions:\n"
                    f"  1. Place a trained fire detection model (e.g., YOLOv8/YOLOv11 fire weights)\n"
                    f"     at '{target_path}'.\n"
                    f"  2. Refer to 'processing/models/README.md' for download links to verified community\n"
                    f"     fire detection weights or train your own using 'processing/training/train.py'.\n"
                    f"  3. Note: Smoke detection requires smoke-labelled training data.\n"
                    f"  4. For pipeline verification only (NO fire detection), set 'allow_demo_fallback: true'\n"
                    f"     in config.yaml or pass '--demo' flag."
                )
            else:
                fallback_path = "yolo11n.pt"
                if not os.path.exists(fallback_path):
                    # Also check project root if relative path differs
                    root_fallback = os.path.join(os.path.dirname(__file__), "..", "yolo11n.pt")
                    if os.path.exists(root_fallback):
                        fallback_path = root_fallback

                self.is_demo_mode = True
                target_path = fallback_path
                print(
                    "\n" + "=" * 70 + "\n"
                    "[CRITICAL NOTICE] Running in DIAGNOSTIC DEMO FALLBACK MODE\n"
                    f"Primary model '{self.model_path}' was not found.\n"
                    f"Loaded fallback weights: '{target_path}'.\n"
                    "WARNING: This is a general-purpose COCO model (detects person, chair, car, etc.).\n"
                    "IT DOES NOT DETECT FIRE! FireGuard will NOT treat general COCO objects as fire.\n"
                    "Place a real fire-trained model at the configured path for live operation.\n"
                    + "=" * 70 + "\n"
                )

        # Load YOLO model
        try:
            self.model = YOLO(target_path)
            self.model_type = getattr(self.model, "task", "detect")
        except Exception as e:
            raise ModelValidationError(f"Failed to load YOLO model from '{target_path}': {e}") from e

        # Inspect class names
        raw_names = getattr(self.model, "names", {})
        if isinstance(raw_names, dict):
            self.available_classes = {int(k): str(v) for k, v in raw_names.items()}
        elif isinstance(raw_names, (list, tuple)):
            self.available_classes = {i: str(v) for i, v in enumerate(raw_names)}
        else:
            self.available_classes = {}

        # Identify fire & smoke classes
        self.recognized_fire_ids = {}
        for cls_id, cls_name in self.available_classes.items():
            if cls_name.lower() in self.target_class_names:
                self.recognized_fire_ids[cls_id] = cls_name

        # If not running in demo fallback, strictly enforce that at least one fire class exists
        if not self.is_demo_mode and not self.recognized_fire_ids:
            available_summary = ", ".join(f"'{name}'" for name in list(self.available_classes.values())[:10])
            if len(self.available_classes) > 10:
                available_summary += f", ... (total {len(self.available_classes)} classes)"

            raise ModelValidationError(
                f"\n[ERROR] Model loaded from '{target_path}' does NOT contain any recognized fire classes!\n"
                f"Configured target classes: {list(self.target_class_names)}\n"
                f"Model's available classes: {available_summary}\n"
                f"Corrective Actions:\n"
                f"  - Do not use a generic COCO object model for fire detection.\n"
                f"  - Ensure your model was trained on a dataset containing 'fire', 'flame', or 'smoke'.\n"
                f"  - Check 'model.fire_classes' in config.yaml to ensure class name casing matches."
            )

    def print_startup_diagnostics(self) -> None:
        """Print clear, structured startup diagnostics to the console."""
        print("\n" + "=" * 60)
        print("          FIREGUARD MODEL & DETECTION DIAGNOSTICS")
        print("=" * 60)
        print(f" Loaded Model Path     : {self.model_path if not self.is_demo_mode else 'yolo11n.pt (DEMO)'}")
        print(f" Model Task / Type     : {self.model_type}")
        print(f" Device Used           : {self.device or 'auto (GPU if available, else CPU)'}")
        print(f" Confidence Threshold  : {self.conf_threshold:.2f} (IoU: {self.iou_threshold:.2f})")
        print(f" Input Image Size      : {self.imgsz}x{self.imgsz}")
        print(f" Selected Camera Source: {self.camera_source}")
        print(f" Total Model Classes   : {len(self.available_classes)}")

        if self.recognized_fire_ids:
            fire_summary = ", ".join(f"[ID {k}: '{v}']" for k, v in self.recognized_fire_ids.items())
            print(f" Recognized Fire Classes: {fire_summary}")
        else:
            print(" Recognized Fire Classes: NONE (Demo mode: General COCO classes will NOT trigger fire)")

        if self.is_demo_mode:
            print(" Operational Status    : [DEMO / DRY-RUN] - Replace with trained weights for fire safety")
        else:
            print(" Operational Status    : [READY] - Valid fire model loaded")
        print("=" * 60 + "\n")

    def detect(self, frame: Optional[np.ndarray]) -> List[Dict[str, Any]]:
        """
        Run inference on a single BGR frame.

        Args:
            frame: BGR numpy array from OpenCV (or None if capture failed).

        Returns:
            List of detection dictionaries, each containing:
                - 'bbox': [x1, y1, x2, y2] pixel coordinates
                - 'confidence': float (0.0 to 1.0)
                - 'centroid': (cx, cy) center pixel coordinates
                - 'label': str class name
                - 'class_id': int class index
        """
        # Validate input frame
        if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
            return []

        h, w = frame.shape[:2]
        if h <= 0 or w <= 0:
            return []

        # If in demo mode and no fire classes exist, never fabricate fire detections!
        if self.is_demo_mode and not self.recognized_fire_ids:
            return []

        try:
            results = self.model.predict(
                source=frame,
                conf=self.conf_threshold,
                iou=self.iou_threshold,
                imgsz=self.imgsz,
                device=self.device,
                verbose=False,
            )
        except Exception as e:
            logger.error(f"Inference error on frame: {e}")
            return []

        detections: List[Dict[str, Any]] = []
        if not results:
            return detections

        for result in results:
            if not hasattr(result, "boxes") or result.boxes is None:
                continue

            for box in result.boxes:
                try:
                    conf = float(box.conf[0])
                    if conf < self.conf_threshold:
                        continue

                    cls_id = int(box.cls[0])
                    # Strictly verify class is a recognized fire or smoke class
                    if cls_id not in self.recognized_fire_ids:
                        continue

                    label = self.recognized_fire_ids[cls_id]
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())

                    # Clamp bbox coordinates to frame boundaries
                    x1 = max(0, min(w - 1, x1))
                    y1 = max(0, min(h - 1, y1))
                    x2 = max(x1, min(w, x2))
                    y2 = max(y1, min(h, y2))

                    cx = int((x1 + x2) // 2)
                    cy = int((y1 + y2) // 2)

                    detections.append({
                        "bbox": [x1, y1, x2, y2],
                        "confidence": conf,
                        "centroid": (cx, cy),
                        "label": label,
                        "class_id": cls_id,
                    })
                except (IndexError, ValueError) as err:
                    logger.warning(f"Error parsing bounding box: {err}")
                    continue

        return detections
