"""
udp_dispatcher.py
-----------------
Sends command strings to the ESP32 actuator over UDP/WiFi.
Used in deployment when both laptop and ESP32 are on the same WiFi network.

Phase 3+ only. Safely skipped in Phase 1.
"""

import socket
import yaml


class UDPDispatcher:
    """
    Sends ASCII command strings over UDP.

    Usage:
        dispatcher = UDPDispatcher("config.yaml")
        dispatcher.open()
        dispatcher.send("X90Y90P1\n")
        dispatcher.close()
    """

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        comm      = cfg["communication"]
        self.ip   = comm["udp_ip"]
        self.port = comm["udp_port"]
        self._sock = None

    def open(self):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        print(f"[INFO] UDP dispatcher ready → {self.ip}:{self.port}")

    def send(self, command: str):
        if self._sock:
            self._sock.sendto(command.encode("ascii"), (self.ip, self.port))

    def close(self):
        if self._sock:
            self._sock.close()
            print("[INFO] UDP socket closed.")
