"""Read-only TACO annotation browser data; image bytes remain hosted by TACO."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

DATA_DIR = Path(__file__).resolve().parent / "data" / "taco"
ANNOTATIONS_PATH = DATA_DIR / "annotations.json"
CLASS_MAP_PATH = DATA_DIR / "map_10.csv"
FEATURED_CLASSES = [
    "Plastic film",
    "Drink can",
    "Plastic straw",
    "Paper cup",
    "Glass bottle",
    "Single-use carrier bag",
    "Pop tab",
    "Styrofoam piece",
    "Meal carton",
    "Other plastic wrapper",
]
_CACHE: dict | None = None


def _public_taco_url(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme == "https" and parsed.hostname == "img.tacodataset.org":
        return value
    return None


def load_taco() -> dict:
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if not ANNOTATIONS_PATH.is_file():
        raise FileNotFoundError(f"TACO annotations not bundled at {ANNOTATIONS_PATH}")
    annotations = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    category_names = {item["id"]: item["name"] for item in annotations.get("categories", [])}
    image_by_id = {item["id"]: item for item in annotations.get("images", [])}
    class_map = {}
    if CLASS_MAP_PATH.is_file():
        with CLASS_MAP_PATH.open(encoding="utf-8", newline="") as stream:
            class_map = {row[0]: row[1] for row in csv.reader(stream) if len(row) >= 2}
    annotations_by_image: dict[int, list[dict]] = defaultdict(list)
    counts = Counter()
    for item in annotations.get("annotations", []):
        name = category_names.get(item.get("category_id"), "Unknown litter")
        counts[name] += 1
        annotations_by_image[item.get("image_id")].append(item)
    _CACHE = {
        "source": annotations,
        "category_names": category_names,
        "image_by_id": image_by_id,
        "annotations_by_image": annotations_by_image,
        "counts": counts,
        "class_map": class_map,
    }
    return _CACHE


def taco_summary() -> dict:
    data = load_taco()
    counts: Counter = data["counts"]
    grouped = Counter()
    for source_name, count in counts.items():
        grouped[data["class_map"].get(source_name, "Unmapped")] += count
    annotations = data["source"].get("annotations", [])
    annotated_image_ids = {item["image_id"] for item in annotations}
    return {
        "available": True,
        "dataset": "TACO · Trash Annotations in Context",
        "citation": "Proença & Simões, 2020 · arXiv:2003.06975",
        "images": len(data["source"].get("images", [])),
        "annotated_images": len(annotated_image_ids),
        "instances": len(annotations),
        "source_classes": len(data["category_names"]),
        "mapped_classes": len(set(data["class_map"].values()) - {"Background"}),
        "source": "Bundled TACO COCO annotations; preview images load from the TACO image host.",
        "top_categories": [
            {"name": name, "count": count, "mapped_class": data["class_map"].get(name, "Unmapped")}
            for name, count in counts.most_common(18)
        ],
        "mapped_groups": [
            {"name": name, "count": count}
            for name, count in grouped.most_common()
            if name != "Background"
        ],
        "model_weights_available": (Path(__file__).resolve().parent / "models" / "taco_litter_seg.pt").is_file(),
    }


def taco_samples(limit: int = 10) -> list[dict]:
    data = load_taco()
    image_by_id = data["image_by_id"]
    by_image = data["annotations_by_image"]
    category_names = data["category_names"]
    selected_images: set[int] = set()
    examples = []

    for wanted in FEATURED_CLASSES:
        candidates = []
        for image_id, instances in by_image.items():
            if image_id in selected_images:
                continue
            image = image_by_id.get(image_id, {})
            url = _public_taco_url(image.get("flickr_640_url")) or _public_taco_url(image.get("flickr_url"))
            matching = [ann for ann in instances if category_names.get(ann.get("category_id")) == wanted]
            if url and matching:
                candidates.append((len(matching), image, instances, matching, url))
        if not candidates:
            continue
        _, image, instances, matching, url = max(candidates, key=lambda item: (len(item[3]), len(item[2])))
        image_id = image["id"]
        selected_images.add(image_id)
        ordered = matching + [ann for ann in instances if ann not in matching]
        output_annotations = []
        for ann in ordered[:24]:
            category = category_names.get(ann.get("category_id"), "Unknown litter")
            segmentation = ann.get("segmentation")
            polygons = []
            if isinstance(segmentation, list):
                polygons = [poly for poly in segmentation if isinstance(poly, list) and len(poly) >= 6 and len(poly) % 2 == 0]
            bbox = ann.get("bbox")
            if not isinstance(bbox, list) or len(bbox) != 4:
                continue
            output_annotations.append({
                "category": category,
                "mapped_class": data["class_map"].get(category, "Unmapped"),
                "bbox": bbox,
                "polygons": polygons,
            })
        examples.append({
            "id": image_id,
            "file_name": image.get("file_name", ""),
            "width": image.get("width", 1),
            "height": image.get("height", 1),
            "image_url": url,
            "highlight_class": wanted,
            "instance_count": len(instances),
            "annotations": output_annotations,
        })
        if len(examples) >= limit:
            break
    return examples
