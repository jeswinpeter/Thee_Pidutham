# 🔥 Thee Pidutham / FireGuard 🔥
### Smart Vision-Based Automatic Fire Detection & Targeted Suppression System

FireGuard is an embedded + AI system that detects fire in real-time using computer vision and automatically directs a motorized water suppression nozzle toward the detected flame — with no human intervention.

---

## 🏗️ System Architecture

- **Camera Sources:** Laptop webcam, Android phone (IP Webcam), iPhone (DroidCam/Camo/RTSP), or ESP32-CAM.
- **Laptop (Central Processing Node):** Runs YOLO fire detection model, multi-frame target confirmation, coordinate mapping from pixel space to servo angles, and safety interlocks.
- **Actuator Node (ESP32 DevKit):** Controls Pan servo (X-axis), Tilt servo (Y-axis), and 5V water pump relay with hardware safety watchdog.
- **Communication:** USB Serial (`115200` baud) or UDP/WiFi sending ASCII packets (`X<pan>Y<tilt>P<pump>\n`).

```text
┌─────────────────────────────────────────────────────────────────┐
│                        LAPTOP (Central Node)                    │
│                                                                 │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────┐  │
│  │  Stream      │───▶│  YOLO Fire       │───▶│  Target      │  │
│  │  Receiver    │    │  Detector        │    │  Tracker     │  │
│  └──────────────┘    └──────────────────┘    └──────┬───────┘  │
│                                                      │          │
│                                              ┌───────▼──────┐  │
│                                              │  Coordinate  │  │
│                                              │  Mapper      │  │
│                                              └───────┬──────┘  │
│                                                      │          │
│                                              ┌───────▼──────┐  │
│                                              │  Command     │  │
│                                              │  Dispatcher  │  │
│                                              └───────┬──────┘  │
└──────────────────────────────────────────────────────┼─────────┘
                                                        │ USB Serial / WiFi
         ┌──────────────────────────────────────────────┘
         │
┌────────▼──────────────────┐         ┌──────────────────────────┐
│   ESP32-CAM (Optional)    │         │   ESP32 (Actuator Node)  │
│   - Captures video        │         │   - Pan servo (GPIO 18)  │
│   - Streams over WiFi     │         │   - Tilt servo (GPIO 19) │
│   - MJPEG HTTP stream     │         │   - Pump relay (GPIO 23) │
│   - Port 81 /stream       │         │   - Hardware Watchdog    │
└───────────────────────────┘         └──────────────────────────┘
```

---

## 📦 Installation & Setup

### 1. Prerequisites
- Python 3.10 to 3.12
- PowerShell (Windows) or Bash (Linux/macOS)
- Git

### 2. Virtual Environment & Dependencies
Run the following in PowerShell from the project root:

```powershell
# Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 🏋️ Model Weights Setup

> [!IMPORTANT]
> **Pretrained COCO models (like base `yolo11n.pt`) DO NOT detect fire.**
> FireGuard will not treat general COCO objects (e.g. people or chairs) as fire. You must provide a custom fire-trained model.

### Adding Your Trained Fire Model
1. Place your trained Ultralytics YOLO fire weights file at:
   ```text
   processing/models/fire_model.pt
   ```
2. Verify class names in `config.yaml`:
   ```yaml
   model:
     path: "processing/models/fire_model.pt"
     fire_classes: ["fire", "flame"]
   ```

### Training Your Own Fire Weights
```powershell
python processing/training/train.py --data path/to/dataset/data.yaml --epochs 50
```

### Measuring Accuracy (Validation)
```powershell
python processing/training/validate.py --weights processing/models/fire_model.pt --data path/to/dataset/data.yaml
```

> [!NOTE]
> Smoke detection requires training data specifically annotated with smoke bounding boxes. A model trained only on flames will not reliably detect smoke.

---

## 📱 Camera Setup (Webcam vs. Phone vs. ESP32-CAM)

### 1. Laptop Webcam
In `config.yaml`, set:
```yaml
stream:
  source_type: "webcam"
  source: 0
```
Or specify via command line:
```powershell
python processing/main.py --source 0
```

### 2. Android Phone as Camera (IP Webcam)
1. Connect Android phone and laptop to the **same Wi-Fi network**.
2. Install **IP Webcam** by Pavel Khlebovich from Google Play Store.
3. Open the app, scroll to the bottom, and tap **Start Server**.
4. Note the URL shown on the phone screen (e.g., `http://192.168.1.50:8080`).
5. Launch FireGuard with:
   ```powershell
   python processing/main.py --source "http://192.168.1.50:8080/video"
   ```

### 3. iPhone as Camera (DroidCam / Camo)
1. Connect iPhone and laptop to the **same Wi-Fi network**.
2. Install **DroidCam Webcam & OBS Camera** from the App Store.
3. Start the app to display the stream URL (e.g., `http://192.168.1.50:4747/video`).
4. Launch FireGuard with:
   ```powershell
   python processing/main.py --source "http://192.168.1.50:4747/video"
   ```

### 4. ESP32-CAM
Flash the firmware in `input/esp32_cam.ino`, set WiFi credentials in `input/config.h`, and run:
```powershell
python processing/main.py --source "http://<ESP32_IP>:81/stream"
```

> [!TIP]
> Never hardcode IP addresses or passwords in source code. Pass them via `--source` or `config.yaml`. FireGuard automatically masks credentials in logs.

---

## 🎯 Coordinate Mapping & Calibration

FireGuard maps pixel coordinates to servo angles:
1. **Normalized Coordinates:**
   $$\text{nx} = \frac{\text{cx}}{\text{frame\_width}} - 0.5 \quad \in [-0.5, +0.5]$$
   $$\text{ny} = \frac{\text{cy}}{\text{frame\_height}} - 0.5 \quad \in [-0.5, +0.5]$$
2. **Angle Calculation:**
   $$\text{Pan} = \text{Pan}_{\text{center}} + (\text{nx} \times \text{HFOV}) + \text{Pan}_{\text{trim}}$$
   $$\text{Tilt} = \text{Tilt}_{\text{center}} + (-\text{ny} \times \text{VFOV}) + \text{Tilt}_{\text{trim}}$$
3. **Hardware Clamping:**
   Angles are clamped to `[pan_min_angle, pan_max_angle]` and `[tilt_min_angle, tilt_max_angle]`.

### Step-by-Step Calibration Procedure
1. Run FireGuard with calibration view enabled:
   ```powershell
   python processing/main.py --demo --sim
   ```
2. Press **`C`** on your keyboard to toggle the **Calibration Grid & Alignment Rings**.
3. Align the camera nozzle so that an object at the center of the camera view corresponds to the center crosshair (`cx=320, cy=240` on 640x480).
4. Verify that the displayed pan angle is **90.0°** and tilt angle is **90.0°**.
5. Move a test marker to the far left, right, top, and bottom of the frame:
   - Moving left should decrease pan angle (or increase if mounted inverted; toggle `invert_pan` in `config.yaml`).
   - Moving down should adjust tilt angle according to your nozzle linkage (`invert_tilt`).
6. Fine-tune alignment using `pan_trim_deg` and `tilt_trim_deg` in `config.yaml`.

---

## 🛡️ Step-by-Step Staged Testing

Follow these stages in order to test safely without water hazards:

### Stage A — Camera Test (No hardware commands)
```powershell
python processing/main.py --source 0 --mode none --demo
```
- Verifies camera opens, displays live feed, and reports FPS.

### Stage B — Detection Test (Fire model only, hardware disabled)
```powershell
python processing/main.py --mode none
```
- Runs fire detection model, displays bounding boxes and confidence.

### Stage C — Servo Simulation (No physical ESP32 required)
```powershell
python processing/main.py --sim --demo
```
- Computes target angles, displays commands on screen, and tests UI controls.

### Stage D — Servo Hardware Test (Pump disconnected!)
```powershell
python processing/main.py --mode serial
```
- Connect ESP32 via USB. Servos track target in real-time.
- The pump remains **locked OFF** because the system is disarmed by default.

### Stage E — Pump Control Test (Controlled test setup)
```powershell
python processing/main.py --mode serial --arm
```
- Requires explicit arming.
- Pump activates only on confirmed fire (≥3 consecutive frames).
- Auto cutoff engages after 5.0 seconds of continuous spraying.
- 2.0-second cooldown is enforced between activations.
- Hardware watchdog on ESP32 cuts pump off if commands stop for > 2.0 seconds.

---

## ⌨️ Live Keyboard Controls

| Key | Action |
|---|---|
| **`Q`** or **ESC** | Safely shut down application and turn pump OFF |
| **`C`** | Toggle Calibration Mode (Grid, alignment circles, normalized coordinates) |
| **`S`** | Toggle Simulation Mode (Switch between hardware serial and simulated dispatch) |
| **`A`** | Toggle Hardware Arm/Disarm (Locks or unlocks pump actuation) |
| **`E`** | **EMERGENCY STOP** (Instantly kills pump, disarms hardware, and locks out) |

---

## 🧪 Running Automated Tests

Run the full pytest test suite (32 unit and smoke tests):

```powershell
.\.venv\Scripts\python.exe -m pytest processing/tests
```

All 32 tests verify:
- Safe pump-off default states
- Bounded servo clamping
- Multi-frame confirmation and false trigger prevention
- Immediate pump shutoff on target loss
- URL credential sanitization
- Model validation and rejection of COCO fallback models
- ASCII command protocol formatting and parsing
