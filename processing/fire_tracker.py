"""
fire_tracker.py
---------------
FireConfirmTracker — confirms a fire only after it has been detected
continuously for a configurable number of seconds.

Rationale:
  A single-frame false positive should never trigger the pump and servos.
  By requiring N seconds of uninterrupted detections we get a strong safety
  guarantee before any physical actuation occurs.

State machine (simple):
  IDLE       → fire seen for 1st time     → CONFIRMING (start timer)
  CONFIRMING → fire still present         → stay / advance timer
  CONFIRMING → fire disappears            → IDLE (reset timer)
  CONFIRMING → timer >= threshold         → CONFIRMED (trigger actuation)
  CONFIRMED  → fire disappears            → IDLE  (stop pump)
  CONFIRMED  → fire still present         → CONFIRMED (keep pump on)

Usage:
    tracker = FireConfirmTracker("config.yaml")

    # Inside your frame loop:
    best_det = max(detections, key=lambda d: d["confidence"]) if detections else None
    state    = tracker.update(best_det is not None, best_det)

    if state["confirmed"]:
        pan, tilt = state["pan"], state["tilt"]   # targeting angles
        # dispatch X{pan}Y{tilt}P1
    else:
        # dispatch safe command (centre, pump off)
"""

import time
import yaml


class FireConfirmTracker:
    """
    Tracks whether fire has been present long enough to warrant actuation.

    Attributes exposed via update() return dict:
        confirmed  (bool)   : True -> fire confirmed, actuate pump + servos
        pan        (float)  : Servo pan  angle (valid only when confirmed)
        tilt       (float)  : Servo tilt angle (valid only when confirmed)
        elapsed    (float)  : Seconds fire has been continuously detected
        threshold  (float)  : Seconds required to confirm
    """

    def __init__(self, config_path: str = "config.yaml", mapper=None):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        act_cfg = cfg.get("actuation", {})
        self.threshold: float = float(act_cfg.get("confirmation_seconds", 1.5))
        self.pump_hold_seconds: float = float(act_cfg.get("pump_hold_seconds", 3.0))
        self.center_delay_seconds: float = float(act_cfg.get("center_delay_seconds", 2.0))
        self.mapper = mapper  # CoordinateMapper instance

        self._fire_start = None   # monotonic timestamp (float or None)
        self._last_seen = None    # monotonic timestamp of last detection
        self._pump_until = None   # monotonic timestamp until which pump stays ON
        self._confirmed: bool = False
        self._last_pan: float = 90.0
        self._last_tilt: float = 90.0

    # ------------------------------------------------------------------
    def update(self, fire_present: bool, best_detection) -> dict:
        """
        Call once per frame.

        Args:
            fire_present    : True if at least one detection exists this frame
            best_detection  : The highest-confidence detection dict (or None)

        Returns:
            State dict -- see class docstring.
        """
        now = time.monotonic()

        if fire_present and best_detection is not None:
            # Fire is visible this frame
            self._last_seen = now
            if self._fire_start is None:
                self._fire_start = now  # start the clock
                print(
                    f"[TRACKER] Fire detected - confirming "
                    f"(need {self.threshold:.1f}s continuous)"
                )

            elapsed = now - self._fire_start

            # Update targeting angles every frame (smoothly tracks moving fire)
            if self.mapper is not None:
                cx, cy = best_detection["centroid"]
                self._last_pan, self._last_tilt = self.mapper.pixel_to_angles(cx, cy)

            if elapsed >= self.threshold:
                if not self._confirmed:
                    self._confirmed = True
                    print(
                        f"[TRACKER] FIRE CONFIRMED after {elapsed:.1f}s - "
                        f"ACTUATING pump + servos "
                        f"(pan={self._last_pan} deg, tilt={self._last_tilt} deg)"
                    )
                self._pump_until = now + self.pump_hold_seconds
            else:
                self._confirmed = False  # still counting down

        else:
            # No fire this frame
            if self._fire_start is not None or self._confirmed:
                print("[TRACKER] Fire lost - resetting confirmation timer.")
            self._fire_start = None
            self._confirmed = False
            elapsed = 0.0

        pump_on = self._pump_until is not None and now < self._pump_until
        if not pump_on:
            self._pump_until = None

        in_center_delay = (
            self._last_seen is not None
            and (now - self._last_seen) < self.center_delay_seconds
        )
        hold_target = fire_present or pump_on or in_center_delay

        return {
            "confirmed":   self._confirmed,
            "pump_on":     pump_on,
            "hold_target": hold_target,
            "pan":         self._last_pan,
            "tilt":        self._last_tilt,
            "elapsed":     elapsed if fire_present else 0.0,
            "threshold":   self.threshold,
        }

    # ------------------------------------------------------------------
    def reset(self):
        """Manually reset the tracker (e.g., on shutdown)."""
        self._fire_start = None
        self._last_seen  = None
        self._pump_until = None
        self._confirmed  = False
