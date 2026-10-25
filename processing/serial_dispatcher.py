"""
serial_dispatcher.py
--------------------
Transmits ASCII commands to the ESP32 actuator node over USB Serial.

Features:
  - Simulation mode: calculates and displays commands without requiring hardware or specific COM ports.
  - Automatic fallback: gracefully degrades to simulation if the configured COM port is unavailable.
  - Command throttling: limits transmission rate (e.g., 10 Hz) to avoid UART buffer overflow.
  - Deadband filtering: suppresses redundant transmission unless angles change or pump state changes.
  - Periodic heartbeat: ensures ESP32 hardware watchdog receives commands even when angles are stationary.
  - Safe state guarantee: sends pump OFF (P0) on open, target loss, and shutdown.
  - ACK processing: captures incoming ESP32 response strings when available.
"""

import time
import logging
from typing import Any, Optional
import yaml
from command_builder import safe_command, parse_command

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


logger = logging.getLogger("FireGuard.SerialDispatcher")


class SerialDispatcher:
    """
    Serial communications manager for the ESP32 actuation node.
    """

    def __init__(self, config_or_path: Any = "config.yaml", simulation_override: Optional[bool] = None):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        comm = cfg.get("communication", {})
        self.port = comm.get("serial_port", "COM3")
        self.baud = int(comm.get("serial_baud", 115200))
        self.send_rate_hz = float(comm.get("send_rate_hz", 10.0))
        self.deadband_deg = float(comm.get("deadband_degrees", 1.0))

        # Simulation mode priority: CLI override > config > default False
        if simulation_override is not None:
            self.simulation = simulation_override
        else:
            self.simulation = bool(comm.get("simulation", False))

        self._ser: Optional[Any] = None
        self.is_connected = False
        self.last_sent_time = 0.0
        self.heartbeat_interval = 0.5  # Send heartbeat at least twice a second to satisfy ESP32 watchdog

        # Tracking prior transmission for deadband filtering
        self.last_pan: Optional[int] = None
        self.last_tilt: Optional[int] = None
        self.last_pump: Optional[bool] = None
        self.last_command_str = "None"
        self.last_ack_str = "None"

    def open(self) -> bool:
        """
        Open the serial port or engage simulation mode.
        Returns True if operational (either hardware connected or simulation mode).
        """
        if self.simulation:
            print(f"[INFO] SerialDispatcher running in SIMULATION MODE (no hardware required).")
            self.is_connected = True
            return True

        if not SERIAL_AVAILABLE:
            print("[WARNING] 'pyserial' is not installed. Switching to SIMULATION MODE.")
            self.simulation = True
            self.is_connected = True
            return True

        try:
            self._ser = serial.Serial(
                self.port,
                self.baud,
                timeout=0.05,
                write_timeout=0.1,
            )
            self.is_connected = True
            print(f"[INFO] Serial connection established: {self.port} @ {self.baud} baud.")
            # Send initial safe state command (pump OFF)
            self.send(safe_command(), force=True)
            return True
        except Exception as e:
            print(
                f"[WARNING] Could not open serial port '{self.port}': {e}\n"
                f"          Automatically falling back to SIMULATION MODE for safe testing."
            )
            self.simulation = True
            self.is_connected = True
            self._ser = None
            return True

    def send(self, command: str, force: bool = False) -> bool:
        """
        Send a validated command string to the ESP32 (or simulation sink).

        Args:
            command: ASCII string, e.g. "X90Y90P0\\n"
            force: If True, bypasses throttling and deadband filters (used for state changes / shutdown)

        Returns:
            True if command was dispatched or processed in simulation.
        """
        now = time.time()
        min_period = 1.0 / max(1.0, self.send_rate_hz)

        # Parse command for validation and deadband checking
        try:
            pan, tilt, pump = parse_command(command)
        except ValueError as err:
            logger.error(f"Cannot dispatch invalid command: {err}")
            return False

        # Deadband and throttling logic
        if not force:
            time_since_last = now - self.last_sent_time
            if time_since_last < min_period:
                return False  # Throttle transmission rate

            # Check if values changed beyond deadband
            if self.last_pan is not None and self.last_tilt is not None and self.last_pump is not None:
                pan_diff = abs(pan - self.last_pan)
                tilt_diff = abs(tilt - self.last_tilt)
                pump_changed = pump != self.last_pump

                # If within deadband and heartbeat interval hasn't elapsed, skip
                if pan_diff < self.deadband_deg and tilt_diff < self.deadband_deg and not pump_changed:
                    if time_since_last < self.heartbeat_interval:
                        return False

        # Dispatch command
        self.last_pan = pan
        self.last_tilt = tilt
        self.last_pump = pump
        self.last_sent_time = now
        self.last_command_str = command.strip()

        if self.simulation:
            # Simulated dispatch
            self.last_ack_str = f"SIM_ACK:{self.last_command_str}"
            return True

        if self._ser and self._ser.is_open:
            try:
                self._ser.write(command.encode("ascii"))
                # Non-blocking check for incoming ACK
                if self._ser.in_waiting > 0:
                    ack_line = self._ser.readline().decode("ascii", errors="replace").strip()
                    if ack_line:
                        self.last_ack_str = ack_line
                return True
            except Exception as e:
                logger.warning(f"Serial transmission failed: {e}")
                self.last_ack_str = f"ERR:{e}"
                return False

        return False

    def close(self) -> None:
        """Send safe command (pump OFF) and cleanly close serial port."""
        if self.is_connected:
            try:
                self.send(safe_command(), force=True)
            except Exception:
                pass

        if self._ser:
            try:
                self._ser.close()
                print("[INFO] Serial connection closed cleanly.")
            except Exception:
                pass
            self._ser = None

        self.is_connected = False
