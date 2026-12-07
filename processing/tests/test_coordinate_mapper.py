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
    """Pixel left of centre → inverted pan angle > 90°."""
    pan, _ = mapper.pixel_to_angles(100, 240)
    assert pan > 90.0


def test_right_pixel_pans_right(mapper):
    """Pixel right of centre → inverted pan angle < 90°."""
    pan, _ = mapper.pixel_to_angles(540, 240)
    assert pan < 90.0


def test_pan_uses_hfov_scale(mapper):
    """Full frame width should span camera_hfov scaled by left/right multipliers."""
    pan_left, _ = mapper.pixel_to_angles(0, 240)
    pan_right, _ = mapper.pixel_to_angles(640, 240)
    expected_span = 0.5 * mapper.hfov * (mapper.pan_left_scale + mapper.pan_right_scale)
    assert abs((pan_left - pan_right) - expected_span) < 0.2
    assert (90.0 - pan_right) > (pan_left - 90.0)


def test_tilt_never_goes_below_90_and_keeps_sensitivity(mapper):
    """Tilt never goes below 90° and keeps 120°/frame_h sensitivity above 90°."""
    _, tilt_top = mapper.pixel_to_angles(320, 0)
    _, tilt_mid_up = mapper.pixel_to_angles(320, 120)
    _, tilt_bottom = mapper.pixel_to_angles(320, 480)
    assert tilt_top == 150.0
    assert tilt_mid_up == 120.0
    assert tilt_bottom == 90.0
