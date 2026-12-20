# Train a TACO litter-segmentation model on Kaggle

TACO is object-level **litter-in-context** data: 1,500 annotated images, 4,784 instances and 60 source labels. It complements—but does not replace—the MobileNet household-waste classifier. Its labels describe items such as cans, wrappers, straws and cigarette butts; they are not Wet/Dry/E-waste labels.

The app already uses the TACO COCO annotations to show ground-truth boxes/masks in **TACO litter lab**. No detector weights were present in the parent folder, so the live detector becomes available after you train and install them.

## 1. Create a Kaggle input dataset

Create a private Kaggle Dataset containing these three files from this project:

```text
backend/data/taco/annotations.json
backend/data/taco/map_10.csv
backend/prepare_taco_yolo.py
```

Use the dataset's `annotations.json` and supplied `map_10.csv` together; the class map merges sparse source labels into nine broader litter groups. The converter downloads TACO's 640px image previews from its listed image URLs, so Kaggle Notebook Internet must be enabled. The annotation gallery in the app links to TACO's image host as well.

## 2. Configure the Kaggle Notebook

1. Create a new Kaggle Notebook and attach your private TACO input dataset.
2. Select a GPU accelerator if available (T4 is sufficient for the nano model).
3. Enable Internet for downloading image previews and Ultralytics' public pretrained starting weights. No model API key is used.
4. Install the training package:

```python
!pip install -q "ultralytics>=8.3,<9"
```

## 3. Convert the COCO annotations and download previews

Check the mounted input path under `/kaggle/input`, then update this command:

```python
!python /kaggle/input/YOUR-TACO-INPUT/prepare_taco_yolo.py \
  --annotations /kaggle/input/YOUR-TACO-INPUT/annotations.json \
  --class-map /kaggle/input/YOUR-TACO-INPUT/map_10.csv \
  --download \
  --output-dir /kaggle/working/taco-yolo \
  --workers 8 \
  --seed 42
```

The converter creates train/validation/test splits by **image**, YOLO-seg polygon labels, `data.yaml`, and `taco_conversion_report.json`. Review the report: some old Flickr links may no longer work. Images with unavailable URLs are skipped; rerun to retry. Polygon masks are preserved; annotations without usable polygon masks are counted and excluded from segmentation training.

## 4. Train and evaluate

```python
from ultralytics import YOLO

model = YOLO("yolo11n-seg.pt")
model.train(
    data="/kaggle/working/taco-yolo/data.yaml",
    task="segment",
    epochs=40,
    imgsz=640,
    batch=8,
    device=0,
    patience=8,
    project="/kaggle/working/runs",
    name="secureloop-taco-seg",
)
```

Check validation masks and per-class metrics. Evaluate the held-out test split separately:

```python
best = YOLO("/kaggle/working/runs/secureloop-taco-seg/weights/best.pt")
test_metrics = best.val(
    data="/kaggle/working/taco-yolo/data.yaml",
    split="test",
    imgsz=640,
    device=0,
)
print(test_metrics.results_dict)
```

Don't treat a high score on a random split as proof it generalizes to Mumbai. Near-duplicate scenes and rare categories can skew results. Review per-class metrics, keep the held-out test split untouched during training, and show judges real predictions plus failure cases.

## 5. Export artifacts for SwachhChain

The API expects Ultralytics segmentation weights and a class-name manifest. In a Kaggle cell:

```python
from pathlib import Path
import json
import shutil

best_path = Path("/kaggle/working/runs/secureloop-taco-seg/weights/best.pt")
out = Path("/kaggle/working/secureloop-taco-artifacts")
out.mkdir(parents=True, exist_ok=True)
shutil.copy2(best_path, out / "taco_litter_seg.pt")

names = best.names
class_names = [names[i] for i in sorted(names)] if isinstance(names, dict) else list(names)
manifest = {
    "class_names": class_names,
    "framework": "ultralytics",
    "task": "segment",
    "dataset": "TACO",
    "image_size": 640,
    "test_metrics": test_metrics.results_dict,
}
(out / "taco_litter_manifest.json").write_text(json.dumps(manifest, indent=2))
print(list(out.iterdir()))
```

Save/run a Kaggle Notebook version, then download both files from its Output panel. Install locally:

```text
backend/models/taco_litter_seg.pt
backend/models/taco_litter_manifest.json
```

Then install the optional runtime and restart FastAPI:

```powershell
cd SwachhChain-Hackathon\backend
python -m pip install -r requirements-taco.txt
uvicorn main:app --reload --port 8000
```

Open **TACO litter lab**. It should report **WEIGHTS READY**; upload a street photo to see locally generated instance masks and labels. Inference requires neither Kaggle credentials nor a model API key.

## Scope and attribution

TACO's 60 source labels are sparse; `map_10.csv` is a deliberate nine-group consolidation. It groups only litter items and is not a household sorting taxonomy. Keep TACO citation/attribution with demos and verify image terms before redistributing image bytes. The app stores the annotation JSON and class map, but loads image previews from TACO's host rather than bundling the photos.

TACO citation: Proença & Simões, *TACO: Trash Annotations in Context for Litter Detection*, 2020, arXiv:2003.06975. See the included TACO license and source project for details.

Ultralytics is distributed under AGPL-3.0 (with a separate commercial license option). Review its terms for your intended use and comply with the chosen pretrained weights' license before redistribution.
