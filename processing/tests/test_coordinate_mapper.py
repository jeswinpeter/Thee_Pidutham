"""
test_coordinate_mapper.py
-------------------------
Unit tests for CoordinateMapper pixel-to-angle math, bounds, and calibration.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from coordinate_mapper import CoordinateMapper


@pytest.fixture(scope="module")
def mapper():
    cfg = {
        "targeting": {
            "frame_width": 640,
            "frame_height": 480,
            "pan_min_angle": 0,
            "pan_max_angle": 180,
            "tilt_min_angle": 30,
            "tilt_max_angle": 150,
            "pan_center_angle": 90.0,
            "tilt_center_angle": 90.0,
            "camera_hfov": 60,
            "camera_vfov": 45,
            "invert_pan": False,
            "invert_tilt": True,
            "pan_trim_deg": 0.0,
            "tilt_trim_deg": 0.0,
        }
    }
    return CoordinateMapper(cfg)


def test_centre_maps_to_90(mapper):
    """Pixel at frame centre (320, 240) should map to 90° pan and 90° tilt."""
    pan, tilt = mapper.pixel_to_angles(320, 240)
    assert abs(pan - 90.0) < 0.1
    assert abs(tilt - 90.0) < 0.1


def test_normalized_coords(mapper):
    """Check normalized coordinate calculation: center should be (0.0, 0.0)."""
    nx, ny = mapper.pixel_to_normalized(320, 240)
    assert abs(nx) < 0.001
    assert abs(ny) < 0.001

    # Top-left corner
    nx, ny = mapper.pixel_to_normalized(0, 0)
    assert abs(nx - (-0.5)) < 0.001
    assert abs(ny - (-0.5)) < 0.001

    # Bottom-right corner
    nx, ny = mapper.pixel_to_normalized(640, 480)
    assert abs(nx - 0.5) < 0.001
    assert abs(ny - 0.5) < 0.001


def test_angles_clamped(mapper):
    """Extreme pixel values must clamp within configured servo bounds."""
    # Far beyond top-left
    pan, tilt = mapper.pixel_to_angles(-1000, -1000)
    assert mapper.pan_min <= pan <= mapper.pan_max
    assert mapper.tilt_min <= tilt <= mapper.tilt_max

    # Far beyond bottom-right
    pan, tilt = mapper.pixel_to_angles(5000, 5000)
    assert mapper.pan_min <= pan <= mapper.pan_max
    assert mapper.tilt_min <= tilt <= mapper.tilt_max


def test_left_pixel_pans_left(mapper):
    """Pixel left of centre -> pan angle < 90° (when invert_pan=False)."""
    pan, _ = mapper.pixel_to_angles(100, 240)
    assert pan < 90.0


def test_right_pixel_pans_right(mapper):
    """Pixel right of centre -> pan angle > 90° (when invert_pan=False)."""
    pan, _ = mapper.pixel_to_angles(540, 240)
    assert pan > 90.0


def test_inverted_pan():
    """When invert_pan=True, pixel to the right should decrease angle."""
    cfg = {
        "targeting": {
            "frame_width": 640,
            "frame_height": 480,
            "pan_min_angle": 0,
            "pan_max_angle": 180,
            "tilt_min_angle": 30,
            "tilt_max_angle": 150,
            "pan_center_angle": 90.0,
            "tilt_center_angle": 90.0,
            "camera_hfov": 60,
            "camera_vfov": 45,
            "invert_pan": True,
            "invert_tilt": False,
        }
    }
    inv_mapper = CoordinateMapper(cfg)
    pan, _ = inv_mapper.pixel_to_angles(540, 240)
    assert pan < 90.0


def test_dynamic_frame_resolution(mapper):
    """Verify that different dynamic frame resolutions are respected."""
    # Center of a 1280x720 frame
    pan, tilt = mapper.pixel_to_angles(640, 360, frame_w=1280, frame_h=720)
    assert abs(pan - 90.0) < 0.1
    assert abs(tilt - 90.0) < 0.1


def test_calibration_details(mapper):
    details = mapper.get_calibration_details(320, 240)
    assert "normalized_coords" in details
    assert "pan_angle" in details
    assert "tilt_angle" in details
    assert details["pan_angle"] == 90.0
