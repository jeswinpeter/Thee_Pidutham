"""
serial_dispatcher.py
--------------------
Sends command strings to the ESP32 actuator over a USB Serial connection.
Used during bench testing when the ESP32 is plugged in via USB.

Phase 3+ only. Safely skipped in Phase 1.
"""

import yaml

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


class SerialDispatcher:
    """
    Opens a Serial port and sends ASCII command strings.

    Usage:
        dispatcher = SerialDispatcher("config.yaml")
        dispatcher.open()
        dispatcher.send("X90Y90P1\n")
        dispatcher.close()
    """

    def __init__(self, config_path: str = "config.yaml"):
        if not SERIAL_AVAILABLE:
            raise ImportError(
                "pyserial is not installed. Run: pip install pyserial"
            )

        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        comm = cfg["communication"]
        self.port  = comm["serial_port"]
        self.baud  = comm["serial_baud"]
        self._ser  = None

    def open(self):
        self._ser = serial.Serial(self.port, self.baud, timeout=1, write_timeout=0.1)
        print(f"[INFO] Serial opened: {self.port} @ {self.baud} baud")

    def send(self, command: str):
        if self._ser and self._ser.is_open:
            try:
                self._ser.write(command.encode("ascii"))
            except (serial.SerialTimeoutException, serial.SerialException) as e:
                # Do not block or crash the video loop if serial device stops responding
                pass

    def close(self):
        if self._ser:
            self._ser.close()
            print("[INFO] Serial closed.")
