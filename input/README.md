# 📷 FireGuard Input Node (ESP32-CAM)

This directory contains the firmware for the **ESP32-CAM Input Node**, which captures video frames using the onboard OV2640 sensor and streams them as HTTP MJPEG over WiFi.

---
Run Cheyan

.\.venv\Scripts\python.exe processing/main.py --source 0 --mode none

## 🚀 Setup & Flashing Instructions

### 1. Hardware Required
- AI-Thinker ESP32-CAM module
- FTDI USB-to-UART programmer (set to **3.3V** or **5V** according to your board's VCC pin)
- Jumper wires

### 2. Wiring for Flashing
| FTDI Programmer | ESP32-CAM |
|---|---|
| **VCC (5V)** | 5V |
| **GND** | GND |
| **TX** | U0R (GPIO 3) |
| **RX** | U0T (GPIO 1) |
| **GPIO 0** | **GND** (Required during flash mode) |

> [!IMPORTANT]
> Connect **GPIO 0 to GND** before plugging in the USB cable to enter flash download mode.
> After uploading, **disconnect GPIO 0 from GND** and press the reset button (RST) to boot the camera.

### 3. Software Configuration
1. Open `input/config.h`.
2. Edit `WIFI_SSID` and `WIFI_PASSWORD` to match your 2.4 GHz WiFi network:
   ```c
   #define WIFI_SSID     "YourNetworkName"
   #define WIFI_PASSWORD "YourNetworkPassword"
   ```
3. Open `input/esp32_cam.ino` in Arduino IDE.
4. Select `Tools` → `Board` → `AI Thinker ESP32-CAM`.
5. Select your COM port.
6. Click **Upload**.
7. Open the Serial Monitor at **115200 baud** and press RST.
8. Note the stream URL printed to the Serial Monitor:
   ```text
   Camera Stream URL: http://192.168.1.150:81/stream
   ```

---

## 📱 Alternative Camera Options (Phone as Camera)

If an ESP32-CAM is not available, you can use your smartphone as the camera:

### Android Phone:
1. Connect your Android phone to the same Wi-Fi network as your laptop.
2. Install **IP Webcam** by Pavel Khlebovich from Google Play Store.
3. Open the app, scroll to the bottom, and tap **Start Server**.
4. Note the URL displayed on the phone screen (e.g., `http://192.168.1.50:8080`).
5. The video stream URL for OpenCV is:
   ```text
   http://192.168.1.50:8080/video
   ```
6. Run FireGuard with:
   ```bash
   python processing/main.py --source "http://192.168.1.50:8080/video"
   ```

### iPhone:
1. Connect your iPhone to the same Wi-Fi network as your laptop.
2. Install **DroidCam Webcam & OBS Camera** or **Camo** from the App Store.
3. Start the app to reveal the IP stream URL (e.g., `http://192.168.1.50:4747/video`).
4. Pass this URL via the `--source` parameter or in `config.yaml`.
