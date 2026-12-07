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
        self.hfov            = t["camera_hfov"]
        self.vfov            = t["camera_vfov"]
        self.pan_left_scale  = float(t.get("pan_left_scale", 1.0))
        self.pan_right_scale = float(t.get("pan_right_scale", 1.0))

    def pixel_to_angles(self, cx: int, cy: int) -> tuple[float, float]:
        """
        Convert centroid pixel (cx, cy) → (pan_angle, tilt_angle) in degrees.

        Mapping:
            - cx=0 (left edge)   → pan_center + hfov/2  (inverted pan)
            - cx=frame_w (right) → pan_center - hfov/2  (inverted pan)
            - cy=0 (top edge)    → tilt_max             (servo tilts up)
            - cy=frame_h/2       → 90°                  (level)
            - cy>frame_h/2       → clamped to tilt_min  (90°, never tilts down)

        Returns:
            pan_angle  : horizontal servo angle (degrees)
            tilt_angle : vertical servo angle (degrees)
        """
        # Pan is inverted and scaled by camera_hfov (instead of full 0–180° range)
        # so servo movement matches the camera's actual field of view:
        #   left edge  (cx=0)        → 90 + hfov/2
        #   centre     (cx=frame_w/2)→ 90
        #   right edge (cx=frame_w)  → 90 - hfov/2
        pan_center = (self.pan_min + self.pan_max) / 2.0
        norm_x = (cx / self.frame_w) - 0.5
        pan_scale = self.pan_right_scale if norm_x > 0 else self.pan_left_scale
        pan_angle = pan_center - norm_x * self.hfov * pan_scale

        # Tilt preserves the original 120°/frame_h sensitivity (90° at centre,
        # tilt_max at top edge), while clamping at tilt_min (90°) so it never
        # tilts downward.
        tilt_span = 2.0 * (self.tilt_max - 90.0)
        tilt_angle = self.tilt_max - (cy / self.frame_h) * tilt_span

        # Clamp to safe servo range
        pan_angle  = max(self.pan_min,  min(self.pan_max,  pan_angle))
        tilt_angle = max(self.tilt_min, min(self.tilt_max, tilt_angle))

        return round(pan_angle, 1), round(tilt_angle, 1)
