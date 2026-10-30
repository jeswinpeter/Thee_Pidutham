"""
main.py
-------
FireGuard Processing Node — Entry Point

Run from the project root:
    python processing/main.py

Phase 1: Stream → Detect → Visualise → Log
Phase 2: + 4-second confirmation window → Dispatch to ESP32 over WiFi (UDP)

Toggle phases via config.yaml (communication.mode = "none" disables dispatch).
"""

import sys
import os
import cv2
import yaml

# Make sure imports resolve when running from project root
sys.path.insert(0, os.path.dirname(__file__))

from detector        import FireDetector
from stream_receiver import StreamReceiver
from visualizer      import Visualizer
from logger          import DetectionLogger
# Phase 2+ — imported but only used if dispatch is enabled
from coordinate_mapper  import CoordinateMapper
from command_builder    import build_command, safe_command
from fire_tracker       import FireConfirmTracker


def load_config(path: str = "config.yaml") -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


def get_dispatcher(cfg: dict):
    """Return the appropriate dispatcher based on config, or None for Phase 1."""
    comm = cfg.get("communication", {})
    mode = comm.get("mode", "none").lower()
    if mode == "serial":
        from serial_dispatcher import SerialDispatcher
        try:
            d = SerialDispatcher()
            d.open()
            return d
        except Exception as e:
            print(f"[WARNING] Serial dispatcher could not be opened: {e}")
            print("[INFO] Continuing in Phase 1 mode (video & detection only, actuator dispatch disabled).")
            return None
    elif mode == "udp":
        from udp_dispatcher import UDPDispatcher
        try:
            d = UDPDispatcher()
            d.open()
            return d
        except Exception as e:
            print(f"[WARNING] UDP dispatcher could not be opened: {e}")
            print("[INFO] Continuing in Phase 1 mode (video & detection only, actuator dispatch disabled).")
            return None
    else:
        # mode = "none" → Phase 1, no hardware needed
        print("[INFO] Hardware dispatch disabled (communication.mode = 'none'). Running in Phase 1.")
        return None


def main():
    config_path = "config.yaml"
    cfg         = load_config(config_path)

    # --- Initialise components ---
    stream     = StreamReceiver(config_path)
    detector   = FireDetector(config_path)
    visualizer = Visualizer()
    logger     = DetectionLogger(config_path)
    mapper     = CoordinateMapper(config_path)
    tracker    = FireConfirmTracker(config_path, mapper=mapper)
    dispatcher = get_dispatcher(cfg)

    window_title = "FireGuard - Live Detection"

    stream.open()
    print("[INFO] FireGuard running. Press 'q' or close the window to quit.")

    try:
        while True:
            ok, frame = stream.read()
            if not ok:
                print("[INFO] Stream ended or no frame received.")
                break

            # --- Core pipeline ---
            detections = detector.detect(frame)
            visualizer.draw(frame, detections)
            logger.log(detections)

            # --- Phase 2+: 4-second confirmation gate → dispatch ---
            best = (
                max(detections, key=lambda d: d["confidence"])
                if detections else None
            )
            state = tracker.update(best is not None, best)

            if dispatcher is not None:
                if state["confirmed"]:
                    # Fire confirmed: aim servos + activate pump
                    command = build_command(
                        state["pan"], state["tilt"], pump=True
                    )
                elif best is not None:
                    # Fire detected but not yet confirmed: track with servos,
                    # keep pump OFF until the confirmation window completes
                    command = build_command(
                        state["pan"], state["tilt"], pump=False
                    )
                else:
                    command = safe_command()   # no fire: centre + pump off

                dispatcher.send(command)

            # --- Display ---
            cv2.imshow(window_title, frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or cv2.getWindowProperty(window_title, cv2.WND_PROP_VISIBLE) < 1:
                print("[INFO] Quit requested.")
                break

    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by user.")

    finally:
        stream.release()
        logger.close()
        tracker.reset()
        if dispatcher:
            dispatcher.send(safe_command())   # safe state before closing
            dispatcher.close()
        cv2.destroyAllWindows()
        print("[INFO] Shutdown complete.")


if __name__ == "__main__":
    main()
