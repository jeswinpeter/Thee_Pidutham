"""
test_command_builder.py
-----------------------
Unit tests for command_builder module.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from command_builder import build_command, safe_command, parse_command


def test_pump_on_command():
    cmd = build_command(112.0, 75.0, pump=True)
    assert cmd == "X112Y75P1\n"


def test_pump_off_command():
    cmd = build_command(90.0, 90.0, pump=False)
    assert cmd == "X90Y90P0\n"


def test_safe_command():
    cmd = safe_command()
    assert cmd == "X90Y90P0\n"


def test_command_ends_with_newline():
    cmd = build_command(45, 135, True)
    assert cmd.endswith("\n")


def test_angle_clamping():
    # Exceeding 180 degrees should be clamped to 180
    cmd = build_command(250.0, 300.0, pump=False, pan_max=180, tilt_max=150)
    assert cmd == "X180Y150P0\n"

    # Below 0 degrees should be clamped to min
    cmd = build_command(-20.0, 10.0, pump=True, pan_min=0, tilt_min=30)
    assert cmd == "X0Y30P1\n"


def test_parse_valid_command():
    pan, tilt, pump = parse_command("X112Y75P1\n")
    assert pan == 112
    assert tilt == 75
    assert pump is True

    pan, tilt, pump = parse_command("X90Y90P0")
    assert pan == 90
    assert tilt == 90
    assert pump is False


def test_parse_invalid_command():
    with pytest.raises(ValueError):
        parse_command("INVALID_COMMAND")

    with pytest.raises(ValueError):
        parse_command("XabcY90P1\n")

    with pytest.raises(ValueError):
        parse_command("X90Y90P3\n")  # P must be 0 or 1
