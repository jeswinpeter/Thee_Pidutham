# 💧 FireGuard Actuator Node (ESP32 DevKit)

This directory contains the firmware for the **Actuator Node**, which controls the pan/tilt servo motors and water suppression relay.

---

## 🔌 Hardware Wiring Diagram

| Component | ESP32 Pin | Power Connection | Notes |
|---|---|---|---|
| **Pan Servo (MG996R)** | GPIO 18 | External 5V - 6V (3A+) | Horizontal rotation (0° – 180°) |
| **Tilt Servo (MG996R)** | GPIO 19 | External 5V - 6V (3A+) | Vertical rotation (30° – 150°) |
| **Pump Relay Signal** | GPIO 23 | 5V / VCC | Controls 5V / 12V submersible pump |
| **Common Ground** | GND | Common GND | **CRITICAL: Connect ESP32 GND to external power supply GND** |

> [!CAUTION]
> **Do NOT power MG996R high-torque servos directly from the ESP32 3.3V or 5V pin!** Servos can draw peak currents exceeding 1.5A to 2.5A each under load, which will brown out the ESP32 and cause immediate resets. Always use an external 5V (3A–5A) power supply with common ground.

---

## 📡 Command Protocol

The actuator listens on USB Serial (`115200` baud) for newline-terminated ASCII packets:

```text
X<pan>Y<tilt>P<pump>\n
```

### Protocol Fields

- `X` : Integer Pan servo angle (`0` to `180` degrees, default `90`)
- `Y` : Integer Tilt servo angle (`30` to `150` degrees, default `90`)
- `P` : Integer Pump state (`0` = OFF, `1` = ON)
- `\n`: Packet delimiter

### Examples

- `X90Y90P0\n` : Servos at center (neutral), pump OFF (standby / watchdog keepalive).
- `X120Y75P1\n`: Servos aimed at target (120° pan, 75° tilt), water pump ACTIVE.

### Responses (ACK / Error)

- Success: `ACK:X120Y75P1\r\n`
- Malformed command: `ERR:MALFORMED_COMMAND:'...'\r\n`
- Corrupt packet / overflow: `ERR:BUFFER_OVERFLOW\r\n`

---

## 🛡️ Built-in Safety Features

1. **Hardware Watchdog (2000ms)**: If commands cease or communication drops for more than 2.0 seconds while the pump is ON, the ESP32 firmware automatically shuts the pump OFF.
2. **Angle Clamping**: Any commanded angle outside physical mechanical limits is clamped before PWM output.
3. **Boot Safety**: The pump relay GPIO is explicitly pulled to INACTIVE before pin configuration to prevent spurious pump bursts upon powering up.

---

## 🚀 How to Flash Firmware

1. Install [Arduino IDE](https://www.arduino.cc/en/software) or PlatformIO.
2. Install the **ESP32 by Espressif Systems** board package:
   - In Arduino IDE: `Tools` → `Board` → `Boards Manager` → Search `ESP32` → Install.
3. Install the **ESP32Servo** library:
   - In Arduino IDE: `Tools` → `Manage Libraries` → Search `ESP32Servo` by Kevin Harrington → Install.
4. Open `actuation/esp32_actuator.ino`.
5. Select `Tools` → `Board` → `ESP32 Dev Module`.
6. Select your COM port.
7. Click **Upload**.
8. Open the Serial Monitor at **115200 baud** to verify startup banner.
