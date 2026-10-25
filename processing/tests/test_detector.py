"""
test_detector.py
----------------
Unit tests for FireDetector class, model validation, and class filtering.
"""

import os
import sys
import pytest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from detector import FireDetector, ModelValidationError


def test_missing_model_raises_validation_error():
    """Verify that a non-existent model file raises ModelValidationError when fallback is disabled."""
    cfg = {
        "model": {
            "path": "processing/models/non_existent_weights.pt",
            "confidence_threshold": 0.45,
            "iou_threshold": 0.45,
            "imgsz": 640,
            "device": "",
            "allow_demo_fallback": False,
            "fire_classes": ["fire"],
        }
    }
    with pytest.raises(ModelValidationError) as excinfo:
        FireDetector(cfg)
    assert "weights not found" in str(excinfo.value)


def test_demo_fallback_loads():
    """Verify that demo fallback mode engages when explicitly enabled and base weights exist."""
    cfg = {
        "model": {
            "path": "processing/models/non_existent_weights.pt",
            "confidence_threshold": 0.45,
            "iou_threshold": 0.45,
            "imgsz": 640,
            "device": "",
            "allow_demo_fallback": True,
            "fire_classes": ["fire"],
        }
    }
    detector = FireDetector(cfg)
    assert detector.is_demo_mode is True


def test_generic_coco_model_never_returns_fire():
    """
    CRITICAL SAFETY REQUIREMENT:
    A generic COCO model (yolo11n.pt) must NEVER return everyday objects as fire.
    """
    cfg = {
        "model": {
            "path": "processing/models/non_existent_weights.pt",
            "confidence_threshold": 0.25,
            "iou_threshold": 0.45,
            "imgsz": 640,
            "device": "",
            "allow_demo_fallback": True,
            "fire_classes": ["fire", "flame"],
        }
    }
    detector = FireDetector(cfg)
    # yolo11n.pt has 80 classes, none of which are 'fire' or 'flame'
    assert len(detector.recognized_fire_ids) == 0

    # Blank or random image
    frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    detections = detector.detect(frame)
    # Must be strictly empty
    assert len(detections) == 0


def test_invalid_frames_handled_safely():
    """Verify that None or empty frames return empty list without crashing."""
    cfg = {
        "model": {
            "path": "processing/models/non_existent_weights.pt",
            "confidence_threshold": 0.45,
            "iou_threshold": 0.45,
            "imgsz": 640,
            "device": "",
            "allow_demo_fallback": True,
            "fire_classes": ["fire"],
        }
    }
    detector = FireDetector(cfg)

    assert detector.detect(None) == []
    assert detector.detect(np.array([])) == []
    assert detector.detect(np.zeros((0, 0, 3), dtype=np.uint8)) == []
