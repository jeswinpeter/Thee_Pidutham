# 🏋️ FireGuard Model Weights Directory

Place your custom trained YOLO fire detection model weights file in this directory.

---

## ⚠️ Important Safety & Accuracy Notice

1. **A general pretrained COCO model (such as base `yolo11n.pt` or `yolov8n.pt`) DOES NOT detect fire.**
   COCO detects 80 everyday objects (people, chairs, cups, cars). Treating COCO detections as fire causes dangerous false alarms and unexpected pump activation.
2. **Smoke Detection Requires Smoke Data:**
   Smoke has distinct visual characteristics (diffuse borders, transparency, motion blur). A model trained exclusively on flames will **not** reliably detect smoke. Both classes must be present in the training annotations if smoke detection is desired.
3. **No Fabricated Accuracy Claims:**
   Model precision and recall must always be measured on an independent, labeled validation/test dataset using `processing/training/validate.py`.

---

## 🎯 Step-by-Step Setup

### Option 1: Download Community Fire Weights (Fastest)
1. Download a compatible Ultralytics YOLOv8 or YOLOv11 fire detection `.pt` file from:
   - [Roboflow Universe Fire Detection Models](https://universe.roboflow.com/search?q=fire+detection)
   - Community GitHub repository (e.g. `luminous0219/fire-and-smoke-detection-yolov8`)
2. Copy the `.pt` file to this folder:
   ```text
   processing/models/fire_model.pt
   ```
3. Verify that `config.yaml` points to `processing/models/fire_model.pt`:
   ```yaml
   model:
     path: "processing/models/fire_model.pt"
     fire_classes: ["fire", "flame"]
   ```

### Option 2: Train Your Own Model (Highest Accuracy)
1. Download a labeled fire detection dataset from Roboflow Universe in **YOLOv8** format.
2. Run the training script:
   ```powershell
   python processing/training/train.py --data path/to/data.yaml --epochs 50
   ```
3. Copy the output weights:
   ```powershell
   Copy-Item runs/detect/fire_model/weights/best.pt processing/models/fire_model.pt
   ```
4. Run validation metrics:
   ```powershell
   python processing/training/validate.py --weights processing/models/fire_model.pt --data path/to/data.yaml
   ```

---

## 🧪 Pipeline Verification / Demo Mode

If you are developing or testing camera streaming and coordinate mapping before acquiring custom weights, launch FireGuard with the `--demo` flag:

```powershell
python processing/main.py --demo --sim
```

In this mode, FireGuard loads base weights for dry-run verification, but will **never** falsely report general objects as fire or trigger the pump.
