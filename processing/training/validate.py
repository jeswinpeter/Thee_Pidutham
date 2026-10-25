"""
validate.py
-----------
Evaluates trained fire detection weights on a labeled test/validation dataset.
Computes mAP50, mAP50-95, precision, recall, and confusion matrix.
"""

import os
import argparse
from ultralytics import YOLO


def validate_fire_model(weights_path: str, data_yaml: str):
    if not os.path.exists(weights_path):
        raise FileNotFoundError(f"Model weights not found at: {weights_path}")
    if not os.path.exists(data_yaml):
        raise FileNotFoundError(f"Dataset config not found at: {data_yaml}")

    print(f"[INFO] Loading model: {weights_path}")
    model = YOLO(weights_path)

    print(f"[INFO] Evaluating model performance on: {data_yaml}")
    metrics = model.val(data=data_yaml, split="val", verbose=True)

    print("\n" + "=" * 60)
    print(" VALIDATION BENCHMARK RESULTS")
    print("=" * 60)
    print(f" Mean Precision (P)    : {metrics.box.mp:.4f}")
    print(f" Mean Recall (R)       : {metrics.box.mr:.4f}")
    print(f" mAP @ 0.50            : {metrics.box.map50:.4f}")
    print(f" mAP @ 0.50:0.95       : {metrics.box.map:.4f}")
    print("=" * 60 + "\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate fire detection weights")
    parser.add_argument("--weights", default="processing/models/fire_model.pt", help="Path to .pt weights file")
    parser.add_argument("--data", default="data.yaml", help="Path to dataset YAML file")
    args = parser.parse_args()

    validate_fire_model(args.weights, args.data)
