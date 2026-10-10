"""
coordinate_mapper.py
--------------------
Maps a pixel-space centroid (cx, cy) to servo pan/tilt angles (θx, θy).

The math:
  - The camera sees a rectangular field of view (HFOV x VFOV degrees).
  - A pixel at the horizontal centre maps to 90° (straight ahead).
  - Pixels to the left  → angle < 90°  (pan left)
  - Pixels to the right → angle > 90°  (pan right)
  - Same logic applies vertically for tilt.

Used in Phase 3+. Safe to import in Phase 1 — just not called yet.
"""

import yaml


class CoordinateMapper:
    """
    Converts pixel coordinates to servo angles.

    Usage:
        mapper = CoordinateMapper("config.yaml")
        pan, tilt = mapper.pixel_to_angles(cx, cy)
    """

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        t = cfg["targeting"]
        self.frame_w      = t["frame_width"]
        self.frame_h      = t["frame_height"]
        self.pan_min      = t["pan_min_angle"]
        self.pan_max      = t["pan_max_angle"]
        self.tilt_min     = t["tilt_min_angle"]
        self.tilt_max     = t["tilt_max_angle"]
        self.hfov         = t["camera_hfov"]
        self.vfov         = t["camera_vfov"]

    def pixel_to_angles(self, cx: int, cy: int) -> tuple[float, float]:
        """
        Convert centroid pixel (cx, cy) → (pan_angle, tilt_angle) in degrees.

        Returns:
            pan_angle  : horizontal servo angle (degrees)
            tilt_angle : vertical servo angle (degrees)
        """
        # Normalise to [-0.5, +0.5] range
        norm_x = (cx / self.frame_w) - 0.5   # positive → right
        norm_y = (cy / self.frame_h) - 0.5   # positive → down

        # Scale by FOV: offset from centre (degrees)
        pan_offset  =  norm_x * self.hfov
        tilt_offset = -norm_y * self.vfov    # invert Y: pixel↓ = tilt up

        # Centre angle is 90° (straight ahead)
        pan_angle  = 90.0 + pan_offset
        tilt_angle = 90.0 + tilt_offset

        # Clamp to safe servo range
        pan_angle  = max(self.pan_min,  min(self.pan_max,  pan_angle))
        tilt_angle = max(self.tilt_min, min(self.tilt_max, tilt_angle))

        return round(pan_angle, 1), round(tilt_angle, 1)
