"""Train a SwachhChain MobileNetV2 checkpoint on Kaggle or another PyTorch host.

Expected input layout (one folder per class; this script makes a stratified split):
    dataset/
      dry/
      ewaste/
      plastic/
      wet/
"""

from __future__ import annotations

import argparse
import copy
import json
import random
from datetime import datetime, timezone
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms

IMAGE_SIZE = (224, 224)
NORM_MEAN = [0.485, 0.456, 0.406]
NORM_STD = [0.229, 0.224, 0.225]
EXPECTED_CLASSES = {"dry", "ewaste", "plastic", "wet"}


def stratified_split(targets: list[int], class_count: int, seed: int):
    rng = random.Random(seed)
    train_ids, validation_ids, test_ids = [], [], []
    per_class_counts = {}
    for class_id in range(class_count):
        indexes = [index for index, target in enumerate(targets) if target == class_id]
        rng.shuffle(indexes)
        if len(indexes) < 10:
            raise ValueError(
                f"Class {class_id} has only {len(indexes)} images; add at least 10 "
                "per class (more is strongly recommended)."
            )
        test_count = max(1, round(len(indexes) * 0.1))
        validation_count = max(1, round(len(indexes) * 0.1))
        train_count = len(indexes) - test_count - validation_count
        train_ids.extend(indexes[:train_count])
        validation_ids.extend(indexes[train_count:train_count + validation_count])
        test_ids.extend(indexes[train_count + validation_count:])
        per_class_counts[class_id] = {
            "all": len(indexes),
            "train": train_count,
            "validation": validation_count,
            "test": test_count,
        }
    rng.shuffle(train_ids)
    rng.shuffle(validation_ids)
    rng.shuffle(test_ids)
    return train_ids, validation_ids, test_ids, per_class_counts


def evaluate(model, loader, device, class_count):
    model.eval()
    confusion = torch.zeros(class_count, class_count, dtype=torch.int64)
    loss_total = 0.0
    total = 0
    correct = 0
    criterion = nn.CrossEntropyLoss()
    with torch.inference_mode():
        for images, labels in loader:
            images, labels = images.to(device), labels.to(device)
            logits = model(images)
            loss_total += criterion(logits, labels).item() * labels.size(0)
            predicted = logits.argmax(dim=1)
            correct += (predicted == labels).sum().item()
            total += labels.size(0)
            for actual, guess in zip(labels.cpu(), predicted.cpu()):
                confusion[actual, guess] += 1
    return {
        "accuracy": correct / max(1, total),
        "loss": loss_total / max(1, total),
        "confusion_matrix": confusion.tolist(),
    }


def train(args):
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)
    if not torch.cuda.is_available():
        torch.set_num_threads(min(4, torch.get_num_threads()))

    data_root = Path(args.data_dir)
    output_root = Path(args.output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    base = datasets.ImageFolder(data_root)
    if set(base.classes) != EXPECTED_CLASSES:
        raise ValueError(
            f"Expected exactly these class folders: {sorted(EXPECTED_CLASSES)}. "
            f"Found: {base.classes}"
        )
    train_indices, validation_indices, test_indices, counts = stratified_split(
        base.targets, len(base.classes), args.seed
    )

    train_transform = transforms.Compose([
        transforms.Resize(IMAGE_SIZE),
        transforms.RandomHorizontalFlip(),
        transforms.ColorJitter(brightness=0.12, contrast=0.12, saturation=0.08),
        transforms.ToTensor(),
        transforms.Normalize(NORM_MEAN, NORM_STD),
    ])
    evaluation_transform = transforms.Compose([
        transforms.Resize(IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(NORM_MEAN, NORM_STD),
    ])
    train_data = Subset(datasets.ImageFolder(data_root, transform=train_transform), train_indices)
    validation_data = Subset(datasets.ImageFolder(data_root, transform=evaluation_transform), validation_indices)
    test_data = Subset(datasets.ImageFolder(data_root, transform=evaluation_transform), test_indices)

    workers = min(args.workers, 2)
    loader_options = {
        "batch_size": args.batch_size,
        "num_workers": workers,
        "pin_memory": torch.cuda.is_available(),
    }
    train_loader = DataLoader(train_data, shuffle=True, **loader_options)
    validation_loader = DataLoader(validation_data, shuffle=False, **loader_options)
    test_loader = DataLoader(test_data, shuffle=False, **loader_options)

    # Kaggle Internet must be enabled on the first run to fetch these public
    # ImageNet transfer-learning weights. Inference later uses only our checkpoint.
    model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.DEFAULT)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(base.classes))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()
    best_accuracy = -1.0
    best_state = None

    for epoch in range(1, args.epochs + 1):
        model.train()
        total_loss = 0.0
        seen = 0
        for images, labels in train_loader:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(images), labels)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * labels.size(0)
            seen += labels.size(0)

        validation = evaluate(model, validation_loader, device, len(base.classes))
        train_loss = total_loss / max(1, seen)
        print(
            f"epoch {epoch:02d}/{args.epochs} "
            f"train_loss={train_loss:.4f} "
            f"val_loss={validation['loss']:.4f} "
            f"val_accuracy={validation['accuracy']:.4f}",
            flush=True,
        )
        if validation["accuracy"] > best_accuracy:
            best_accuracy = validation["accuracy"]
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}

    if best_state is None:
        raise RuntimeError("Training did not produce a checkpoint.")
    model.load_state_dict(best_state)
    model.to(device)
    test = evaluate(model, test_loader, device, len(base.classes))
    class_names = list(base.classes)  # ImageFolder's alphabetical order is checkpoint order.
    checkpoint = {
        "model_state_dict": best_state,
        "class_names": class_names,
        "image_size": list(IMAGE_SIZE),
        "norm_mean": NORM_MEAN,
        "norm_std": NORM_STD,
        "architecture": "mobilenet_v2",
        "num_classes": len(class_names),
        "best_val_accuracy": round(best_accuracy, 6),
        "test_accuracy": round(test["accuracy"], 6),
    }
    checkpoint_path = output_root / "best_model.pth"
    torch.save(checkpoint, checkpoint_path)

    manifest = {
        "architecture": checkpoint["architecture"],
        "class_names": class_names,
        "image_size": list(IMAGE_SIZE),
        "norm_mean": NORM_MEAN,
        "norm_std": NORM_STD,
        "best_val_accuracy": checkpoint["best_val_accuracy"],
        "test_accuracy": checkpoint["test_accuracy"],
        "confidence_threshold": 0.6,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (output_root / "model_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    report = {
        "device": str(device),
        "classes": class_names,
        "class_counts": {base.classes[key]: value for key, value in counts.items()},
        "best_validation": {
            "accuracy": checkpoint["best_val_accuracy"],
            "confusion_matrix": evaluate(model, validation_loader, device, len(class_names))["confusion_matrix"],
        },
        "held_out_test": test,
        "confusion_matrix_axis": "rows=actual class, columns=predicted class; class order is listed above",
    }
    (output_root / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved model: {checkpoint_path}")
    print(f"Validation accuracy: {checkpoint['best_val_accuracy']:.2%}")
    print(f"Held-out test accuracy: {checkpoint['test_accuracy']:.2%}")
    print(f"Class order: {class_names}")
    print(f"Also saved model_manifest.json and training_report.json in {output_root}")


def main():
    parser = argparse.ArgumentParser(description="Train SwachhChain's four-class MobileNetV2 model.")
    parser.add_argument("--data-dir", required=True, help="Root containing dry/, ewaste/, plastic/ and wet/ folders.")
    parser.add_argument("--output-dir", default="artifacts", help="Directory for checkpoint and metrics.")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    train(args)


if __name__ == "__main__":
    main()
