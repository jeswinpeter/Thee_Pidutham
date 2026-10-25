"""
test_stages.py
--------------
Automated smoke test verifying the configuration and state transitions
for Stages A, B, C, D, and E as specified in the PRD.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tracker import TargetConfirmationTracker
from coordinate_mapper import CoordinateMapper
from command_builder import build_command, safe_command


def test_stage_a_and_b_hardware_disconnected():
    """Verify that mode='none' disables dispatching."""
    from main import get_dispatcher
    cfg = {"communication": {"mode": "none", "simulation": True}}
    dispatcher = get_dispatcher(cfg, sim_override=True, mode_override="none")
    assert dispatcher is None


def test_stage_c_servo_simulation():
    """Verify simulation calculates bounded angles without physical serial hardware."""
    from main import get_dispatcher
    cfg = {
        "communication": {
            "mode": "serial",
            "simulation": True,
            "send_rate_hz": 10,
            "deadband_degrees": 1.0,
        }
    }
    dispatcher = get_dispatcher(cfg, sim_override=True)
    assert dispatcher is not None
    assert dispatcher.simulation is True
    assert dispatcher.is_connected is True

    # Send command in simulation mode
    cmd = build_command(120.0, 80.0, pump=False)
    success = dispatcher.send(cmd, force=True)
    assert success is True
    assert "SIM_ACK" in dispatcher.last_ack_str
    dispatcher.close()


def test_stage_d_servo_tracking_with_pump_locked_off():
    """Verify Stage D keeps pump locked OFF (disarmed) while allowing servo movement."""
    cfg = {
        "tracking": {
            "min_confidence": 0.50,
            "confirm_consecutive_frames": 2,
            "armed_by_default": False,
        },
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
    tracker = TargetConfirmationTracker(cfg)
    mapper = CoordinateMapper(cfg)

    assert tracker.is_armed is False

    # Simulate 2 confirmed detections at centroid (500, 300)
    det = [{"bbox": [450, 250, 550, 350], "confidence": 0.90, "centroid": (500, 300), "label": "fire"}]
    tracker.update(det, (640, 480))
    target, pump_active, status = tracker.update(det, (640, 480))

    assert tracker.is_confirmed is True
    assert pump_active is False  # PUMP MUST REMAIN OFF

    # Check that servos moved to target position
    pan, tilt = mapper.pixel_to_angles(target["centroid"][0], target["centroid"][1])
    assert pan > 90.0  # Target is to the right
    cmd = build_command(pan, tilt, pump=pump_active)
    assert "P0" in cmd  # Safe servo movement with pump OFF


def test_stage_e_pump_control_explicit_arming_required():
    """Verify Stage E requires explicit arming action to activate pump."""
    cfg = {
        "tracking": {
            "min_confidence": 0.50,
            "confirm_consecutive_frames": 2,
            "max_activation_duration_sec": 5.0,
            "cooldown_duration_sec": 2.0,
            "armed_by_default": False,
        }
    }
    tracker = TargetConfirmationTracker(cfg)
    det = [{"bbox": [450, 250, 550, 350], "confidence": 0.90, "centroid": (500, 300), "label": "fire"}]

    # Unarmed confirmation
    tracker.update(det, (640, 480))
    _, pump_active, _ = tracker.update(det, (640, 480))
    assert pump_active is False

    # Explicit arming action
    tracker.arm()
    assert tracker.is_armed is True

    # Now pump activates on confirmed target
    _, pump_active, status = tracker.update(det, (640, 480))
    assert pump_active is True
    assert "PUMP ACTIVE" in status

    # Emergency stop instantly disarms
    tracker.emergency_stop()
    assert tracker.pump_active is False
    assert tracker.is_armed is False
