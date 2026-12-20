"""Prepare TACO COCO polygons as a YOLO-seg dataset for Kaggle training.

The official TACO annotations are not copied into a 60-class classifier.
This utility applies the supplied map_10 taxonomy, preserves polygons,
splits by image, and can fetch the official 640px previews.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
DEFAULT_MAP = HERE / "data" / "taco" / "map_10.csv"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def load_class_map(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as stream:
        mapping = {row[0].strip(): row[1].strip() for row in csv.reader(stream) if len(row) >= 2}
    return mapping


def download_image(image: dict, cache_dir: Path, retries: int = 3) -> Path | None:
    cached = cache_dir / f"taco-{image['id']}.jpg"
    if cached.is_file():
        return cached
    url = image.get("flickr_640_url") or image.get("flickr_url")
    if not url or not url.startswith("https://img.tacodataset.org/"):
        return None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "SecureLoop-TACO-Dataset-Prep/1.0"})
            with urllib.request.urlopen(request, timeout=25) as response:
                contents = response.read()
            temporary = cached.with_suffix(".part")
            temporary.write_bytes(contents)
            with Image.open(temporary) as decoded:
                decoded.verify()
            temporary.replace(cached)
            return cached
        except (OSError, urllib.error.URLError):
            (cache_dir / f"taco-{image['id']}.part").unlink(missing_ok=True)
            if attempt + 1 < retries:
                time.sleep(0.5 * (attempt + 1))
    return None


def largest_polygon(segmentation) -> list[float] | None:
    if not isinstance(segmentation, list):
        return None
    polygons = [polygon for polygon in segmentation if isinstance(polygon, list) and len(polygon) >= 6 and len(polygon) % 2 == 0]
    if not polygons:
        return None

    def area(points):
        xs, ys = points[0::2], points[1::2]
        return abs(sum(xs[i] * ys[(i + 1) % len(xs)] - xs[(i + 1) % len(xs)] * ys[i] for i in range(len(xs))) / 2)

    return max(polygons, key=area)


def yolo_segment_line(class_id: int, polygon: list[float], width: int, height: int) -> str:
    normalized = []
    for index, coordinate in enumerate(polygon):
        maximum = width if index % 2 == 0 else height
        normalized.append(min(1.0, max(0.0, float(coordinate) / maximum)))
    return str(class_id) + " " + " ".join(f"{value:.6f}" for value in normalized)


def prepare(args):
    annotations_path = Path(args.annotations)
    output_dir = Path(args.output_dir)
    cache_dir = output_dir / "_image_cache"
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.download:
        cache_dir.mkdir(parents=True, exist_ok=True)

    coco = json.loads(annotations_path.read_text(encoding="utf-8"))
    class_map = load_class_map(Path(args.class_map))
    class_names = sorted(set(class_map.values()) - {"Background"})
    class_index = {name: index for index, name in enumerate(class_names)}
    category_lookup = {
        category["id"]: class_index[class_map[category["name"]]]
        for category in coco["categories"]
        if class_map.get(category["name"]) in class_index
    }
    image_by_id = {image["id"]: image for image in coco["images"]}
    annotations_by_image: dict[int, list[dict]] = {image_id: [] for image_id in image_by_id}
    for annotation in coco["annotations"]:
        annotations_by_image.setdefault(annotation["image_id"], []).append(annotation)

    images = list(coco["images"])
    random.Random(args.seed).shuffle(images)
    total = len(images)
    test_end = round(total * args.test_fraction)
    val_end = test_end + round(total * args.val_fraction)
    split_for_id = {}
    for index, image in enumerate(images):
        split = "test" if index < test_end else "val" if index < val_end else "train"
        split_for_id[image["id"]] = split

    downloaded: dict[int, Path] = {}
    unavailable = 0
    if args.download:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
            futures = {executor.submit(download_image, image, cache_dir): image["id"] for image in images}
            for future in as_completed(futures):
                path = future.result()
                if path:
                    downloaded[futures[future]] = path

    image_root = Path(args.image_dir) if args.image_dir else annotations_path.parent
    output_counts = {split: 0 for split in ("train", "val", "test")}
    label_counts = {name: 0 for name in class_names}
    skipped_masks = 0
    for image in images:
        image_id = image["id"]
        source = downloaded.get(image_id) if args.download else image_root / image["file_name"]
        if not source or not source.is_file():
            unavailable += 1
            continue
        split = split_for_id[image_id]
        image_out = output_dir / "images" / split / f"taco-{image_id}.jpg"
        label_out = output_dir / "labels" / split / f"taco-{image_id}.txt"
        image_out.parent.mkdir(parents=True, exist_ok=True)
        label_out.parent.mkdir(parents=True, exist_ok=True)
        if source != image_out:
            shutil.copy2(source, image_out)
        rows = []
        for annotation in annotations_by_image.get(image_id, []):
            mapped = category_lookup.get(annotation.get("category_id"))
            polygon = largest_polygon(annotation.get("segmentation"))
            if mapped is None or polygon is None:
                skipped_masks += 1
                continue
            category_name = class_names[mapped]
            rows.append(yolo_segment_line(mapped, polygon, image["width"], image["height"]))
            label_counts[category_name] += 1
        label_out.write_text("\n".join(rows), encoding="utf-8")
        output_counts[split] += 1

    if not output_counts["train"] or not output_counts["val"]:
        raise RuntimeError(f"Too few downloaded images for train/validation: {output_counts}")
    yaml_lines = [
        f"path: {output_dir.resolve().as_posix()}",
        "train: images/train",
        "val: images/val",
        "test: images/test",
        "names:",
    ] + [f"  {index}: {name}" for index, name in enumerate(class_names)]
    (output_dir / "data.yaml").write_text("\n".join(yaml_lines) + "\n", encoding="utf-8")
    report = {
        "source": "TACO COCO annotations",
        "source_images": total,
        "output_images": output_counts,
        "unavailable_or_skipped_images": unavailable,
        "skipped_non_polygon_or_unmapped_annotations": skipped_masks,
        "class_names": class_names,
        "segmentation_instances": label_counts,
        "split_seed": args.seed,
        "map_file": Path(args.class_map).name,
        "preview_note": "Training polygons use original-image normalized coordinates; TACO 640px previews preserve aspect ratio.",
    }
    (output_dir / "taco_conversion_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nYOLO dataset config: {output_dir / 'data.yaml'}")


def main():
    parser = argparse.ArgumentParser(description="Convert TACO COCO annotations to YOLO segmentation format.")
    parser.add_argument("--annotations", required=True, help="TACO annotations.json")
    parser.add_argument("--class-map", default=str(DEFAULT_MAP), help="TACO map_10.csv")
    parser.add_argument("--image-dir", default="", help="Existing full image tree; defaults next to annotations.json")
    parser.add_argument("--download", action="store_true", help="Download TACO 640px previews to output cache.")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--test-fraction", type=float, default=0.1)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.test_fraction <= 0 or args.val_fraction <= 0 or args.test_fraction + args.val_fraction >= 0.5:
        parser.error("Use positive test/validation fractions whose sum is below 0.5.")
    prepare(args)


if __name__ == "__main__":
    main()
