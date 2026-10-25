"""
main.py
-------
FireGuard Central Processing Node — Core Real-Time Application.

Pipeline:
  Video Stream -> YOLO Fire Inference -> Multi-Frame Confirmation & Tracking
  -> Coordinate Mapping -> ASCII Command Builder -> Serial / UDP Actuator Dispatch

Usage:
  python processing/main.py [options]

Options:
  --config PATH       Path to YAML config file (default: config.yaml)
  --source SOURCE     Camera index (0, 1) or stream URL (http://..., rtsp://...)
  --demo              Enable diagnostic demo fallback mode (for pipeline verification)
  --sim               Force simulation mode (no physical ESP32 required)
  --arm               Arm hardware actuation (pump active on confirmed fire)
  --mode MODE         Communication mode: 'serial', 'udp', or 'none' (default from config)
  --headless          Run without OpenCV GUI window (for servers or headless testing)
"""

import sys
import os
import time
import argparse
import logging
import cv2
import yaml

# Ensure imports resolve regardless of current working directory
sys.path.insert(0, os.path.dirname(__file__))

from detector import FireDetector, ModelValidationError
from stream_receiver import StreamReceiver, StreamState
from coordinate_mapper import CoordinateMapper
from tracker import TargetConfirmationTracker
from visualizer import Visualizer
from logger import DetectionLogger
from command_builder import build_command, safe_command


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="FireGuard Automated Fire Detection & Targeting System")
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml")
    parser.add_argument("--source", default=None, help="Camera index (0) or stream URL (http://... / rtsp://...)")
    parser.add_argument("--demo", action="store_true", help="Run with demo/test model fallback for pipeline verification")
    parser.add_argument("--sim", action="store_true", help="Force simulation mode (bypass serial hardware)")
    parser.add_argument("--arm", action="store_true", help="Arm pump actuation on startup (default is DISARMED)")
    parser.add_argument("--mode", choices=["serial", "udp", "none"], default=None, help="Communication mode")
    parser.add_argument("--headless", action="store_true", help="Run without graphical display window")
    return parser.parse_args()


def load_config(path: str = "config.yaml") -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_dispatcher(cfg: dict, sim_override: bool, mode_override: str = None):
    """Initialize Serial or UDP dispatcher based on config and CLI flags."""
    mode = (mode_override or cfg.get("communication", {}).get("mode", "serial")).lower()

    if mode == "serial":
        from serial_dispatcher import SerialDispatcher
        d = SerialDispatcher(cfg, simulation_override=sim_override)
        d.open()
        return d
    elif mode == "udp":
        from udp_dispatcher import UDPDispatcher
        d = UDPDispatcher(cfg, simulation_override=sim_override)
        d.open()
        return d
    else:
        print("[INFO] Communication mode is 'none'. Running in laptop-only detection mode.")
        return None


def main():
    args = parse_arguments()

    try:
        cfg = load_config(args.config)
    except Exception as e:
        print(f"[FATAL ERROR] Could not load config file '{args.config}': {e}")
        sys.exit(1)

    # CLI demo override
    if args.demo:
        cfg.setdefault("model", {})["allow_demo_fallback"] = True

    # CLI arm override
    if args.arm:
        cfg.setdefault("tracking", {})["armed_by_default"] = True

    sim_override = True if args.sim else None

    # --- Initialize Components ---
    print("\n[INFO] Initializing FireGuard System...")
    try:
        stream = StreamReceiver(cfg, source_override=args.source)
        detector = FireDetector(cfg, camera_source=stream.source)
        mapper = CoordinateMapper(cfg)
        tracker = TargetConfirmationTracker(cfg)
        visualizer = Visualizer()
        logger = DetectionLogger(cfg)
        dispatcher = get_dispatcher(cfg, sim_override=sim_override, mode_override=args.mode)
    except ModelValidationError as mve:
        print(mve)
        print("\n[INFO] Execution halted safely due to model configuration requirements.")
        sys.exit(1)
    except Exception as e:
        print(f"[FATAL ERROR] Initialization failed: {e}")
        sys.exit(1)

    window_title = "FireGuard — Fire Detection, Tracking & Actuation"
    if not args.headless:
        cv2.namedWindow(window_title, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_title, 960, 720)

    # Open video capture
    opened = stream.open()
    if not opened:
        print(f"[WARNING] Stream could not connect initially. Background reconnect will continue.")

    print("\n" + "=" * 60)
    print(" FireGuard is running. Controls:")
    print("   [Q] / ESC : Quit application safely")
    print("   [C]       : Toggle Calibration Mode & Crosshairs")
    print("   [S]       : Toggle Hardware Simulation Mode")
    print("   [A]       : Arm / Disarm Hardware Actuation")
    print("   [E]       : EMERGENCY STOP (Instant Shutoff)")
    print("=" * 60 + "\n")

    pan_angle = mapper.pan_center
    tilt_angle = mapper.tilt_center
    last_command = safe_command()

    try:
        while True:
            # 1. Capture Frame
            ok, frame = stream.read()
            stream_state, stream_msg, actual_fps = stream.get_status()

            if not ok or frame is None:
                # If stream is dropped or reconnecting, display standby canvas
                if not args.headless:
                    standby_canvas = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(
                        standby_canvas, f"CAMERA: {stream_msg}", (40, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2
                    )
                    cv2.imshow(window_title, standby_canvas)
                    key = cv2.waitKey(100) & 0xFF
                    if key in (ord("q"), ord("Q"), 27):
                        break
                else:
                    time.sleep(0.1)
                continue

            h, w = frame.shape[:2]

            # 2. Run Inference
            t0 = time.perf_counter()
            detections = detector.detect(frame)
            inference_ms = (time.perf_counter() - t0) * 1000.0

            # 3. Target Tracking & Confirmation Safety Filters
            target_det, pump_active, tracker_status = tracker.update(detections, (w, h))

            # 4. Coordinate Mapping & Command Synthesis
            mapper_details = None
            if target_det is not None:
                cx, cy = target_det["centroid"]
                pan_angle, tilt_angle = mapper.pixel_to_angles(cx, cy, frame_w=w, frame_h=h)
                mapper_details = mapper.get_calibration_details(cx, cy, frame_w=w, frame_h=h)
                command = build_command(
                    pan_angle, tilt_angle, pump=pump_active,
                    pan_min=mapper.pan_min, pan_max=mapper.pan_max,
                    tilt_min=mapper.tilt_min, tilt_max=mapper.tilt_max,
                )
            else:
                # Hold pan/tilt or center, but pump is always OFF
                command = safe_command(pan=pan_angle, tilt=tilt_angle)

            # 5. Dispatch Command to ESP32 / Simulation
            last_ack = ""
            if dispatcher is not None:
                dispatcher.send(command)
                last_ack = getattr(dispatcher, "last_ack_str", "")

            # 6. Logging
            if target_det is not None:
                logger.log_detection(
                    target_det, pan_angle, tilt_angle, pump_active,
                    tracker.is_armed, tracker.is_confirmed
                )

            # 7. Render Visualizer Overlays
            is_sim = getattr(dispatcher, "simulation", True) if dispatcher else True
            visualizer.draw(
                frame=frame,
                detections=detections,
                target_det=target_det,
                pan_angle=pan_angle,
                tilt_angle=tilt_angle,
                pump_state=pump_active,
                is_armed=tracker.is_armed,
                is_simulation=is_sim,
                camera_status=stream_msg,
                tracker_status=tracker_status,
                inference_ms=inference_ms,
                last_ack=last_ack,
                mapper_details=mapper_details,
            )

            # 8. GUI Display & Keyboard Input
            if not args.headless:
                cv2.imshow(window_title, frame)
                key = cv2.waitKey(1) & 0xFF

                if key in (ord("q"), ord("Q"), 27):  # 'q' or ESC
                    print("[INFO] Quit requested by user.")
                    break
                elif key in (ord("c"), ord("C")):    # 'c' toggle calibration mode
                    active = visualizer.toggle_calibration()
                    print(f"[INFO] Calibration Mode: {'ENABLED' if active else 'DISABLED'}")
                elif key in (ord("s"), ord("S")):    # 's' toggle simulation
                    if dispatcher:
                        dispatcher.simulation = not dispatcher.simulation
                        print(f"[INFO] Simulation Mode: {'ENABLED' if dispatcher.simulation else 'DISABLED'}")
                elif key in (ord("a"), ord("A")):    # 'a' toggle arm/disarm
                    armed = tracker.toggle_arm()
                    print(f"[SAFETY] Hardware State: {'ARMED' if armed else 'DISARMED'}")
                elif key in (ord("e"), ord("E")):    # 'e' emergency stop
                    tracker.emergency_stop()
                    if dispatcher:
                        dispatcher.send(safe_command(), force=True)
                    print("[SAFETY] EMERGENCY STOP TRIGGERED! Pump deactivated immediately.")

                # Handle window close button (X)
                if cv2.getWindowProperty(window_title, cv2.WND_PROP_VISIBLE) < 1:
                    print("[INFO] Window closed by user.")
                    break

    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by Ctrl+C.")

    finally:
        print("\n[INFO] Initiating clean shutdown...")
        # Guarantee safe pump-off command is transmitted
        if dispatcher:
            try:
                dispatcher.send(safe_command(), force=True)
                dispatcher.close()
            except Exception as e:
                print(f"[WARNING] Error closing dispatcher: {e}")

        tracker.disarm()
        stream.release()
        logger.close()
        if not args.headless:
            cv2.destroyAllWindows()
        print("[INFO] FireGuard shutdown complete. Hardware safe.")


if __name__ == "__main__":
    main()
