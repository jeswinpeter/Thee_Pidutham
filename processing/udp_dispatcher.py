"""
udp_dispatcher.py
-----------------
Sends ASCII command strings to the ESP32 actuator over UDP/WiFi.

Features:
  - Simulation mode: allows testing without WiFi or network hardware.
  - Command throttling: limits packet generation to prevent WiFi congestion.
  - Deadband filtering: avoids sending duplicate commands.
  - Safe shutdown: sends pump OFF packet prior to socket teardown.
"""

import time
import socket
import logging
from typing import Any, Optional
import yaml
from command_builder import safe_command, parse_command


logger = logging.getLogger("FireGuard.UDPDispatcher")


class UDPDispatcher:
    """
    UDP/WiFi communications manager for the ESP32 actuation node.
    """

    def __init__(self, config_or_path: Any = "config.yaml", simulation_override: Optional[bool] = None):
        if isinstance(config_or_path, str):
            with open(config_or_path, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
        else:
            cfg = config_or_path

        comm = cfg.get("communication", {})
        self.ip = comm.get("udp_ip", "192.168.1.100")
        self.port = int(comm.get("udp_port", 5005))
        self.send_rate_hz = float(comm.get("send_rate_hz", 10.0))
        self.deadband_deg = float(comm.get("deadband_degrees", 1.0))

        if simulation_override is not None:
            self.simulation = simulation_override
        else:
            self.simulation = bool(comm.get("simulation", False))

        self._sock: Optional[socket.socket] = None
        self.is_connected = False
        self.last_sent_time = 0.0
        self.heartbeat_interval = 0.5

        self.last_pan: Optional[int] = None
        self.last_tilt: Optional[int] = None
        self.last_pump: Optional[bool] = None
        self.last_command_str = "None"
        self.last_ack_str = "None"

    def open(self) -> bool:
        """Initialize the UDP socket or engage simulation mode."""
        if self.simulation:
            print(f"[INFO] UDPDispatcher running in SIMULATION MODE.")
            self.is_connected = True
            return True

        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.settimeout(0.1)
            self.is_connected = True
            print(f"[INFO] UDP dispatcher ready -> {self.ip}:{self.port}")
            self.send(safe_command(), force=True)
            return True
        except Exception as e:
            print(f"[WARNING] Could not open UDP socket: {e}. Falling back to SIMULATION MODE.")
            self.simulation = True
            self.is_connected = True
            return True

    def send(self, command: str, force: bool = False) -> bool:
        """
        Send command to ESP32 over UDP with deadband and rate limiting.
        """
        now = time.time()
        min_period = 1.0 / max(1.0, self.send_rate_hz)

        try:
            pan, tilt, pump = parse_command(command)
        except ValueError as err:
            logger.error(f"Cannot dispatch invalid command: {err}")
            return False

        if not force:
            time_since_last = now - self.last_sent_time
            if time_since_last < min_period:
                return False

            if self.last_pan is not None and self.last_tilt is not None and self.last_pump is not None:
                pan_diff = abs(pan - self.last_pan)
                tilt_diff = abs(tilt - self.last_tilt)
                pump_changed = pump != self.last_pump

                if pan_diff < self.deadband_deg and tilt_diff < self.deadband_deg and not pump_changed:
                    if time_since_last < self.heartbeat_interval:
                        return False

        self.last_pan = pan
        self.last_tilt = tilt
        self.last_pump = pump
        self.last_sent_time = now
        self.last_command_str = command.strip()

        if self.simulation:
            self.last_ack_str = f"UDP_SIM_ACK:{self.last_command_str}"
            return True

        if self._sock:
            try:
                self._sock.sendto(command.encode("ascii"), (self.ip, self.port))
                return True
            except Exception as e:
                logger.warning(f"UDP packet send failed: {e}")
                self.last_ack_str = f"ERR:{e}"
                return False

        return False

    def close(self) -> None:
        """Send safe command and close UDP socket."""
        if self.is_connected:
            try:
                self.send(safe_command(), force=True)
            except Exception:
                pass

        if self._sock:
            try:
                self._sock.close()
                print("[INFO] UDP socket closed cleanly.")
            except Exception:
                pass
            self._sock = None

        self.is_connected = False
