"""
coordinate_mapper.py
--------------------
Maps pixel centroid coordinates to normalized camera coordinates and servo pan/tilt angles.

Coordinate System:
  - Pixel space: (0, 0) is top-left, (frame_w, frame_h) is bottom-right.
  - Normalized camera space:
      nx = (cx / frame_w) - 0.5   [-0.5 (left) to +0.5 (right)]
      ny = (cy / frame_h) - 0.5   [-0.5 (top)  to +0.5 (bottom)]
  - Servo angle space:
      pan_angle  = pan_center  + (nx_effective * camera_hfov) + pan_trim
      tilt_angle = tilt_center + (ny_effective * camera_vfov) + tilt_trim
      (Clamped to [pan_min, pan_max] and [tilt_min, tilt_max])

Note: A 2D image does NOT provide 3D real-world depth/distance without stereo or range sensors.
This mapping estimates angular orientation relative to camera optical axis.
"""

import logging
from typing import Tuple, Dict, Any, Optional
import yaml


logger = logging.getLogger("FireGuard.CoordinateMapper")


class CoordinateMapper:
    """
    Translates 2D image coordinates to bounded pan/tilt servo angles with
    configurable calibration parameters, direction inversion, and trim offsets.
    """

    def __init__(self, config_or_path: Any = "config.yaml"):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        t = cfg.get("targeting", {})

        self.default_frame_w = int(t.get("frame_width", 640))
        self.default_frame_h = int(t.get("frame_height", 480))

        self.pan_min = float(t.get("pan_min_angle", 0.0))
        self.pan_max = float(t.get("pan_max_angle", 180.0))
        self.tilt_min = float(t.get("tilt_min_angle", 30.0))
        self.tilt_max = float(t.get("tilt_max_angle", 150.0))

        self.pan_center = float(t.get("pan_center_angle", 90.0))
        self.tilt_center = float(t.get("tilt_center_angle", 90.0))

        self.hfov = float(t.get("camera_hfov", 60.0))
        self.vfov = float(t.get("camera_vfov", 45.0))

        self.invert_pan = bool(t.get("invert_pan", False))
        self.invert_tilt = bool(t.get("invert_tilt", True))

        self.pan_trim = float(t.get("pan_trim_deg", 0.0))
        self.tilt_trim = float(t.get("tilt_trim_deg", 0.0))

        self._validate_config()

    def _validate_config(self) -> None:
        """Ensure servo boundaries and FOV angles are geometrically sensible."""
        if self.pan_min >= self.pan_max:
            raise ValueError(f"pan_min_angle ({self.pan_min}) must be < pan_max_angle ({self.pan_max})")
        if self.tilt_min >= self.tilt_max:
            raise ValueError(f"tilt_min_angle ({self.tilt_min}) must be < tilt_max_angle ({self.tilt_max})")
        if self.hfov <= 0 or self.vfov <= 0:
            raise ValueError(f"Camera FOV must be positive: HFOV={self.hfov}, VFOV={self.vfov}")
        if self.default_frame_w <= 0 or self.default_frame_h <= 0:
            raise ValueError("Frame dimensions must be positive integers")

    def pixel_to_normalized(
        self, cx: float, cy: float, frame_w: Optional[int] = None, frame_h: Optional[int] = None
    ) -> Tuple[float, float]:
        """
        Convert pixel coordinates (cx, cy) to normalized camera coordinates [-0.5, 0.5].

        Args:
            cx: Centroid horizontal pixel
            cy: Centroid vertical pixel
            frame_w: Current frame width (falls back to configured default)
            frame_h: Current frame height (falls back to configured default)

        Returns:
            (nx, ny): Normalized coordinates where (0.0, 0.0) is frame center.
        """
        w = frame_w if (frame_w is not None and frame_w > 0) else self.default_frame_w
        h = frame_h if (frame_h is not None and frame_h > 0) else self.default_frame_h

        # Clamp pixels within frame boundaries
        clamped_x = max(0.0, min(float(w), float(cx)))
        clamped_y = max(0.0, min(float(h), float(cy)))

        nx = (clamped_x / w) - 0.5
        ny = (clamped_y / h) - 0.5

        return round(nx, 4), round(ny, 4)

    def normalized_to_angles(self, nx: float, ny: float) -> Tuple[float, float]:
        """
        Convert normalized camera coordinates [-0.5, 0.5] to clamped servo pan and tilt angles.

        Args:
            nx: Normalized horizontal offset (-0.5=left, 0=center, +0.5=right)
            ny: Normalized vertical offset (-0.5=top, 0=center, +0.5=bottom)

        Returns:
            (pan_angle, tilt_angle): Bounded servo angles in degrees.
        """
        # Apply direction inversions
        eff_nx = -nx if self.invert_pan else nx
        eff_ny = -ny if self.invert_tilt else ny

        # Map normalized offset across camera field of view + trim
        pan_offset = eff_nx * self.hfov + self.pan_trim
        tilt_offset = eff_ny * self.vfov + self.tilt_trim

        pan_angle = self.pan_center + pan_offset
        tilt_angle = self.tilt_center + tilt_offset

        # Clamp strictly to hardware-safe limits
        clamped_pan = max(self.pan_min, min(self.pan_max, pan_angle))
        clamped_tilt = max(self.tilt_min, min(self.tilt_max, tilt_angle))

        return round(clamped_pan, 1), round(clamped_tilt, 1)

    def pixel_to_angles(
        self, cx: float, cy: float, frame_w: Optional[int] = None, frame_h: Optional[int] = None
    ) -> Tuple[float, float]:
        """
        End-to-end mapping from pixel coordinates (cx, cy) to servo angles.

        Returns:
            (pan_angle, tilt_angle): Clamped servo angles in degrees.
        """
        nx, ny = self.pixel_to_normalized(cx, cy, frame_w, frame_h)
        return self.normalized_to_angles(nx, ny)

    def get_calibration_details(
        self, cx: float, cy: float, frame_w: Optional[int] = None, frame_h: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Return complete mathematical breakdown for calibration display and debugging.
        """
        w = frame_w if (frame_w is not None and frame_w > 0) else self.default_frame_w
        h = frame_h if (frame_h is not None and frame_h > 0) else self.default_frame_h

        nx, ny = self.pixel_to_normalized(cx, cy, w, h)
        pan, tilt = self.normalized_to_angles(nx, ny)

        return {
            "pixel_coords": (int(cx), int(cy)),
            "frame_dims": (w, h),
            "normalized_coords": (nx, ny),
            "pan_angle": pan,
            "tilt_angle": tilt,
            "pan_limits": (self.pan_min, self.pan_max),
            "tilt_limits": (self.tilt_min, self.tilt_max),
            "camera_fov": (self.hfov, self.vfov),
            "inversions": {"pan": self.invert_pan, "tilt": self.invert_tilt},
        }
