"""
serial_dispatcher.py
--------------------
Sends command strings to the ESP32 actuator over a USB Serial connection.
Used during bench testing when the ESP32 is plugged in via USB.

Phase 3+ only. Safely skipped in Phase 1.
"""

import sys
import yaml

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


def find_usb_serial_port() -> str | None:
    """Attempt to detect a connected USB serial device."""
    if not SERIAL_AVAILABLE:
        return None
    try:
        ports = list(serial.tools.list_ports.comports())
        # First priority: Linux/macOS USB or ACM serial devices
        for p in ports:
            dev = p.device
            if any(k in dev for k in ("ttyUSB", "ttyACM", "tty.usb", "cu.usb")):
                return dev
        # On Windows or if hardware ID indicates USB
        for p in ports:
            if sys.platform.startswith("win") and p.device.startswith("COM"):
                return p.device
            if getattr(p, "hwid", None) and "USB" in p.hwid:
                return p.device
    except Exception:
        pass
    return None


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
        self.port  = comm.get("serial_port", "auto")
        self.baud  = comm.get("serial_baud", 115200)
        self._ser  = None

    def open(self):
        resolved_port = self.port

        if resolved_port == "auto":
            detected = find_usb_serial_port()
            if not detected:
                raise serial.SerialException(
                    "No USB serial device detected. Please connect your ESP32 or set communication.mode: 'none' in config.yaml."
                )
            resolved_port = detected

        # Detect Windows COM port configured on Linux / macOS
        elif not sys.platform.startswith("win") and resolved_port.startswith("COM"):
            detected = find_usb_serial_port()
            if detected:
                print(f"[INFO] '{resolved_port}' is a Windows port. Using detected port '{detected}' instead.")
                resolved_port = detected
            else:
                raise serial.SerialException(
                    f"'{resolved_port}' is a Windows port name and does not exist on Linux. "
                    f"Set serial_port to '/dev/ttyUSB0' or '/dev/ttyACM0' (or 'auto') in config.yaml."
                )

        self._ser = serial.Serial(resolved_port, self.baud, timeout=1, write_timeout=0.1)
        self.port = resolved_port
        print(f"[INFO] Serial opened: {self.port} @ {self.baud} baud")

    def send(self, command: str):
        if self._ser and self._ser.is_open:
            try:
                self._ser.write(command.encode("ascii"))
            except (serial.SerialTimeoutException, serial.SerialException):
                # Do not block or crash the video loop if serial device stops responding
                pass

    def close(self):
        if self._ser:
            self._ser.close()
            print("[INFO] Serial closed.")
