"""
test_tracker.py
----------------
Unit tests for TargetConfirmationTracker: multi-frame confirmation,
safe response on target loss, max duration auto-cutoff, and emergency stop.
"""

import os
import sys
import time
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from tracker import TargetConfirmationTracker


@pytest.fixture
def tracker():
    cfg = {
        "tracking": {
            "min_confidence": 0.50,
            "confirm_consecutive_frames": 3,
            "persistence_frames": 2,
            "max_activation_duration_sec": 0.2,  # Short duration for test speed
            "cooldown_duration_sec": 0.1,
            "armed_by_default": False,
        }
    }
    return TargetConfirmationTracker(cfg)


def test_single_frame_detection_does_not_activate_pump(tracker):
    """Single positive frame must NOT immediately activate pump."""
    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    target, pump_active, status = tracker.update(det, (640, 480))
    assert tracker.consecutive_positive_frames == 1
    assert tracker.is_confirmed is False
    assert pump_active is False


def test_disarmed_state_prevents_pump_activation(tracker):
    """Even if fire is confirmed across 3 frames, pump remains OFF if DISARMED."""
    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    # Update 3 consecutive frames
    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    target, pump_active, status = tracker.update(det, (640, 480))

    assert tracker.is_confirmed is True
    assert pump_active is False  # Safe by default!
    assert "DISARMED" in status


def test_armed_state_activates_pump_on_confirmed_fire(tracker):
    """When armed and confirmed across 3 frames, pump turns ON."""
    tracker.arm()
    assert tracker.is_armed is True

    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    target, pump_active, status = tracker.update(det, (640, 480))

    assert tracker.is_confirmed is True
    assert pump_active is True
    assert "PUMP ACTIVE" in status


def test_target_loss_immediately_shuts_off_pump(tracker):
    """When fire is lost, pump turns OFF immediately (safe state)."""
    tracker.arm()
    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    # Confirm and activate pump
    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    _, pump_active, _ = tracker.update(det, (640, 480))
    assert pump_active is True

    # Flame lost on next frame
    _, pump_active, status = tracker.update([], (640, 480))
    assert pump_active is False
    assert "PUMP OFF" in status


def test_max_spray_duration_auto_cutoff(tracker):
    """Pump auto-deactivates after max_activation_duration_sec."""
    tracker.arm()
    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    # Confirm
    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    _, pump_active, _ = tracker.update(det, (640, 480))
    assert pump_active is True

    # Wait past max duration (0.2s in test fixture)
    time.sleep(0.25)
    _, pump_active, status = tracker.update(det, (640, 480))
    assert pump_active is False
    assert "COOLDOWN" in status


def test_emergency_stop(tracker):
    """Emergency stop immediately kills pump and locks out."""
    tracker.arm()
    det = [{"bbox": [100, 100, 200, 200], "confidence": 0.85, "centroid": (150, 150), "label": "fire"}]

    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    tracker.update(det, (640, 480))
    assert tracker.pump_active is True

    tracker.emergency_stop()
    assert tracker.pump_active is False
    assert tracker.is_armed is False
    assert tracker.emergency_stopped is True
