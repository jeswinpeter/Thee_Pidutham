# 🔥 FireGuard — Automated Fire Detection & Targeted Suppression System
### Product Requirements Document (PRD) · v1.0

---

## 1. Overview

**FireGuard** is an embedded + AI system that detects fire in real-time using computer vision and automatically directs a motorized water suppression nozzle toward the detected flame — with no human intervention.

| Attribute | Value |
|-----------|-------|
| Project Type | VLSI / Embedded Systems + ML Minor Project |
| Primary Language | Python (laptop), C++ (firmware) |
| ML Framework | YOLOv8 or YOLOv11 (Ultralytics) |
| Communication | WiFi (ESP32-CAM → Laptop), Serial/UART or WiFi (Laptop → ESP32) |
| Current Phase | Phase 1 — Fire Detection (laptop-only) |

---

## 2. Goals & Non-Goals

### ✅ Goals
- Detect fire in a video stream with high confidence and low latency
- Compute the spatial location (bounding box centroid) of detected fire
- Translate pixel-space coordinates to servo angles for targeting
- Actuate servo motors and water pump on fire detection
- Provide a real-time monitoring dashboard/overlay

### ❌ Non-Goals
- Smoke-only detection (fire only for now)
- Multi-floor or outdoor deployment
- Integration with external alarm systems
- Mobile app

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        LAPTOP (Central Node)                    │
│                                                                 │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────┐  │
│  │  Stream      │───▶│  YOLOv8/v11      │───▶│  Coordinate  │  │
│  │  Receiver    │    │  Fire Detector   │    │  Mapper      │  │
│  └──────────────┘    └──────────────────┘    └──────┬───────┘  │
│                                                      │          │
│                                              ┌───────▼──────┐  │
│                                              │  Command     │  │
│                                              │  Dispatcher  │  │
│                                              └───────┬──────┘  │
└──────────────────────────────────────────────────────┼─────────┘
                                                        │ Serial / WiFi
         ┌──────────────────────────────────────────────┘
         │
┌────────▼──────────────────┐         ┌──────────────────────────┐
│   ESP32-CAM               │         │   ESP32 (Actuator Node)  │
│   - Captures video        │         │   - Pan servo (X-axis)   │
│   - Streams over WiFi     │         │   - Tilt servo (Y-axis)  │
│   - MJPEG / UDP stream    │         │   - Water pump relay     │
└───────────────────────────┘         └──────────────────────────┘
```

---

## 4. Phased Roadmap

| Phase | Scope | Deliverable |
|-------|-------|-------------|
| **Phase 1** | Fire detection on laptop (recorded video + webcam) | Working YOLO inference with bounding boxes & confidence overlay |
| **Phase 2** | Live stream from ESP32-CAM | Real-time detection on ESP32-CAM stream |
| **Phase 3** | Coordinate mapping & serial dispatch | Servo angle calculation + command sent to ESP32 |
| **Phase 4** | Hardware actuation | Pan/tilt + pump activation on detection |
| **Phase 5** | Tuning & demo | Latency optimization, accuracy benchmarking, demo video |

---

## 5. Functional Requirements

### 5.1 Fire Detection (Phase 1)
| ID | Requirement |
|----|-------------|
| FR-01 | System SHALL run YOLOv8n or YOLOv11n inference on each video frame |
| FR-02 | System SHALL draw bounding boxes with confidence score on detected fire |
| FR-03 | System SHALL achieve ≥ 80% precision on validation dataset |
| FR-04 | System SHALL process frames at ≥ 15 FPS on laptop hardware |
| FR-05 | System SHALL support both recorded video and live webcam/stream input |
| FR-06 | System SHALL log detections with timestamp, confidence, and bounding box coords |

### 5.2 Stream Integration (Phase 2)
| ID | Requirement |
|----|-------------|
| FR-07 | ESP32-CAM SHALL stream MJPEG over WiFi to a configurable IP:port |
| FR-08 | Laptop SHALL receive and decode the stream with < 500ms latency |

### 5.3 Targeting (Phase 3)
| ID | Requirement |
|----|-------------|
| FR-09 | System SHALL map bounding box centroid (px, py) → servo angles (θx, θy) |
| FR-10 | System SHALL transmit servo angles + pump command via Serial or UDP |
| FR-11 | Command format SHALL be simple ASCII: `X<angle>Y<angle>P<0\|1>\n` |

### 5.4 Actuation (Phase 4)
| ID | Requirement |
|----|-------------|
| FR-12 | ESP32 SHALL move pan servo to θx and tilt servo to θy within 200ms of receiving command |
| FR-13 | ESP32 SHALL activate pump relay when P=1, deactivate when P=0 |
| FR-14 | ESP32 SHALL implement a watchdog: deactivate pump if no command received for 3s |

---

## 6. Non-Functional Requirements

| ID | Requirement |
|----|-------------|
| NFR-01 | End-to-end latency (frame captured → nozzle aimed) SHALL be ≤ 2 seconds |
| NFR-02 | All ML model weights SHALL be stored locally (no cloud inference) |
| NFR-03 | System SHALL run without internet after initial setup |
| NFR-04 | Codebase SHALL be modular — each component independently testable |
| NFR-05 | All configs (IP, port, threshold, FOV) SHALL be in a single `config.yaml` |

---

## 7. Tech Stack

| Layer | Technology |
|-------|------------|
| Detection | Python 3.10+, Ultralytics YOLOv8/v11, OpenCV |
| Streaming | OpenCV `VideoCapture`, optional GStreamer |
| Communication | `pyserial` (USB) or `socket` (UDP/WiFi) |
| Firmware | Arduino C++ (ESP-IDF or Arduino framework) |
| Hardware | ESP32-CAM, ESP32 DevKit, MG996R servos, 5V pump relay |
| Config | PyYAML |
| Logging | Python `logging` module → `.log` files |
| Testing | `pytest` |

---

## 8. Dataset & Model Strategy

- **Pre-trained weights**: Ultralytics COCO — fine-tune on fire dataset
- **Recommended Dataset**: [Fire Detection Dataset (Roboflow Universe)](https://universe.roboflow.com/search?q=fire+detection)
- **Training**: Use `train.py` locally or Google Colab (free GPU)
- **Validation**: Maintain 80/10/10 train/val/test split
- **Model Size**: Use `n` (nano) or `s` (small) for real-time performance

---

## 9. Team Responsibilities (Suggested)

| Module | Owner |
|--------|-------|
| YOLO training & validation | Teammate A |
| Laptop detection pipeline | Teammate B |
| ESP32-CAM firmware | Teammate C |
| Actuator ESP32 firmware | Teammate D |
| Integration & testing | All |

---

## 10. Success Metrics

| Metric | Target |
|--------|--------|
| Detection precision | ≥ 85% on test set |
| Frame rate | ≥ 15 FPS live |
| Targeting accuracy | Nozzle aimed within ±10° of fire center |
| End-to-end latency | ≤ 2 seconds |
| False positive rate | ≤ 5% under bright lighting |

---

## 11. Recommended File Structure

The project is split into **3 top-level folders** — one per hardware node — so each teammate has a clear, isolated area to work in.

```
Thee_Pidutham/
│
├── README.md               # Project overview, setup, demo GIF
├── config.yaml             # Shared config: WiFi IP, ports, thresholds, servo FOV
├── requirements.txt        # Python dependencies (processing node only)
├── .gitignore
│
├── docs/                   # 📄 Documentation
│   ├── PRD.md
│   ├── architecture_diagram.png
│   ├── wiring_diagram.png
│   └── dataset_notes.md
│
├── input/                  # 📷 NODE 1 — ESP32-CAM (video capture & streaming)
│   ├── esp32_cam.ino       # MJPEG stream server over WiFi
│   ├── config.h            # WiFi SSID, password, stream IP & port
│   └── README.md           # Flash instructions, stream URL format
│
├── processing/             # 🖥️ NODE 2 — Laptop (detection, mapping, dispatch)
│   ├── main.py             # Entry point: stream → detect → map → dispatch
│   ├── detector.py         # FireDetector class: loads YOLO, runs inference
│   ├── stream_receiver.py  # OpenCV VideoCapture wrapper (file, webcam, MJPEG URL)
│   ├── visualizer.py       # Draw bounding boxes & confidence overlay on frame
│   ├── coordinate_mapper.py# Pixel centroid (px,py) → servo angles (θx, θy)
│   ├── logger.py           # Detection event logger → CSV + console
│   ├── serial_dispatcher.py# Send commands over USB Serial (pyserial)
│   ├── udp_dispatcher.py   # Send commands over UDP/WiFi (socket)
│   ├── command_builder.py  # Build ASCII commands: "X90Y45P1\n"
│   │
│   ├── training/           # 🧠 Model training (local or Colab)
│   │   ├── train.py        # YOLOv8 fine-tuning script
│   │   ├── validate.py     # Evaluate model on test set
│   │   ├── dataset.yaml    # YOLO dataset config (paths, class names)
│   │   └── notebooks/
│   │       └── train_colab.ipynb
│   │
│   ├── models/             # 🏋️ Trained weights (gitignored — see README)
│   │   ├── .gitkeep
│   │   └── README.md       # How to download / place weights
│   │
│   ├── data/               # Sample videos & images for offline testing
│   │   ├── sample_videos/
│   │   │   └── fire_test.mp4
│   │   └── sample_images/
│   │
│   └── tests/              # ✅ Unit tests
│       ├── test_detector.py
│       ├── test_coordinate_mapper.py
│       ├── test_command_builder.py
│       └── fixtures/
│           └── fire_sample.jpg
│
└── actuation/              # 💧 NODE 3 — ESP32 Actuator (servos + pump)
    ├── esp32_actuator.ino  # Parse commands, move servos, control pump relay
    ├── config.h            # Pin assignments, baud rate, watchdog timeout
    └── README.md           # Wiring guide, command protocol reference
```

---

## 12. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| 3-folder split (`input/`, `processing/`, `actuation/`) | Mirrors the physical hardware nodes — each teammate owns one folder end-to-end |
| Flat files inside `processing/` | Avoids deep nesting; all laptop code is one `import` away from `main.py` |
| Shared `config.yaml` at root | One place to change IP, ports, thresholds — visible to all nodes |
| `serial_dispatcher` + `udp_dispatcher` | Swap USB ↔ WiFi without changing any other code |
| `models/` gitignored | YOLO weights can be 10–100MB; teammates download via script or Git LFS |
| Firmware in same repo | Full system in one place; Arduino build artifacts excluded via `.gitignore` |
