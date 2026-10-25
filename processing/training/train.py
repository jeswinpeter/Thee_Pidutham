"""
train.py
--------
Ultralytics YOLO fine-tuning script for Fire & Smoke detection.

Prerequisites:
  1. A properly labelled fire dataset in YOLO format (images and annotations in train/val/test splits).
     Recommended Sources:
       - Roboflow Universe Fire Detection Datasets (search "fire detection yolo")
       - D-Fire Dataset (fire and smoke labels)
       - BowFire Dataset
  2. Dataset YAML configuration (e.g. data.yaml) with class names:
       names:
         0: fire
         1: smoke   # Optional: only if smoke is labelled in dataset

Note:
  Smoke detection requires explicit smoke-labelled annotations. A model trained
  exclusively on flame images will NOT reliably detect smoke.
"""

import os
import argparse
from ultralytics import YOLO


def train_fire_model(
    data_yaml: str,
    base_model: str = "yolo11n.pt",
    epochs: int = 50,
    imgsz: int = 640,
    batch: int = 16,
    project: str = "runs/detect",
    name: str = "fire_model",
):
    if not os.path.exists(data_yaml):
        raise FileNotFoundError(
            f"Dataset configuration '{data_yaml}' not found.\n"
            f"Please download a YOLO fire dataset and specify the path to its data.yaml."
        )

    print(f"[INFO] Initializing base model: {base_model}")
    model = YOLO(base_model)

    print(f"[INFO] Starting training on {data_yaml} for {epochs} epochs...")
    results = model.train(
        data=data_yaml,
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=project,
        name=name,
        device="",  # Auto GPU/CPU
        verbose=True,
    )

    best_weights = os.path.join(project, name, "weights", "best.pt")
    target_weights = os.path.join("processing", "models", "fire_model.pt")

    print("\n" + "=" * 60)
    print(" TRAINING COMPLETED")
    print(f" Best weights generated at: {best_weights}")
    print(f" To activate in FireGuard, copy best.pt to:")
    print(f"   {target_weights}")
    print("=" * 60 + "\n")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train custom YOLO fire detection weights")
    parser.add_argument("--data", default="data.yaml", help="Path to dataset YAML file")
    parser.add_argument("--base", default="yolo11n.pt", help="Base model weights")
    parser.add_argument("--epochs", type=int, default=50, help="Number of training epochs")
    parser.add_argument("--batch", type=int, default=16, help="Batch size")
    args = parser.parse_args()

    train_fire_model(
        data_yaml=args.data,
        base_model=args.base,
        epochs=args.epochs,
        batch=args.batch,
    )
