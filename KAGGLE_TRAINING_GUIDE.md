# Train SwachhChain's model on Kaggle

This trains the same MobileNetV2 architecture the app already serves. Kaggle is used for training; after you download the two artifacts, inference runs locally in SwachhChain with **no AI API key**.

## 1. Prepare the labels before training

The included checkpoint currently has `dry`, `hazardous`, `plastic`, `wet`. The Kaggle trainer in this folder intentionally trains the target classes:

```text
dry/       paper, cardboard (not plastic)
ewaste/    electronics, circuit boards, chargers, cables
plastic/   plastic packaging and bottles
wet/       food/organic/biodegradable waste
```

Use real labeled images, remove corrupted files and duplicates, and review the class folders manually. Do **not** put glass/metal in `ewaste`; the old checkpoint's `hazardous` label is not the same as e-waste. TACO is a litter-detection dataset and the provided folder has annotations but no downloaded image corpus, so it is not a ready-made four-class training set.

The training script expects this exact layout, with images directly inside each class folder:

```text
swachhchain-data/
├── dry/
├── ewaste/
├── plastic/
└── wet/
```

Aim for at least a few hundred varied images per class if possible. The script makes stratified 80/10/10 train/validation/test splits; keep near-duplicate photos out of the dataset because random splitting can otherwise inflate test accuracy.

## 2. Add the dataset and trainer to Kaggle

1. Sign in to Kaggle and create a **private Dataset** containing the four prepared class folders above. Kaggle's normal UI upload is enough; you do not need a Kaggle API token in this app.
2. Create a new Kaggle Notebook and use **Add Input** to attach that dataset.
3. Upload `backend/train_kaggle.py` from this project as a second private Kaggle Dataset and attach it too. Alternatively, paste that file's code into a notebook cell and save it as `/kaggle/working/train_kaggle.py` with `%%writefile`.
4. In Notebook settings, choose a GPU accelerator if available (for example, T4) and turn **Internet on** for the first run. Internet is only used to download the public ImageNet MobileNetV2 starting weights—not to call a model API. Kaggle quotas and hardware availability can change.

## 3. Confirm Kaggle's input paths

Run this cell and note the actual paths Kaggle prints:

```python
from pathlib import Path
for path in Path("/kaggle/input").iterdir():
    print(path)
    if path.is_dir():
        print("  entries:", [child.name for child in list(path.iterdir())[:12]])
```

Confirm one input contains `dry`, `ewaste`, `plastic`, and `wet`, and another contains `train_kaggle.py`. If your dataset has other source labels (for example `organic`, `paper`, `battery`, or `bottles`), reorganize/copy images into the four target folders first. Only map a source folder after checking what its images actually contain.

If your source datasets have different category names, this Kaggle cell is a starting point. Edit every source folder path and label list to match the datasets you actually inspected:

```python
from pathlib import Path
import shutil

OUTPUT = Path("/kaggle/working/swachhchain-data")
SOURCE_FOLDERS = {
    "wet": [Path("/kaggle/input/YOUR-ORGANIC-DATASET/Organic")],
    "dry": [Path("/kaggle/input/YOUR-PAPER-DATASET/paper"),
            Path("/kaggle/input/YOUR-PAPER-DATASET/cardboard")],
    "plastic": [Path("/kaggle/input/YOUR-PLASTIC-DATASET/plastic")],
    "ewaste": [Path("/kaggle/input/YOUR-EWASTE-DATASET/electronics")],
}
extensions = {".jpg", ".jpeg", ".png", ".webp"}

for label, folders in SOURCE_FOLDERS.items():
    destination = OUTPUT / label
    destination.mkdir(parents=True, exist_ok=True)
    copied = 0
    for folder in folders:
        if not folder.exists():
            raise FileNotFoundError(f"Edit this source path: {folder}")
        for image in folder.rglob("*"):
            if image.is_file() and image.suffix.lower() in extensions:
                # Prefix avoids collisions when source folders reuse filenames.
                name = f"{folder.name}_{copied:07d}{image.suffix.lower()}"
                shutil.copy2(image, destination / name)
                copied += 1
    print(label, copied)
```

Do not map a vague `trash` or `battery` folder without checking its contents; inconsistent labels teach the model the wrong thing. Keep a held-out test split, and watch for same-scene/near-identical photos leaking across splits.

## 4. Train and inspect the held-out test result

Replace the two placeholder paths with the paths printed above:

```python
!python /kaggle/input/YOUR-TRAINER-DATASET/train_kaggle.py \
  --data-dir /kaggle/input/YOUR-WASTE-DATASET \
  --output-dir /kaggle/working/swachhchain-artifacts \
  --epochs 10 \
  --batch-size 32
```

The script prints train loss and validation accuracy each epoch. It selects weights using **validation accuracy**, then evaluates the selected checkpoint once on a separate test split. Review `training_report.json` after training—especially per-class counts and the confusion matrix. Don't report validation accuracy as test accuracy, and don't claim support for non-waste rejection: there is no non-waste class in this training setup.

If GPU memory runs out, retry with `--batch-size 16`. If classes are often confused, inspect mislabeled/duplicate images and add examples before increasing epochs.

## 5. Download and install the trained checkpoint

1. Save/run a Kaggle Notebook version so `/kaggle/working/swachhchain-artifacts/` is available in the notebook's **Output** panel.
2. Download **both** `best_model.pth` and `model_manifest.json`. Keep `training_report.json` as your experiment record.
3. Replace these files in the local project:

```text
SwachhChain-Hackathon/backend/models/waste_classifier/best_model.pth
SwachhChain-Hackathon/backend/models/waste_classifier/model_manifest.json
```

Keep the files from the **same training run** together. The manifest drives the app's class labels and model card. The checkpoint contains the trained weights, class order, input normalization and saved validation/test metrics.
Update `MODEL_CARD.md` to reflect your dataset, labels and held-out test result before presenting the new model.

## 6. Run the model in the app

Install dependencies once, then restart FastAPI so it loads the new weights:

```powershell
cd SwachhChain-Hackathon\backend
python -m pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

In another terminal:

```powershell
cd SwachhChain-Hackathon\frontend
npm run dev
```

Open **AI model lab** and upload a test photo from each class. Check that the four displayed labels include **E-waste** and that confidence scores look sensible. Then submit a citizen report and confirm it uses the same local checkpoint. Check `http://localhost:8000/api/model/info` for the loaded class list and checkpoint metrics.

To run the real checkpoint integration test:

```powershell
cd SwachhChain-Hackathon\backend
python -m unittest discover -s tests -v
```

The suite also tests the ledger, uploads, QR codes and status handovers. The saved accuracy is not a guarantee on phone photos; test varied lighting, backgrounds and unseen examples before relying on the model.

## What this model can and cannot do

- **Can:** assign one of four image-level labels and return class probabilities.
- **Cannot:** find bounding boxes, estimate volume, or reliably detect that an image contains no waste. A low-confidence result is sent for human review; it is not auto-rejected.
- **E-waste:** becomes a model class only after training and installing this new checkpoint/manifest. It is not inferred by relabeling the old `hazardous` class.
