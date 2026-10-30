import socket
import time
import sys
from pathlib import Path

# Try loading from config.yaml, fall back to defaults if not found
CONFIG_FILE = Path(__file__).resolve().parent.parent / "config.yaml"
ESP32_IP = "10.181.39.142"
ESP32_PORT = 5005

if CONFIG_FILE.exists():
    try:
        import yaml
        with open(CONFIG_FILE, "r") as f:
            cfg = yaml.safe_load(f)
            ESP32_IP = cfg.get("communication", {}).get("udp_ip", ESP32_IP)
            ESP32_PORT = cfg.get("communication", {}).get("udp_port", ESP32_PORT)
    except Exception as e:
        print(f"[WARN] Could not parse config.yaml: {e}. Using fallback {ESP32_IP}:{ESP32_PORT}")


class ActuatorTester:
    def __init__(self, ip: str, port: int):
        self.ip = ip
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, pan: int, tilt: int, pump: int, repeat: int = 3):
        """Send command string and duplicate slightly to beat WiFi UDP packet drop."""
        cmd = f"X{int(pan)}Y{int(tilt)}P{int(pump)}\n"
        for _ in range(repeat):
            self.sock.sendto(cmd.encode("ascii"), (self.ip, self.port))
        return cmd.strip()

    def hold_state(self, pan: int, tilt: int, pump: int, duration_sec: float, interval_sec: float = 0.2):
        """Continuously refresh state to prevent ESP32 watchdog (3s) from triggering."""
        end_time = time.time() + duration_sec
        while time.time() < end_time:
            self.send(pan, tilt, pump, repeat=1)
            time.sleep(interval_sec)

    def test_centering(self):
        print("\n" + "="*50)
        print("STEP 1: Centering Servos & Ensuring Pump is OFF")
        print("="*50)
        print(" -> Command: Pan=90°, Tilt=90°, Pump=OFF")
        self.send(90, 90, 0, repeat=5)
        time.sleep(1.0)
        print(" [OK] Servos should now be centered at 90°.")

    def test_pan_servo(self):
        print("\n" + "="*50)
        print("STEP 2: Testing Pan Servo (Horizontal Axis)")
        print("="*50)
        
        print(" -> Moving Pan to 45° (Left)...")
        self.send(45, 90, 0, repeat=4)
        time.sleep(1.2)

        print(" -> Moving Pan to 135° (Right)...")
        self.send(135, 90, 0, repeat=4)
        time.sleep(1.2)

        print(" -> Returning Pan to Center (90°)...")
        self.send(90, 90, 0, repeat=4)
        time.sleep(1.0)
        print(" [OK] Pan servo sweep complete.")

    def test_tilt_servo(self):
        print("\n" + "="*50)
        print("STEP 3: Testing Tilt Servo (Vertical Axis)")
        print("="*50)

        print(" -> Moving Tilt to 60° (Down)...")
        self.send(90, 60, 0, repeat=4)
        time.sleep(1.2)

        print(" -> Moving Tilt to 120° (Up)...")
        self.send(90, 120, 0, repeat=4)
        time.sleep(1.2)

        print(" -> Returning Tilt to Center (90°)...")
        self.send(90, 90, 0, repeat=4)
        time.sleep(1.0)
        print(" [OK] Tilt servo sweep complete.")

    def test_pump_relay(self, pulse_duration: float = 1.5):
        print("\n" + "="*50)
        print(f"STEP 4: Testing Pump Relay ({pulse_duration}s pulse)")
        print("="*50)
        print(" -> Turning Pump ON now (Listen for relay click / motor spin)...")
        self.hold_state(90, 90, pump=1, duration_sec=pulse_duration)

        print(" -> Turning Pump OFF...")
        self.send(90, 90, pump=0, repeat=5)
        time.sleep(0.5)
        print(" [OK] Relay pulse test finished.")

    def test_full_sequence(self):
        print(f"Targeting ESP32 at {self.ip}:{self.port}")
        self.test_centering()
        self.test_pan_servo()
        self.test_tilt_servo()
        self.test_pump_relay(pulse_duration=4.5)

        # Final safety cleanup
        print("\n" + "="*50)
        print("FINAL: Returning to Safe State (X90 Y90 P0)")
        print("="*50)
        self.send(90, 90, 0, repeat=5)
        print("All hardware tests completed successfully!")

    def interactive_mode(self):
        print("\n--- Manual Interactive Control ---")
        print("Format: <pan> <tilt> <pump>  (e.g., '90 90 0' or '45 100 1')")
        print("Type 'q' or 'exit' to quit.\n")
        while True:
            try:
                line = input("Enter (Pan Tilt Pump) > ").strip()
                if not line:
                    continue
                if line.lower() in ("q", "quit", "exit"):
                    break
                parts = line.split()
                if len(parts) != 3:
                    print("Invalid format! Use: <pan 0-180> <tilt 30-150> <pump 0/1>")
                    continue
                p, t, pump = int(parts[0]), int(parts[1]), int(parts[2])
                cmd = self.send(p, t, pump, repeat=3)
                print(f"Sent: {cmd}")
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")
        self.send(90, 90, 0, repeat=5)
        print("\nReturned to safe state. Goodbye!")

    def close(self):
        self.sock.close()


def main():
    tester = ActuatorTester(ESP32_IP, ESP32_PORT)
    try:
        if len(sys.argv) > 1 and sys.argv[1] in ("-i", "--interactive"):
            tester.interactive_mode()
        else:
            tester.test_full_sequence()
            print("\nTip: Run with '-i' for interactive manual control:")
            print("     python3 processing/test_connection.py -i")
    finally:
        tester.close()


if __name__ == "__main__":
    main()