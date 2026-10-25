"""
tracker.py
----------
TargetConfirmationTracker: Multi-frame fire confirmation, target persistence,
spray duration limiter, cooldown management, and safety interlocks.

Safety Principles:
  1. No single-frame trigger: requires N consecutive frames with confidence >= threshold.
  2. Safe default: pump is electrically DISARMED by default and defaults to OFF.
  3. Safe on target loss: if fire detection is interrupted or lost, pump shuts OFF immediately.
  4. Max activation limiter: continuous spraying automatically cuts off after max_duration.
  5. Mandatory cooldown: enforces rest period after spraying to prevent flooding and pump damage.
  6. Emergency stop: one-click instant shutoff and hardware disarm.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple
import yaml


logger = logging.getLogger("FireGuard.Tracker")


class TargetConfirmationTracker:
    """
    Manages detection persistence, multi-frame target confirmation,
    auto-cutoff timers, cooldown windows, and pump arming states.
    """

    def __init__(self, config_or_path: Any = "config.yaml"):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        tr_cfg = cfg.get("tracking", {})
        self.min_confidence = float(tr_cfg.get("min_confidence", 0.50))
        self.confirm_consecutive_frames = int(tr_cfg.get("confirm_consecutive_frames", 3))
        self.persistence_frames = int(tr_cfg.get("persistence_frames", 5))
        self.max_activation_duration = float(tr_cfg.get("max_activation_duration_sec", 5.0))
        self.cooldown_duration = float(tr_cfg.get("cooldown_duration_sec", 2.0))
        self.is_armed = bool(tr_cfg.get("armed_by_default", False))

        # Dynamic Tracking State
        self.consecutive_positive_frames = 0
        self.missed_frames = 0
        self.is_confirmed = False
        self.current_target: Optional[Dict[str, Any]] = None

        # Pump & Timing State
        self.pump_active = False
        self.activation_start_time: Optional[float] = None
        self.cooldown_start_time: Optional[float] = None
        self.in_cooldown = False
        self.emergency_stopped = False
        self.status_message = "System Initialized - Standby"

    def arm(self) -> None:
        """Arm hardware actuation."""
        self.is_armed = True
        self.emergency_stopped = False
        logger.warning("[SAFETY] Hardware ARMED. Actuation is now live on confirmed fire.")

    def disarm(self) -> None:
        """Disarm hardware actuation (forces pump OFF)."""
        self.is_armed = False
        self.pump_active = False
        self.activation_start_time = None
        logger.info("[SAFETY] Hardware DISARMED. Pump locked OFF.")

    def toggle_arm(self) -> bool:
        """Toggle arm/disarm state. Returns new armed state."""
        if self.is_armed:
            self.disarm()
        else:
            self.arm()
        return self.is_armed

    def emergency_stop(self) -> None:
        """Emergency Stop: immediately shuts off pump, disarms hardware, and locks out."""
        self.emergency_stopped = True
        self.is_armed = False
        self.pump_active = False
        self.activation_start_time = None
        self.status_message = "EMERGENCY STOP ENGAGED"
        logger.critical("[SAFETY] EMERGENCY STOP ENGAGED! Pump forced OFF, hardware disarmed.")

    def update(
        self, detections: List[Dict[str, Any]], frame_dims: Tuple[int, int]
    ) -> Tuple[Optional[Dict[str, Any]], bool, str]:
        """
        Process current frame detections through safety filters and timers.

        Args:
            detections: List of detection dicts from FireDetector
            frame_dims: (frame_width, frame_height)

        Returns:
            (target_detection, pump_command_state, status_string)
        """
        now = time.time()

        # Handle Cooldown Timer
        if self.in_cooldown:
            if self.cooldown_start_time and (now - self.cooldown_start_time >= self.cooldown_duration):
                self.in_cooldown = False
                self.cooldown_start_time = None
                logger.info("Pump cooldown period ended. Ready.")
            else:
                remaining = self.cooldown_duration - (now - (self.cooldown_start_time or now))
                self.pump_active = False
                self.status_message = f"PUMP COOLDOWN ({remaining:.1f}s)"
                return self.current_target, False, self.status_message

        # Handle Emergency Stop state
        if self.emergency_stopped:
            self.pump_active = False
            self.status_message = "EMERGENCY STOP (Press 'A' to reset)"
            return None, False, self.status_message

        # Filter detections matching minimum confirmed confidence
        valid_candidates = [
            d for d in detections if d.get("confidence", 0.0) >= self.min_confidence
        ]

        if valid_candidates:
            # Spatial tracking: choose target closest to previous centroid if available
            if self.current_target is not None:
                prev_cx, prev_cy = self.current_target["centroid"]
                best_det = min(
                    valid_candidates,
                    key=lambda d: (d["centroid"][0] - prev_cx) ** 2 + (d["centroid"][1] - prev_cy) ** 2,
                )
            else:
                best_det = max(valid_candidates, key=lambda d: d["confidence"])

            self.current_target = best_det
            self.consecutive_positive_frames += 1
            self.missed_frames = 0

            # Multi-frame confirmation check
            if self.consecutive_positive_frames >= self.confirm_consecutive_frames:
                self.is_confirmed = True

                if self.is_armed:
                    # Target confirmed and armed: control pump duration
                    if not self.pump_active:
                        self.pump_active = True
                        self.activation_start_time = now
                        logger.warning(
                            f"[ACTUATION] Pump ON - Confirmed fire at {best_det['centroid']} "
                            f"(conf: {best_det['confidence']:.2f})"
                        )
                        self.status_message = "FIRE CONFIRMED - PUMP ACTIVE"
                    else:
                        active_duration = now - (self.activation_start_time or now)
                        if active_duration >= self.max_activation_duration:
                            # Auto cutoff to prevent pump burnout or water damage
                            self.pump_active = False
                            self.in_cooldown = True
                            self.cooldown_start_time = now
                            self.activation_start_time = None
                            logger.warning(
                                f"[SAFETY] Max spray duration ({self.max_activation_duration}s) reached. "
                                f"Entering cooldown."
                            )
                            self.status_message = "MAX SPRAY TIME - COOLDOWN ACTIVE"
                        else:
                            self.status_message = f"SPRAYING FIRE ({active_duration:.1f}s/{self.max_activation_duration:.0f}s)"
                else:
                    self.pump_active = False
                    self.status_message = f"FIRE CONFIRMED - DISARMED [AIM ONLY] (conf {best_det['confidence']:.0%})"
            else:
                self.is_confirmed = False
                self.pump_active = False
                self.status_message = (
                    f"DETECTING TARGET ({self.consecutive_positive_frames}/{self.confirm_consecutive_frames})"
                )

        else:
            # No valid detection in this frame
            if self.is_confirmed and self.missed_frames < self.persistence_frames:
                # Retain tracking vector briefly in case fire flickered
                self.missed_frames += 1
                # SAFETY CRITICAL: pump MUST immediately shut OFF when flame is lost!
                self.pump_active = False
                self.activation_start_time = None
                self.status_message = (
                    f"TARGET MOMENTARILY LOST ({self.missed_frames}/{self.persistence_frames}) - PUMP OFF"
                )
            else:
                # Reset tracking completely
                self.consecutive_positive_frames = 0
                self.missed_frames = 0
                self.is_confirmed = False
                self.current_target = None
                self.pump_active = False
                self.activation_start_time = None
                self.status_message = "NO FIRE DETECTED"

        return self.current_target, self.pump_active, self.status_message
