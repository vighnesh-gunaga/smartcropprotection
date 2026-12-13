"""
Read-only YOLO Model Evaluation System for Smart Crop Protection Application.

Evaluates backend/weights/wildlife_v3_best.pt against wildlife_dataset_7class_final
without modifying any images, labels, weights, or production code:
  1. Model & data.yaml class-mapping verification (stops on mismatch).
  2. Standard validation mAP evaluation (conf=0.001, imgsz=640, iou=0.40).
  3. Fixed-confidence validation comparison (conf=0.50 vs conf=0.60) with 1-to-1 IoU matching.
  4. In-memory camera-condition robustness evaluation on validation images.
  5. Visual error analysis across 8 targeted categories with 1-to-1 IoU matching.
  6. Final independent test split evaluation (conf=0.001 standard mAP + conf=0.50 operating point).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml
from ultralytics import YOLO

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_MODEL_PATH = BACKEND_DIR / "weights" / "wildlife_v3_best.pt"
DEFAULT_OUTPUT_DIR = BACKEND_DIR / "evaluation_outputs"

EXPECTED_CLASSES: dict[int, str] = {
    0: "elephant",
    1: "monkey",
    2: "wild_boar",
    3: "human",
    4: "dog",
    5: "goat",
    6: "cattle",
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
STANDARD_CONF = 0.001
COMPARISON_CONFS = (0.50, 0.60)
DEFAULT_IMGSZ = 640
DEFAULT_IOU = 0.40
MATCH_IOU_THRESHOLD = 0.50


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def find_dataset_yaml(explicit_path: Path | None) -> Path | None:
    if explicit_path is not None:
        return explicit_path if explicit_path.is_file() else None
    candidates = [
        PROJECT_ROOT / "wildlife_dataset_7class_final" / "data.yaml",
        BACKEND_DIR / "wildlife_dataset_7class_final" / "data.yaml",
        PROJECT_ROOT / "dataset_audit" / "wildlife_dataset_7class_final" / "data.yaml",
        PROJECT_ROOT / "dataset_audit" / "data.yaml",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def resolve_split_dir(data_cfg: dict[str, Any], data_yaml: Path, split: str) -> Path:
    base = Path(data_cfg.get("path", data_yaml.parent))
    if not base.is_absolute():
        base = (data_yaml.parent / base).resolve()
    raw = data_cfg.get(split)
    if raw is None:
        return base / "images" / split
    p = Path(raw)
    return p if p.is_absolute() else (base / p).resolve()


def infer_labels_dir(images_dir: Path) -> Path:
    parts = list(images_dir.parts)
    for i in range(len(parts) - 1, -1, -1):
        if parts[i] == "images":
            parts[i] = "labels"
            return Path(*parts)
    return images_dir.parent / "labels"


def normalize_names(raw_names: Any) -> dict[int, str]:
    if isinstance(raw_names, list):
        return {idx: str(name).strip() for idx, name in enumerate(raw_names)}
    if isinstance(raw_names, dict):
        return {int(k): str(v).strip() for k, v in raw_names.items()}
    return {}


def verify_dataset_and_classes(
    data_yaml: Path,
    model_names: dict[int, str],
) -> tuple[dict[str, Any], dict[int, str], list[str]]:
    with data_yaml.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    errors: list[str] = []
    if model_names != EXPECTED_CLASSES:
        errors.append(
            f"Checkpoint class mapping {model_names} does not match expected {EXPECTED_CLASSES}."
        )

    yaml_names = normalize_names(cfg.get("names"))
    if yaml_names != EXPECTED_CLASSES:
        errors.append(
            f"data.yaml class mapping {yaml_names} does not match expected {EXPECTED_CLASSES}."
        )

    for split in ("train", "val", "test"):
        img_dir = resolve_split_dir(cfg, data_yaml, split)
        lbl_dir = infer_labels_dir(img_dir)
        if not img_dir.is_dir():
            errors.append(f"Missing {split} images directory: {img_dir}")
        if not lbl_dir.is_dir():
            errors.append(f"Missing {split} labels directory: {lbl_dir}")

    return cfg, yaml_names, errors


def load_gt_boxes(label_path: Path, img_w: int, img_h: int) -> list[dict[str, Any]]:
    if not label_path.is_file():
        return []
    boxes = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) < 5:
            continue
        cls_id = int(float(parts[0]))
        cx, cy, bw, bh = [float(v) for v in parts[1:5]]
        x1 = (cx - bw / 2.0) * img_w
        y1 = (cy - bh / 2.0) * img_h
        x2 = (cx + bw / 2.0) * img_w
        y2 = (cy + bh / 2.0) * img_h
        boxes.append({"cls_id": cls_id, "xyxy": [x1, y1, x2, y2]})
    return boxes


def compute_iou(box_a: list[float], box_b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def match_predictions_one_to_one(
    gt_boxes: list[dict[str, Any]],
    preds: list[dict[str, Any]],
    iou_threshold: float = MATCH_IOU_THRESHOLD,
) -> tuple[dict[int, int], set[int]]:
    """
    Greedy 1-to-1 matching sorted by descending IoU (tie-broken by prediction confidence).
    Returns:
      - gt_to_pred: mapping gt_idx -> pred_idx (each pred_idx used at most once)
      - unmatched_preds: set of pred_idx not matched to any GT box (background FPs)
    """
    candidates: list[tuple[float, float, int, int]] = []
    for gi, gt in enumerate(gt_boxes):
        for pi, pr in enumerate(preds):
            ov = compute_iou(gt["xyxy"], pr["xyxy"])
            if ov >= iou_threshold:
                candidates.append((ov, pr["conf"], gi, pi))

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    matched_gt: set[int] = set()
    matched_pred: set[int] = set()
    gt_to_pred: dict[int, int] = {}

    for _, _, gi, pi in candidates:
        if gi in matched_gt or pi in matched_pred:
            continue
        matched_gt.add(gi)
        matched_pred.add(pi)
        gt_to_pred[gi] = pi

    unmatched_preds = set(range(len(preds))) - matched_pred
    return gt_to_pred, unmatched_preds


def extract_confusion_details(
    cm_matrix: list[list[float]] | None,
    names: dict[int, str],
) -> dict[str, Any]:
    """
    Extract verified per-class confusion counts from Ultralytics ConfusionMatrix.
    Ultralytics convention: rows = predicted (0..N-1, N=background), cols = ground truth (0..N-1, N=background).
    """
    if cm_matrix is None:
        return {"error": "Confusion matrix unavailable."}

    num_classes = len(names)
    expected_dim = num_classes + 1
    if len(cm_matrix) != expected_dim or any(len(row) != expected_dim for row in cm_matrix):
        raise ValueError(
            f"Unexpected confusion matrix dimensions; expected {expected_dim}x{expected_dim}."
        )
    if names != EXPECTED_CLASSES:
        raise ValueError(f"Unexpected class ordering for confusion matrix: {names}")

    bg_idx = num_classes
    per_class_counts: dict[str, dict[str, int]] = {}
    for cid, cname in names.items():
        gt_total = int(sum(cm_matrix[r][cid] for r in range(expected_dim)))
        matched_tp = int(cm_matrix[cid][cid])
        missed_fn = int(cm_matrix[bg_idx][cid])
        class_misclassified = int(sum(cm_matrix[r][cid] for r in range(num_classes) if r != cid))
        background_fp = int(cm_matrix[cid][bg_idx])
        pred_total = int(sum(cm_matrix[cid][c] for c in range(expected_dim)))
        per_class_counts[cname] = {
            "gt_count": gt_total,
            "matched_tp": matched_tp,
            "missed_fn": missed_fn,
            "class_misclassified_fn": class_misclassified,
            "background_fp": background_fp,
            "total_predictions": pred_total,
        }

    name_to_id = {v: k for k, v in names.items()}
    targeted_pairs = [
        ("wild_boar_as_cattle", "wild_boar", "cattle"),
        ("wild_boar_as_goat", "wild_boar", "goat"),
        ("cattle_as_wild_boar", "cattle", "wild_boar"),
        ("monkey_as_goat", "monkey", "goat"),
        ("monkey_as_dog", "monkey", "dog"),
    ]
    targeted_confusions = {
        key: int(cm_matrix[name_to_id[pred_n]][name_to_id[gt_n]])
        for key, gt_n, pred_n in targeted_pairs
    }
    targeted_confusions["missed_monkey"] = int(cm_matrix[bg_idx][name_to_id["monkey"]])
    targeted_confusions["missed_wild_boar"] = int(cm_matrix[bg_idx][name_to_id["wild_boar"]])

    return {
        "per_class_counts": per_class_counts,
        "targeted_confusions": targeted_confusions,
    }


def extract_standard_map_metrics(model: YOLO, val_res: Any, split: str, conf: float, iou: float) -> dict[str, Any]:
    names = normalize_names(model.names)
    box = val_res.box
    per_class = {}
    for idx, cls_idx in enumerate(getattr(box, "ap_class_index", [])):
        cid = int(cls_idx)
        p, r, ap50, ap = box.class_result(idx)
        per_class[names.get(cid, str(cid))] = {
            "class_id": cid,
            "precision": round(float(p), 4),
            "recall": round(float(r), 4),
            "mAP50": round(float(ap50), 4),
            "mAP50_95": round(float(ap), 4),
        }

    return {
        "split": split,
        "settings": {"imgsz": DEFAULT_IMGSZ, "conf": conf, "iou": iou},
        "overall": {
            "precision": round(float(box.mp), 4),
            "recall": round(float(box.mr), 4),
            "mAP50": round(float(box.map50), 4),
            "mAP50_95": round(float(box.map), 4),
        },
        "per_class": per_class,
    }


def evaluate_fixed_confidence_split(
    model: YOLO,
    images_dir: Path,
    labels_dir: Path,
    split: str,
    conf: float,
    iou: float,
    execution_errors: list[str],
    val_res: Any | None = None,
) -> dict[str, Any]:
    """
    Evaluate a split at a fixed operating confidence using strict 1-to-1 IoU matching,
    separating matched TPs, missed GTs, background FPs, and class-to-class confusions.
    """
    names = normalize_names(model.names)
    per_class: dict[str, dict[str, int]] = {
        cname: {"gt_count": 0, "matched_tp": 0, "missed_fn": 0, "class_misclassified_fn": 0, "background_fp": 0}
        for cname in names.values()
    }
    confusion_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    image_paths = sorted(p for p in images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    for img_path in image_paths:
        img = cv2.imread(str(img_path))
        if img is None:
            execution_errors.append(f"[{split} conf={conf}] Unreadable image: {img_path}")
            continue
        h, w = img.shape[:2]
        gt_boxes = load_gt_boxes(labels_dir / f"{img_path.stem}.txt", w, h)

        res = model.predict(source=img, imgsz=DEFAULT_IMGSZ, conf=conf, iou=iou, verbose=False)[0]
        preds = []
        if res.boxes is not None:
            for b in res.boxes:
                preds.append({
                    "cls_id": int(b.cls[0].item()),
                    "conf": float(b.conf[0].item()),
                    "xyxy": b.xyxy[0].cpu().tolist(),
                })

        gt_to_pred, unmatched_preds = match_predictions_one_to_one(gt_boxes, preds)

        for gi, gt in enumerate(gt_boxes):
            gt_name = names.get(gt["cls_id"], str(gt["cls_id"]))
            per_class[gt_name]["gt_count"] += 1
            if gi not in gt_to_pred:
                per_class[gt_name]["missed_fn"] += 1
                confusion_counts[gt_name]["MISSED"] += 1
            else:
                pred = preds[gt_to_pred[gi]]
                pred_name = names.get(pred["cls_id"], str(pred["cls_id"]))
                confusion_counts[gt_name][pred_name] += 1
                if pred["cls_id"] == gt["cls_id"]:
                    per_class[gt_name]["matched_tp"] += 1
                else:
                    per_class[gt_name]["class_misclassified_fn"] += 1

        for pi in unmatched_preds:
            pred_name = names.get(preds[pi]["cls_id"], str(preds[pi]["cls_id"]))
            per_class[pred_name]["background_fp"] += 1
            confusion_counts["BACKGROUND"][pred_name] += 1

    ultralytics_cm = None
    if val_res is not None and getattr(val_res, "confusion_matrix", None) is not None:
        ultralytics_cm = extract_confusion_details(val_res.confusion_matrix.matrix.tolist(), names)

    return {
        "split": split,
        "settings": {"imgsz": DEFAULT_IMGSZ, "conf": conf, "iou": iou, "match_iou": MATCH_IOU_THRESHOLD},
        "per_class_one_to_one": per_class,
        "targeted_confusions_one_to_one": {
            "wild_boar_as_cattle": confusion_counts["wild_boar"]["cattle"],
            "wild_boar_as_goat": confusion_counts["wild_boar"]["goat"],
            "cattle_as_wild_boar": confusion_counts["cattle"]["wild_boar"],
            "monkey_as_goat": confusion_counts["monkey"]["goat"],
            "monkey_as_dog": confusion_counts["monkey"]["dog"],
            "missed_monkey": confusion_counts["monkey"]["MISSED"],
            "missed_wild_boar": confusion_counts["wild_boar"]["MISSED"],
        },
        "ultralytics_confusion_matrix": ultralytics_cm,
    }


def apply_camera_perturbations(img: np.ndarray) -> dict[str, np.ndarray]:
    h, w = img.shape[:2]
    low_res_small = cv2.resize(img, (max(32, w // 2), max(32, h // 2)), interpolation=cv2.INTER_AREA)
    low_res = cv2.resize(low_res_small, (w, h), interpolation=cv2.INTER_LINEAR)

    table_05 = np.array([((i / 255.0) ** (1.0 / 0.5)) * 255 for i in range(256)], dtype=np.uint8)
    low_bright = cv2.LUT(img, table_05)

    low_contrast = cv2.convertScaleAbs(img, alpha=0.65, beta=55)
    mild_blur = cv2.GaussianBlur(img, (5, 5), 1.5)

    table_055 = np.array([((i / 255.0) ** (1.0 / 0.55)) * 255 for i in range(256)], dtype=np.uint8)
    combined = cv2.GaussianBlur(cv2.LUT(img, table_055), (5, 5), 1.5)

    return {
        "original": img,
        "reduced_resolution": low_res,
        "low_brightness": low_bright,
        "low_contrast": low_contrast,
        "mild_blur": mild_blur,
        "combined_low_light_and_blur": combined,
    }


def run_camera_condition_eval(
    model: YOLO,
    val_images_dir: Path,
    val_labels_dir: Path,
    conf: float,
    iou: float,
    max_images: int | None,
    execution_errors: list[str],
) -> dict[str, Any]:
    names = normalize_names(model.names)
    image_paths = sorted(p for p in val_images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    if max_images is not None:
        image_paths = image_paths[:max_images]

    summary: dict[str, dict[str, dict[str, int]]] = defaultdict(
        lambda: defaultdict(
            lambda: {"gt_count": 0, "matched_tp": 0, "misclassified_fn": 0, "missed_fn": 0, "background_fp": 0}
        )
    )

    for img_path in image_paths:
        img = cv2.imread(str(img_path))
        if img is None:
            execution_errors.append(f"[camera_conditions] Unreadable image: {img_path}")
            continue
        h, w = img.shape[:2]
        gt_boxes = load_gt_boxes(val_labels_dir / f"{img_path.stem}.txt", w, h)

        for cond_name, cond_img in apply_camera_perturbations(img).items():
            res = model.predict(source=cond_img, imgsz=DEFAULT_IMGSZ, conf=conf, iou=iou, verbose=False)[0]
            preds = []
            if res.boxes is not None:
                for b in res.boxes:
                    preds.append({
                        "cls_id": int(b.cls[0].item()),
                        "conf": float(b.conf[0].item()),
                        "xyxy": b.xyxy[0].cpu().tolist(),
                    })

            gt_to_pred, unmatched_preds = match_predictions_one_to_one(gt_boxes, preds)
            for gi, gt in enumerate(gt_boxes):
                gt_name = names.get(gt["cls_id"], str(gt["cls_id"]))
                summary[cond_name][gt_name]["gt_count"] += 1
                if gi not in gt_to_pred:
                    summary[cond_name][gt_name]["missed_fn"] += 1
                elif preds[gt_to_pred[gi]]["cls_id"] == gt["cls_id"]:
                    summary[cond_name][gt_name]["matched_tp"] += 1
                else:
                    summary[cond_name][gt_name]["misclassified_fn"] += 1

            for pi in unmatched_preds:
                pred_name = names.get(preds[pi]["cls_id"], str(preds[pi]["cls_id"]))
                summary[cond_name][pred_name]["background_fp"] += 1

    return {
        "split": "val",
        "settings": {"imgsz": DEFAULT_IMGSZ, "conf": conf, "iou": iou, "match_iou": MATCH_IOU_THRESHOLD},
        "conditions": {k: {ck: dict(cv) for ck, cv in v.items()} for k, v in summary.items()},
    }


def run_visual_error_analysis(
    model: YOLO,
    val_images_dir: Path,
    val_labels_dir: Path,
    output_dir: Path,
    conf: float,
    iou: float,
    execution_errors: list[str],
    max_per_category: int = 30,
) -> dict[str, Any]:
    names = normalize_names(model.names)
    categories: dict[str, list[dict[str, Any]]] = {
        "1_correct_wild_boar": [],
        "2_wild_boar_as_cattle": [],
        "3_wild_boar_as_goat": [],
        "4_correct_cattle": [],
        "5_monkey_as_goat": [],
        "6_monkey_as_dog": [],
        "7_missed_monkey": [],
        "8_missed_wild_boar": [],
    }
    vis_root = output_dir / "visual_errors"
    for cat in categories:
        (vis_root / cat).mkdir(parents=True, exist_ok=True)

    image_paths = sorted(p for p in val_images_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    for img_path in image_paths:
        img = cv2.imread(str(img_path))
        if img is None:
            execution_errors.append(f"[visual_error_analysis] Unreadable image: {img_path}")
            continue
        h, w = img.shape[:2]
        gt_boxes = load_gt_boxes(val_labels_dir / f"{img_path.stem}.txt", w, h)
        if not gt_boxes:
            continue

        res = model.predict(source=str(img_path), imgsz=DEFAULT_IMGSZ, conf=conf, iou=iou, verbose=False)[0]
        preds = []
        if res.boxes is not None:
            for b in res.boxes:
                preds.append({
                    "cls_id": int(b.cls[0].item()),
                    "conf": float(b.conf[0].item()),
                    "xyxy": b.xyxy[0].cpu().tolist(),
                })

        gt_to_pred, unmatched_preds = match_predictions_one_to_one(gt_boxes, preds)
        unmatched_list = [
            {
                "predicted": names.get(preds[pi]["cls_id"], str(preds[pi]["cls_id"])),
                "confidence": round(preds[pi]["conf"], 4),
            }
            for pi in sorted(unmatched_preds)
        ]

        for gi, gt in enumerate(gt_boxes):
            gt_name = names.get(gt["cls_id"], str(gt["cls_id"]))
            if gt_name not in {"wild_boar", "cattle", "monkey"}:
                continue

            best_pred = preds[gt_to_pred[gi]] if gi in gt_to_pred else None
            pred_name = names.get(best_pred["cls_id"], "NONE") if best_pred else "MISSED"
            pred_conf = round(best_pred["conf"], 4) if best_pred else 0.0

            cat_key = None
            if gt_name == "wild_boar":
                if best_pred is None:
                    cat_key = "8_missed_wild_boar"
                elif pred_name == "wild_boar":
                    cat_key = "1_correct_wild_boar"
                elif pred_name == "cattle":
                    cat_key = "2_wild_boar_as_cattle"
                elif pred_name == "goat":
                    cat_key = "3_wild_boar_as_goat"
            elif gt_name == "cattle" and pred_name == "cattle":
                cat_key = "4_correct_cattle"
            elif gt_name == "monkey":
                if best_pred is None:
                    cat_key = "7_missed_monkey"
                elif pred_name == "goat":
                    cat_key = "5_monkey_as_goat"
                elif pred_name == "dog":
                    cat_key = "6_monkey_as_dog"

            if cat_key is None:
                continue

            categories[cat_key].append({
                "filename": img_path.name,
                "ground_truth": gt_name,
                "predicted": pred_name,
                "confidence": pred_conf,
                "unmatched_predictions_on_image": unmatched_list,
            })

            if len(categories[cat_key]) <= max_per_category:
                canvas = img.copy()
                gx1, gy1, gx2, gy2 = [int(v) for v in gt["xyxy"]]
                cv2.rectangle(canvas, (gx1, gy1), (gx2, gy2), (0, 255, 0), 2)
                cv2.putText(canvas, f"GT: {gt_name}", (gx1, max(20, gy1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                if best_pred is not None:
                    px1, py1, px2, py2 = [int(v) for v in best_pred["xyxy"]]
                    cv2.rectangle(canvas, (px1, py1), (px2, py2), (0, 0, 255), 2)
                    cv2.putText(canvas, f"PRED: {pred_name} {pred_conf:.2f}", (px1, min(h - 10, py2 + 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                for pi in unmatched_preds:
                    ux1, uy1, ux2, uy2 = [int(v) for v in preds[pi]["xyxy"]]
                    uname = names.get(preds[pi]["cls_id"], str(preds[pi]["cls_id"]))
                    cv2.rectangle(canvas, (ux1, uy1), (ux2, uy2), (0, 165, 255), 2)
                    cv2.putText(canvas, f"FP: {uname} {preds[pi]['conf']:.2f}", (ux1, max(20, uy1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 2)
                cv2.imwrite(str(vis_root / cat_key / img_path.name), canvas)

    return {
        "split": "val",
        "settings": {"imgsz": DEFAULT_IMGSZ, "conf": conf, "iou": iou, "match_iou": MATCH_IOU_THRESHOLD},
        "categories": categories,
    }


def main() -> int:
    start_ts = datetime.now(timezone.utc)
    start_mono = time.monotonic()
    execution_errors: list[str] = []

    parser = argparse.ArgumentParser(description="Read-only evaluation for wildlife_v3_best.pt.")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--data", type=Path, default=None, help="Path to dataset data.yaml")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--iou", type=float, default=DEFAULT_IOU)
    parser.add_argument("--cam-max-images", type=int, default=None)
    parser.add_argument("--skip-test", action="store_true")
    args = parser.parse_args()

    if not args.model.is_file():
        print(f"ERROR: Model checkpoint not found: {args.model}", file=sys.stderr)
        return 1

    model = YOLO(str(args.model))
    model_names = normalize_names(model.names)
    model_sha = file_sha256(args.model)
    print(f"Model Path  : {args.model}")
    print(f"SHA256      : {model_sha}")
    print(f"Class Names : {model_names}")

    data_yaml = find_dataset_yaml(args.data)
    if data_yaml is None:
        print(
            "\nMISSING DATASET: Could not locate wildlife_dataset_7class_final/data.yaml locally.\n"
            "Expected --data <path/to/data.yaml> or one of:\n"
            f"  - {PROJECT_ROOT / 'wildlife_dataset_7class_final' / 'data.yaml'}\n"
            f"  - {BACKEND_DIR / 'wildlife_dataset_7class_final' / 'data.yaml'}\n"
            f"  - {PROJECT_ROOT / 'dataset_audit' / 'wildlife_dataset_7class_final' / 'data.yaml'}\n"
            "Stopping without downloading datasets or fabricating metrics.",
            file=sys.stderr,
        )
        return 2

    cfg, yaml_names, validation_errors = verify_dataset_and_classes(data_yaml, model_names)
    if validation_errors:
        print("\nVALIDATION ERRORS (stopping without remapping or fabricating metrics):", file=sys.stderr)
        for item in validation_errors:
            print(f"  - {item}", file=sys.stderr)
        return 2

    args.output_dir.mkdir(parents=True, exist_ok=True)
    val_img_dir = resolve_split_dir(cfg, data_yaml, "val")
    val_lbl_dir = infer_labels_dir(val_img_dir)
    test_img_dir = resolve_split_dir(cfg, data_yaml, "test")
    test_lbl_dir = infer_labels_dir(test_img_dir)

    report: dict[str, Any] = {
        "metadata": {
            "model_path": str(args.model),
            "model_sha256": model_sha,
            "model_classes": model_names,
            "data_yaml": str(data_yaml),
            "data_yaml_classes": yaml_names,
            "evaluation_settings": {
                "imgsz": DEFAULT_IMGSZ,
                "iou": args.iou,
                "standard_map_conf": STANDARD_CONF,
                "comparison_confs": list(COMPARISON_CONFS),
                "camera_condition_conf": 0.50,
                "visual_error_conf": 0.50,
                "match_iou_threshold": MATCH_IOU_THRESHOLD,
                "cam_max_images": args.cam_max_images,
            },
            "start_time_utc": start_ts.isoformat(),
        },
        "execution_errors": execution_errors,
    }

    try:
        # 1. Standard Validation mAP Evaluation (conf=0.001)
        val_std = model.val(
            data=str(data_yaml),
            split="val",
            imgsz=DEFAULT_IMGSZ,
            conf=STANDARD_CONF,
            iou=args.iou,
            plots=True,
            project=str(args.output_dir),
            name="val_standard_map",
            exist_ok=True,
        )
        report["val_standard_map"] = extract_standard_map_metrics(model, val_std, "val", STANDARD_CONF, args.iou)

        # 2. Fixed-Confidence Validation Comparison (conf=0.50 vs 0.60)
        report["val_threshold_comparison"] = {}
        for comp_conf in COMPARISON_CONFS:
            val_fixed = model.val(
                data=str(data_yaml),
                split="val",
                imgsz=DEFAULT_IMGSZ,
                conf=comp_conf,
                iou=args.iou,
                plots=True,
                project=str(args.output_dir),
                name=f"val_conf{int(comp_conf * 100):03d}",
                exist_ok=True,
            )
            report["val_threshold_comparison"][f"conf_{comp_conf:.2f}"] = evaluate_fixed_confidence_split(
                model=model,
                images_dir=val_img_dir,
                labels_dir=val_lbl_dir,
                split="val",
                conf=comp_conf,
                iou=args.iou,
                execution_errors=execution_errors,
                val_res=val_fixed,
            )

        # 3. In-Memory Camera-Condition Robustness (val only, conf=0.50)
        report["camera_conditions"] = run_camera_condition_eval(
            model=model,
            val_images_dir=val_img_dir,
            val_labels_dir=val_lbl_dir,
            conf=0.50,
            iou=args.iou,
            max_images=args.cam_max_images,
            execution_errors=execution_errors,
        )

        # 4. Visual Error Analysis (val only, conf=0.50)
        report["visual_error_analysis"] = run_visual_error_analysis(
            model=model,
            val_images_dir=val_img_dir,
            val_labels_dir=val_lbl_dir,
            output_dir=args.output_dir,
            conf=0.50,
            iou=args.iou,
            execution_errors=execution_errors,
        )

        # 5. Final Independent Test Evaluation (last, no threshold tuning)
        if not args.skip_test:
            test_std = model.val(
                data=str(data_yaml),
                split="test",
                imgsz=DEFAULT_IMGSZ,
                conf=STANDARD_CONF,
                iou=args.iou,
                plots=True,
                project=str(args.output_dir),
                name="test_standard_map",
                exist_ok=True,
            )
            test_fixed = model.val(
                data=str(data_yaml),
                split="test",
                imgsz=DEFAULT_IMGSZ,
                conf=0.50,
                iou=args.iou,
                plots=True,
                project=str(args.output_dir),
                name="test_conf050",
                exist_ok=True,
            )
            report["test_independent_evaluation"] = {
                "standard_map": extract_standard_map_metrics(model, test_std, "test", STANDARD_CONF, args.iou),
                "operating_point_050": evaluate_fixed_confidence_split(
                    model=model,
                    images_dir=test_img_dir,
                    labels_dir=test_lbl_dir,
                    split="test",
                    conf=0.50,
                    iou=args.iou,
                    execution_errors=execution_errors,
                    val_res=test_fixed,
                ),
            }

    except Exception as exc:
        execution_errors.append(f"Fatal evaluation exception: {exc}")
        raise
    finally:
        end_ts = datetime.now(timezone.utc)
        report["metadata"]["end_time_utc"] = end_ts.isoformat()
        report["metadata"]["duration_seconds"] = round(time.monotonic() - start_mono, 2)
        summary_path = args.output_dir / "evaluation_report.json"
        summary_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\nEvaluation complete. Report saved to: {args.output_dir / 'evaluation_report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
