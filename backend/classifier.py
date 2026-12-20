"""Offline inference for SwachhChain's bundled MobileNetV2 checkpoint."""

from __future__ import annotations

import time
import threading
import os
import importlib.util
import json
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

MODEL_PATH = Path(__file__).resolve().parent / "models" / "waste_classifier" / "best_model.pth"
MANIFEST_PATH = MODEL_PATH.with_name("model_manifest.json")
CLASS_LABELS = {
    "dry": "Dry",
    "e-waste": "E-waste",
    "ewaste": "E-waste",
    "hazardous": "Hazardous",
    "plastic": "Plastic",
    "wet": "Wet",
}
DEFAULT_CLASS_NAMES = ["dry", "hazardous", "plastic", "wet"]
CONFIDENCE_THRESHOLD = 0.60


class LocalWasteClassifier:
    def __init__(self):
        self.model = None
        self.torch = None
        self.transform = None
        self.device = None
        self.device_name = "CPU"
        self.class_names = list(DEFAULT_CLASS_NAMES)
        self.checkpoint_meta = {}
        self.load_error = None
        self._load_lock = threading.Lock()

    def load(self) -> None:
        if self.model is not None:
            return
        with self._load_lock:
            if self.model is not None:
                return
            if not MODEL_PATH.is_file():
                raise FileNotFoundError(f"Bundled model checkpoint is missing: {MODEL_PATH}")
            try:
                import torch
                from torch import nn
                from torchvision import models, transforms
            except ImportError as error:
                raise RuntimeError(
                    "Local model dependencies are missing. Install backend/requirements.txt "
                    "(CPU-only PyTorch and TorchVision)."
                ) from error

            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            if device.type == "cpu":
                # Small single-image batches are faster and more predictable without
                # PyTorch spawning a large pool on laptop/free-tier CPUs.
                torch.set_num_threads(min(4, os.cpu_count() or 1))
                try:
                    torch.set_num_interop_threads(1)
                except RuntimeError:
                    pass
            checkpoint = torch.load(MODEL_PATH, map_location=device, weights_only=True)
            state = checkpoint.get("model_state_dict", checkpoint) if isinstance(checkpoint, dict) else checkpoint
            class_names = checkpoint.get("class_names", self.class_names) if isinstance(checkpoint, dict) else self.class_names
            model = models.mobilenet_v2(weights=None)
            features = model.classifier[1].in_features
            model.classifier[1] = nn.Linear(features, len(class_names))
            model.load_state_dict(state)
            model.to(device)
            model.eval()

            self.torch = torch
            self.model = model
            self.device = device
            self.class_names = list(class_names)
            self.device_name = "CUDA" if device.type == "cuda" else "CPU"
            self.checkpoint_meta = {
                key: checkpoint[key]
                for key in ("best_val_accuracy", "test_accuracy", "architecture", "image_size")
                if isinstance(checkpoint, dict) and key in checkpoint
            }
            image_size = tuple(checkpoint.get("image_size", [224, 224])) if isinstance(checkpoint, dict) else (224, 224)
            mean = checkpoint.get("norm_mean", [0.485, 0.456, 0.406]) if isinstance(checkpoint, dict) else [0.485, 0.456, 0.406]
            std = checkpoint.get("norm_std", [0.229, 0.224, 0.225]) if isinstance(checkpoint, dict) else [0.229, 0.224, 0.225]
            self.transform = transforms.Compose([
                transforms.Resize(image_size),
                transforms.ToTensor(),
                transforms.Normalize(mean=mean, std=std),
            ])

    def info(self) -> dict:
        manifest = {}
        if MANIFEST_PATH.is_file():
            try:
                manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                manifest = {}
        ready = (
            MODEL_PATH.is_file()
            and importlib.util.find_spec("torch") is not None
            and importlib.util.find_spec("torchvision") is not None
        )
        if not ready:
            missing = "Bundled checkpoint or CPU PyTorch dependencies are missing."
            return {
                "ready": False,
                "model_loaded": False,
                "name": "SwachhChain Waste Classifier",
                "architecture": "MobileNetV2",
                "classes": [CLASS_LABELS.get(name.lower(), name.title()) for name in manifest.get("class_names", self.class_names)],
                "offline": True,
                "api_key_required": False,
                "error": missing,
            }

        if not self.checkpoint_meta:
            if manifest:
                self.checkpoint_meta = {
                    key: manifest[key]
                    for key in ("best_val_accuracy", "test_accuracy", "architecture", "image_size")
                    if key in manifest
                }
                self.class_names = list(manifest.get("class_names", self.class_names))
            else:
                try:
                    import torch
                    checkpoint = torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
                    if isinstance(checkpoint, dict):
                        self.checkpoint_meta = {
                            key: checkpoint[key]
                            for key in ("best_val_accuracy", "test_accuracy", "architecture", "image_size")
                            if key in checkpoint
                        }
                        if "class_names" in checkpoint:
                            self.class_names = list(checkpoint["class_names"])
                    self.device_name = "CUDA" if torch.cuda.is_available() else "CPU"
                except Exception:
                    pass

        class_names = self.class_names
        metadata = self.checkpoint_meta
        class_labels = [CLASS_LABELS.get(name.lower(), name.title()) for name in class_names]
        supports_ewaste = any(label.lower() == "e-waste" for label in class_labels)
        return {
            "ready": True,
            "model_loaded": self.model is not None,
            "name": "SwachhChain Waste Classifier",
            "architecture": metadata.get("architecture", "MobileNetV2"),
            "classes": class_labels,
            "confidence_threshold": CONFIDENCE_THRESHOLD,
            "device": self.device_name,
            "weights_mb": round(MODEL_PATH.stat().st_size / (1024 * 1024), 2),
            "validation_accuracy": metadata.get("best_val_accuracy"),
            "test_accuracy": metadata.get("test_accuracy"),
            "offline": True,
            "api_key_required": False,
            "limitations": [
                "No dedicated non-waste class.",
                "E-waste is a trained class." if supports_ewaste else "E-waste is not a trained class.",
                "Low confidence is sent for human review, not auto-rejected.",
                "Volume is not estimated by this model.",
            ],
        }

    def predict(self, image_bytes: bytes) -> dict:
        self.load()
        started = time.perf_counter()
        try:
            with Image.open(BytesIO(image_bytes)) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
        except Exception as error:
            raise ValueError("Could not decode the uploaded image.") from error

        tensor = self.transform(image).unsqueeze(0).to(self.device)
        with self.torch.inference_mode():
            probabilities = self.torch.softmax(self.model(tensor)[0], dim=0)

        scores = {
            CLASS_LABELS.get(name.lower(), name.title()): round(float(probability), 4)
            for name, probability in zip(self.class_names, probabilities)
        }
        label, confidence = max(scores.items(), key=lambda item: item[1])
        review_required = confidence < CONFIDENCE_THRESHOLD
        return {
            "category": label,
            "confidence": confidence,
            "probabilities": scores,
            "review_required": review_required,
            "source": "local MobileNetV2" + (" · review recommended" if review_required else ""),
            "inference_ms": round((time.perf_counter() - started) * 1000, 1),
            "is_waste": None,
        }


classifier = LocalWasteClassifier()


def classify_image(image_bytes: bytes) -> dict:
    return classifier.predict(image_bytes)


def model_info() -> dict:
    return classifier.info()
