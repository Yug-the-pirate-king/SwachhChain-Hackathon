# SwachhChain Waste Classifier — model card

## What is bundled

- **Architecture:** MobileNetV2 image classifier
- **Weights:** `backend/models/waste_classifier/best_model.pth` (~9 MB), copied from the locally supplied `EcoIntellect-SwachhaNet/aiml/models/waste_classifier/best_model.pth`
- **Inference:** CPU PyTorch + TorchVision in the FastAPI process; no hosted model, remote vision call, or API key
- **Input:** JPG, PNG or WEBP, resized and ImageNet-normalized using checkpoint settings
- **Output:** class probabilities, top class, confidence and inference time
- **Review gate:** predictions below 60% are flagged for human review. This demo threshold is not a calibrated safety guarantee.

## Checkpoint labels

The checkpoint metadata supplies four output labels: **dry, hazardous, plastic and wet**. The source training pipeline maps cardboard/paper to dry, plastic to plastic, glass/metal to hazardous, and a broad `trash` folder to wet.

The model does **not** have an e-waste or non-waste class. E-waste remains available as a citizen/collector-entered report label, but it is not a model prediction. The classifier is not an object detector and does not estimate volume. A low score routes to review; softmax output is not proof that an image contains waste.

## Demos in the app

Open **AI model lab**:

1. **Live inference:** upload a photo and run it through the included weights.
2. **Confidence gate:** inspect per-class scores, latency and the human-review decision.
3. **Session comparisons:** test several photos and compare temporary results (not persisted).
4. **Report flow:** submit a report and see the same local classifier's output enter the audit trail.

## Reproducibility and limits

The repository contains the trained checkpoint and training code in the original EcoIntellect folder, but not its processed training images. TACO has annotations and downloader code, not a downloaded image corpus. The model lab therefore does not claim fresh training, a reproduced benchmark or current accuracy. If checkpoint metadata includes validation accuracy, the UI labels it as the saved validation result.

For retraining on the intended Wet/Dry/Plastic/E-waste labels, prepare curated data and use `backend/train_kaggle.py` following [KAGGLE_TRAINING_GUIDE.md](KAGGLE_TRAINING_GUIDE.md). The older EcoIntellect training script targets `hazardous`, not `e-waste`. Do not relabel that class; evaluate a retrained checkpoint before claiming e-waste support.

`backend/requirements.txt` installs CPU PyTorch and TorchVision from the official CPU wheel index. After installation, the app and model run locally with no API credentials. Model runtime may exceed some free-host limits, so local laptop inference is the dependable hackathon demo setup.
