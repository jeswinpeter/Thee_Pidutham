"""
command_builder.py
------------------
Builds the ASCII command string sent to the ESP32 actuator.

Protocol:
    "X<pan_angle>Y<tilt_angle>P<pump>\n"

    Examples:
        "X90Y90P0\n"   → centre, pump off  (no fire)
        "X112Y75P1\n"  → aimed at fire, pump on

Keeping this in its own file makes it trivial to change the protocol
without touching dispatcher logic.
"""


def build_command(pan: float, tilt: float, pump: bool) -> str:
    """
    Build the command string for the ESP32 actuator.

    Args:
        pan  : Pan servo angle in degrees (0–180)
        tilt : Tilt servo angle in degrees (0–180)
        pump : True = pump on, False = pump off

    Returns:
        ASCII command string, e.g. "X112Y75P1\n"
    """
    pump_val = 1 if pump else 0
    return f"X{int(pan)}Y{int(tilt)}P{pump_val}\n"


def safe_command() -> str:
    """Return the default 'centre + pump off' command (used as watchdog reset)."""
    return build_command(90, 90, False)
