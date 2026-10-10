"""
test_detector.py
----------------
Unit tests for FireDetector.
Run with: pytest processing/tests/
"""
import pytest
import cv2
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from detector import FireDetector


@pytest.fixture(scope="module")
def detector():
    return FireDetector("config.yaml")


def test_detect_returns_list(detector):
    """detect() should always return a list, even on a blank frame."""
    blank_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    results = detector.detect(blank_frame)
    assert isinstance(results, list)


def test_detection_keys(detector):
    """Each detection dict must have the expected keys."""
    sample_path = os.path.join(os.path.dirname(__file__), "fixtures", "fire_sample.jpg")
    if not os.path.exists(sample_path):
        pytest.skip("No fixture image found — add one to tests/fixtures/")

    frame = cv2.imread(sample_path)
    results = detector.detect(frame)

    for det in results:
        assert "bbox"       in det
        assert "confidence" in det
        assert "centroid"   in det
        assert "label"      in det
        assert len(det["bbox"]) == 4
        assert 0.0 <= det["confidence"] <= 1.0
