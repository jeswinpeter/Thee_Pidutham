# 🔥 Thee Pidutham 🔥

**FireGuard** is an embedded + AI system that detects fire in real-time using computer vision and automatically directs a motorized water suppression nozzle toward the detected flame — with no human intervention.

## 🌟 Overview
*   **Project Type:** VLSI / Embedded Systems + ML Minor Project
*   **Primary Languages:** Python (laptop), C++ (firmware)
*   **ML Framework:** YOLOv8 or YOLOv11 (Ultralytics)
*   **Hardware:** ESP32-CAM, ESP32 DevKit, MG996R servos, 5V pump relay

## ⚙️ System Architecture

The project is split into three main nodes:
1.  **ESP32-CAM (Input Node):** Captures video and streams it over WiFi (MJPEG / UDP).
2.  **Laptop (Central Processing Node):** Receives the stream, runs YOLO inference to detect fire, calculates the spatial location (bounding box centroid), maps it to servo angles, and sends commands via Serial/WiFi.
3.  **ESP32 (Actuator Node):** Receives targeting commands to actuate a pan servo (X-axis), a tilt servo (Y-axis), and activates a water pump relay.

## 🛠️ Tech Stack

*   **Detection:** Python 3.10+, Ultralytics YOLO, OpenCV
*   **Communication:** `pyserial` (USB), `socket` (UDP/WiFi)
*   **Firmware:** Arduino C++ (ESP-IDF / Arduino framework)
*   **Configuration:** PyYAML

## 🚀 Quick Start

### Linux / macOS
```bash
./setup.sh                         # create venv + install deps (once)
source .venv/bin/activate          # activate (every session)
python processing/main.py          # run
```

### Windows (PowerShell)
```powershell
.\setup.ps1                        # create venv + install deps (once)
.\.venv\Scripts\Activate.ps1       # activate (every session)
python processing/main.py          # run
```

## 📂 Project Structure

```text
Thee_Pidutham/
├── config.yaml             # Shared config: WiFi IP, ports, thresholds, servo FOV
├── input/                  # 📷 NODE 1 — ESP32-CAM (video capture & streaming)
├── processing/             # 🖥️ NODE 2 — Laptop (detection, mapping, dispatch)
│   ├── main.py             # Entry point
│   ├── models/             # YOLO trained weights
│   └── training/           # Model training scripts
└── actuation/              # 💧 NODE 3 — ESP32 Actuator (servos + pump)
```

## 🎯 Goals
*   Detect fire in a video stream with high confidence and low latency.
*   Actuate servo motors and water pump on fire detection automatically.
*   Provide a real-time monitoring dashboard/overlay.