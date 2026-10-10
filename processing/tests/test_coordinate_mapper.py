"""
test_coordinate_mapper.py
-------------------------
Unit tests for CoordinateMapper pixel-to-angle math.
Run with: pytest processing/tests/
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coordinate_mapper import CoordinateMapper


@pytest.fixture(scope="module")
def mapper():
    return CoordinateMapper("config.yaml")


def test_centre_maps_to_90(mapper):
    """Pixel at frame centre should map to 90° pan and 90° tilt."""
    pan, tilt = mapper.pixel_to_angles(320, 240)  # centre of 640x480
    assert abs(pan  - 90.0) < 1.0
    assert abs(tilt - 90.0) < 1.0


def test_angles_clamped(mapper):
    """Extreme pixel values must not exceed servo limits."""
    pan, tilt = mapper.pixel_to_angles(0, 0)
    assert pan  >= mapper.pan_min
    assert tilt >= mapper.tilt_min

    pan, tilt = mapper.pixel_to_angles(640, 480)
    assert pan  <= mapper.pan_max
    assert tilt <= mapper.tilt_max


def test_left_pixel_pans_left(mapper):
    """Pixel left of centre → pan angle < 90°."""
    pan, _ = mapper.pixel_to_angles(100, 240)
    assert pan < 90.0


def test_right_pixel_pans_right(mapper):
    """Pixel right of centre → pan angle > 90°."""
    pan, _ = mapper.pixel_to_angles(540, 240)
    assert pan > 90.0
