"""
detector.py
-----------
FireDetector class: loads a YOLO model and runs fire detection on a single frame.
This is the core ML component — all other modules are built around its output.
"""

from ultralytics import YOLO
import yaml
import os


class FireDetector:
    """
    Wraps a YOLO model for fire detection inference.

    Usage:
        detector = FireDetector("config.yaml")
        results = detector.detect(frame)
        for det in results:
            print(det)  # {'bbox': [x1,y1,x2,y2], 'confidence': 0.87, 'centroid': (cx,cy)}
    """

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r") as f:
            cfg = yaml.safe_load(f)

        model_cfg = cfg["model"]
        self.conf_threshold = model_cfg["confidence_threshold"]
        self.iou_threshold  = model_cfg["iou_threshold"]
        self.imgsz          = model_cfg["imgsz"]
        self.device         = model_cfg["device"] or None  # None = auto

        model_path = model_cfg["path"]

        # If the custom weights file doesn't exist yet, fall back to base yolo11n.
        # This lets you run the pipeline immediately — swap in fire weights later.
        if not os.path.exists(model_path):
            print(
                f"[WARNING] Model not found at '{model_path}'.\n"
                f"          Falling back to 'yolo11n.pt' (auto-downloaded).\n"
                f"          Detection will work but fire accuracy will be low until\n"
                f"          you place a fire-trained .pt file at '{model_path}'."
            )
            model_path = "yolo11n.pt"

        print(f"[INFO] Loading model: {model_path}")
        self.model = YOLO(model_path)
        print(f"[INFO] Model loaded successfully on device: {self.device or 'auto'}")

    def detect(self, frame) -> list[dict]:
        """
        Run inference on a single BGR frame (numpy array from OpenCV).

        Returns a list of detections, each a dict:
            {
                'bbox':       [x1, y1, x2, y2],  # pixel coords
                'confidence': float,              # 0.0 – 1.0
                'centroid':   (cx, cy),           # center of bbox
                'label':      str                 # class name
            }
        """
        results = self.model.predict(
            source=frame,
            conf=self.conf_threshold,
            iou=self.iou_threshold,
            imgsz=self.imgsz,
            device=self.device,
            verbose=False,  # suppress per-frame console spam
        )

        detections = []
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                confidence = float(box.conf[0])
                label = self.model.names[int(box.cls[0])]
                centroid = ((x1 + x2) // 2, (y1 + y2) // 2)

                detections.append({
                    "bbox":       [x1, y1, x2, y2],
                    "confidence": confidence,
                    "centroid":   centroid,
                    "label":      label,
                })

        return detections
