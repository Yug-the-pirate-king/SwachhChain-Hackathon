"""Optional offline YOLO-seg inference for the TACO litter dataset."""

from __future__ import annotations

import importlib.util
import json
import os
import threading
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
WEIGHTS_PATH = ROOT / "models" / "taco_litter_seg.pt"
MANIFEST_PATH = ROOT / "models" / "taco_litter_manifest.json"


class TacoLitterDetector:
    def __init__(self):
        self.model = None
        self.model_names = {}
        self._lock = threading.Lock()

    def info(self) -> dict:
        manifest = {}
        if MANIFEST_PATH.is_file():
            try:
                manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                manifest = {}
        weights_found = WEIGHTS_PATH.is_file()
        ultralytics_found = importlib.util.find_spec("ultralytics") is not None
        return {
            "available": weights_found and ultralytics_found,
            "weights_found": weights_found,
            "runtime_installed": ultralytics_found,
            "model_loaded": self.model is not None,
            "task": "instance segmentation",
            "classes": manifest.get("class_names", []),
            "test_metrics": manifest.get("test_metrics"),
            "source": "local YOLO-seg trained on TACO",
            "api_key_required": False,
            "weights_path": str(WEIGHTS_PATH.name),
        }

    def load(self) -> None:
        if self.model is not None:
            return
        if not WEIGHTS_PATH.is_file():
            raise FileNotFoundError(
                f"TACO detector weights are not installed. Place taco_litter_seg.pt at {WEIGHTS_PATH}."
            )
        if importlib.util.find_spec("ultralytics") is None:
            raise RuntimeError("Install backend/requirements-taco.txt to enable local TACO inference.")
        with self._lock:
            if self.model is not None:
                return
            os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / "data" / ".ultralytics"))
            from ultralytics import YOLO

            self.model = YOLO(str(WEIGHTS_PATH))
            self.model_names = self.model.names

    def predict(self, image_bytes: bytes) -> dict:
        self.load()
        try:
            with Image.open(BytesIO(image_bytes)) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
        except Exception as error:
            raise ValueError("Could not decode the uploaded image.") from error

        started = time.perf_counter()
        result = self.model.predict(source=image, imgsz=640, conf=0.25, verbose=False, device="cpu")[0]
        detections = []
        boxes = result.boxes
        masks = result.masks.xy if result.masks is not None else []
        if boxes is not None:
            xyxy = boxes.xyxy.cpu().tolist()
            classes = boxes.cls.cpu().tolist()
            confidences = boxes.conf.cpu().tolist()
            for index, (box, class_id, confidence) in enumerate(zip(xyxy, classes, confidences)):
                class_key = int(class_id)
                label = self.model_names.get(class_key, str(class_key)) if isinstance(self.model_names, dict) else self.model_names[class_key]
                polygon = masks[index].tolist() if index < len(masks) else []
                detections.append({
                    "class_name": label,
                    "confidence": round(float(confidence), 4),
                    "box": [round(float(value), 1) for value in box],
                    "polygon": [[round(float(x), 1), round(float(y), 1)] for x, y in polygon],
                })
        return {
            "width": image.width,
            "height": image.height,
            "detections": detections,
            "count": len(detections),
            "inference_ms": round((time.perf_counter() - started) * 1000, 1),
            "source": "local TACO YOLO-seg",
            "is_demo_prediction": True,
        }


taco_detector = TacoLitterDetector()
