"""
command_builder.py
------------------
Builds, validates, and parses the ASCII command strings sent to the ESP32 actuator node.

Protocol Specification:
    "X<pan_angle>Y<tilt_angle>P<pump>\n"

    Fields:
      - X : Integer Pan servo angle (0 to 180 degrees)
      - Y : Integer Tilt servo angle (0 to 180 degrees)
      - P : Integer Pump activation flag (0 = OFF, 1 = ON)
      - \\n: Standard newline terminator

    Examples:
      - "X90Y90P0\\n"   -> Pan 90°, Tilt 90°, Pump OFF
      - "X112Y75P1\\n"  -> Pan 112°, Tilt 75°, Pump ON
"""

import re
from typing import Tuple


COMMAND_REGEX = re.compile(r"^X(\d{1,3})Y(\d{1,3})P([01])\n?$")


def build_command(
    pan: float,
    tilt: float,
    pump: bool,
    pan_min: float = 0.0,
    pan_max: float = 180.0,
    tilt_min: float = 0.0,
    tilt_max: float = 180.0,
) -> str:
    """
    Build and validate a hardware command string.

    Args:
        pan: Pan angle in degrees
        tilt: Tilt angle in degrees
        pump: True = pump ON, False = pump OFF
        pan_min, pan_max: Hardware boundary clamping for pan
        tilt_min, tilt_max: Hardware boundary clamping for tilt

    Returns:
        Formatted ASCII command string ending in newline, e.g. "X90Y90P0\\n"
    """
    clamped_pan = max(int(pan_min), min(int(pan_max), int(round(pan))))
    clamped_tilt = max(int(tilt_min), min(int(tilt_max), int(round(tilt))))
    pump_val = 1 if pump else 0

    return f"X{clamped_pan}Y{clamped_tilt}P{pump_val}\n"


def safe_command(pan: float = 90.0, tilt: float = 90.0) -> str:
    """Return a safe 'pump OFF' command for initializations, target loss, and shutdowns."""
    return build_command(pan, tilt, pump=False)


def parse_command(command_str: str) -> Tuple[int, int, bool]:
    """
    Parse and validate a command string.

    Args:
        command_str: ASCII string, e.g. "X90Y90P0\\n"

    Returns:
        (pan: int, tilt: int, pump: bool)

    Raises:
        ValueError if the command format is malformed or invalid.
    """
    match = COMMAND_REGEX.match(command_str.strip() + "\n")
    if not match:
        raise ValueError(f"Invalid command format: '{command_str.strip()}'")

    pan = int(match.group(1))
    tilt = int(match.group(2))
    pump = match.group(3) == "1"

    if not (0 <= pan <= 180):
        raise ValueError(f"Pan angle out of bounds (0-180): {pan}")
    if not (0 <= tilt <= 180):
        raise ValueError(f"Tilt angle out of bounds (0-180): {tilt}")

    return pan, tilt, pump
