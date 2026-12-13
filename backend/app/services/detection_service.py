"""
Wildlife and Toy Detection Service.

Uses the selected production YOLO11s V3 checkpoint (`wildlife_v3_best.pt`)
for real-world wildlife detection across 7 classes:
  0: elephant, 1: monkey, 2: wild_boar, 3: human, 4: dog, 5: goat, 6: cattle

Preserves the existing wildlife class filtering (`elephant`, `monkey`,
`wild_boar`, `cattle`), ignored classes (`dog`, `human`, `person`, `goat`),
threat levels, and optional toy-model (`toys_best.pt`) support.
By default (`settings.ENABLE_TOY_MODEL = False`), production detection runs
strictly on `wildlife_v3_best.pt` so toy predictions are never reported as
real wildlife unless explicitly enabled.
"""

import logging
import threading
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from ultralytics import YOLO

from app.core.config import settings


logger = logging.getLogger(__name__)


# -----------------------------------------
# 1. Backend Configuration
# -----------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BACKEND_DIR / "weights" / "wildlife_v3_best.pt"
TOY_MODEL_PATH = BACKEND_DIR / "weights" / "toys_best.pt"

EXPECTED_WILDLIFE_CLASSES = {
    0: "elephant",
    1: "monkey",
    2: "wild_boar",
    3: "human",
    4: "dog",
    5: "goat",
    6: "cattle",
}

TOY_CONFIDENCE_THRESHOLD = 0.35
DUPLICATE_IOU_THRESHOLD = 0.50


# -----------------------------------------
# 2. Wildlife Classes
# -----------------------------------------

WILDLIFE_CLASSES = {
    "elephant",
    "monkey",
    "wild_boar",
    "cattle",
}


# -----------------------------------------
# 3. Threat Classification
# -----------------------------------------

THREAT_LEVELS = {
    "elephant": "high",
    "monkey": "medium",
    "wild_boar": "high",
    "cattle": "medium",
}


# -----------------------------------------
# 4. Ignored Classes
# -----------------------------------------

IGNORED_CLASSES = {
    "dog",
    "human",
    "person",
    "goat",
}


# -----------------------------------------
# 5. Toy Class Mapping
# -----------------------------------------

TOY_CLASS_MAP = {
    "cow": "cattle",
    "elephant": "elephant",
}


# -----------------------------------------
# 6. Detection Settings
# -----------------------------------------

# Confidence thresholds default to per-species settings in config.py when
# the caller passes None. IoU controls YOLO's non-maximum suppression.
NMS_IOU_THRESHOLD = settings.DETECTION_NMS_IOU_THRESHOLD

_inference_lock = threading.Lock()


@lru_cache(maxsize=64)
def _get_gamma_lut(gamma_key: int) -> np.ndarray:
    """Build and cache a 256-entry uint8 gamma lookup table."""
    gamma = gamma_key / 100.0
    inv_gamma = 1.0 / gamma
    return np.array(
        [((i / 255.0) ** inv_gamma) * 255.0 for i in range(256)],
        dtype=np.uint8,
    )


def _apply_clahe_bgr(frame: np.ndarray, clip_limit: float) -> np.ndarray:
    """Apply LAB L-channel CLAHE while preserving color channels."""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(
        clipLimit=clip_limit,
        tileGridSize=(8, 8),
    )
    enhanced_l = clahe.apply(l_chan)
    return cv2.cvtColor(
        cv2.merge((enhanced_l, a_chan, b_chan)),
        cv2.COLOR_LAB2BGR,
    )


def preprocess_frame(frame: np.ndarray) -> np.ndarray:
    """
    Apply refined conditional low-light enhancement without altering
    normal-light or moderately dim high-contrast frames:

    - mean_l < 50.0: adaptive gamma followed by CLAHE (clip=1.5).
    - 50.0 <= mean_l < 82.0 and std_l < 45.0: CLAHE (clip=1.5).
    - 50.0 <= mean_l < 82.0 and std_l >= 45.0: return frame unchanged.
    - mean_l >= 82.0: return frame unchanged.
    """
    if frame is None:
        raise ValueError("Input frame is empty.")

    work = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR) if frame.ndim == 2 else frame
    if not settings.DETECTION_LOW_LIGHT_PREPROCESS:
        return work

    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    mean_l = float(np.mean(gray))
    if mean_l >= settings.DETECTION_LOW_LIGHT_MEAN_THRESHOLD:
        return work

    if mean_l < settings.DETECTION_VERY_DARK_MEAN_THRESHOLD:
        gamma = min(1.8, max(1.15, 110.0 / max(mean_l, 25.0)))
        gamma_key = int(round(gamma * 100))
        brightened = cv2.LUT(work, _get_gamma_lut(gamma_key))
        return _apply_clahe_bgr(brightened, settings.DETECTION_CLAHE_CLIP_LIMIT)

    std_l = float(np.std(gray))
    if std_l < settings.DETECTION_LOW_LIGHT_STD_THRESHOLD:
        return _apply_clahe_bgr(work, settings.DETECTION_CLAHE_CLIP_LIMIT)

    return work


# -----------------------------------------
# 7. Servo Angle Calculation
# -----------------------------------------

def calculate_servo_angle(
    x_center: float,
    frame_width: int,
) -> int:
    if frame_width <= 0:
        return 90

    ratio = max(0.0, min(1.0, x_center / frame_width))
    return int(15 + ratio * 150)


# -----------------------------------------
# 8. Load Wildlife & Toy Models
# -----------------------------------------

@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Wildlife model not found: {MODEL_PATH}"
        )

    logger.info("Loading wildlife model: %s", MODEL_PATH)
    model = YOLO(str(MODEL_PATH))

    model_names = {
        int(k): str(v).strip()
        for k, v in (model.names or {}).items()
    }
    if model_names != EXPECTED_WILDLIFE_CLASSES:
        logger.warning(
            "Wildlife model class mapping %s differs from expected %s.",
            model_names,
            EXPECTED_WILDLIFE_CLASSES,
        )
    else:
        logger.info("Wildlife model classes verified: %s", model_names)

    return model


@lru_cache(maxsize=1)
def load_toy_model():
    if not TOY_MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Toy model not found: {TOY_MODEL_PATH}"
        )

    logger.info("Loading toy model: %s", TOY_MODEL_PATH)
    model = YOLO(str(TOY_MODEL_PATH))
    logger.info("Toy model classes: %s", model.names)
    return model


# -----------------------------------------
# 9. IoU Helper & Model Prediction
# -----------------------------------------

def calculate_iou(box_a: Dict[str, float], box_b: Dict[str, float]) -> float:
    x_left = max(box_a["x_min"], box_b["x_min"])
    y_top = max(box_a["y_min"], box_b["y_min"])
    x_right = min(box_a["x_max"], box_b["x_max"])
    y_bottom = min(box_a["y_max"], box_b["y_max"])

    intersection_width = max(0.0, x_right - x_left)
    intersection_height = max(0.0, y_bottom - y_top)
    intersection = intersection_width * intersection_height

    area_a = max(0.0, box_a["x_max"] - box_a["x_min"]) * max(
        0.0, box_a["y_max"] - box_a["y_min"]
    )
    area_b = max(0.0, box_b["x_max"] - box_b["x_min"]) * max(
        0.0, box_b["y_max"] - box_b["y_min"]
    )
    union = area_a + area_b - intersection

    if union <= 0:
        return 0.0

    return intersection / union


def _predict_model(
    model,
    source,
    confidence_threshold: float,
    model_source: str,
    class_mapping: Optional[Dict[str, str]] = None,
    class_thresholds: Optional[Dict[str, float]] = None,
):
    with _inference_lock:
        results = model.predict(
            source=source,
            imgsz=settings.DETECTION_IMGSZ,
            conf=confidence_threshold,
            iou=settings.DETECTION_NMS_IOU_THRESHOLD,
            agnostic_nms=settings.DETECTION_AGNOSTIC_NMS,
            augment=settings.DETECTION_AUGMENT,
            verbose=False,
        )

    detections = []

    if not results:
        return detections

    result = results[0]
    _, frame_width = result.orig_shape

    if result.boxes is None:
        return detections

    for box in result.boxes:
        class_id = int(box.cls[0].item())
        raw_class_name = str(model.names[class_id]).lower().strip()

        class_name = (
            class_mapping.get(raw_class_name, raw_class_name)
            if class_mapping
            else raw_class_name
        )

        if class_name in IGNORED_CLASSES:
            continue

        if class_name not in WILDLIFE_CLASSES:
            continue

        confidence = float(box.conf[0].item())
        if class_thresholds is not None:
            required_conf = class_thresholds.get(
                class_name,
                settings.DETECTION_CONFIDENCE_THRESHOLD,
            )
            if confidence < required_conf:
                continue

        x_min, y_min, x_max, y_max = box.xyxy[0].cpu().tolist()
        x_center = (x_min + x_max) / 2.0

        detections.append({
            "species": class_name,
            "confidence": round(confidence, 4),
            "bounding_box": {
                "x_min": round(x_min, 2),
                "y_min": round(y_min, 2),
                "x_max": round(x_max, 2),
                "y_max": round(y_max, 2),
            },
            "threat_level": THREAT_LEVELS[class_name],
            "is_wildlife": True,
            "servo_angle": calculate_servo_angle(
                x_center,
                frame_width,
            ),
            "_model_source": model_source,
        })

    return detections


def _suppress_overlapping_wildlife(
    detections: List[Dict[str, Any]],
    iou_threshold: float,
) -> List[Dict[str, Any]]:
    """
    Apply cross-class NMS across wildlife predictions only after ignored classes
    have been filtered out, keeping the highest-confidence box per overlapping region.
    """
    if len(detections) <= 1:
        return detections

    ordered = sorted(
        detections,
        key=lambda item: float(item.get("confidence", 0.0)),
        reverse=True,
    )
    kept: List[Dict[str, Any]] = []
    for candidate in ordered:
        cand_box = candidate["bounding_box"]
        if any(
            calculate_iou(cand_box, existing["bounding_box"]) >= iou_threshold
            for existing in kept
        ):
            continue
        kept.append(candidate)
    return kept


# -----------------------------------------
# 10. Combine Detection Results
# -----------------------------------------

def _combine_detections(
    source,
    confidence_threshold: float,
    include_toys: Optional[bool] = None,
    class_thresholds: Optional[Dict[str, float]] = None,
):
    """
    Run the production wildlife V3 model, and optionally merge toy model
    predictions when `include_toys` (or `settings.ENABLE_TOY_MODEL`) is enabled.
    """
    use_toys = (
        settings.ENABLE_TOY_MODEL
        if include_toys is None
        else bool(include_toys)
    )

    wildlife_model = load_model()
    wildlife_detections = _predict_model(
        model=wildlife_model,
        source=source,
        confidence_threshold=confidence_threshold,
        model_source="wildlife",
        class_thresholds=class_thresholds,
    )

    if not use_toys:
        filtered = _suppress_overlapping_wildlife(
            wildlife_detections,
            iou_threshold=settings.DETECTION_WILDLIFE_CROSS_CLASS_NMS_IOU,
        )
        for detection in filtered:
            detection.pop("_model_source", None)
        return filtered

    toy_model = load_toy_model()
    toy_detections = _predict_model(
        model=toy_model,
        source=source,
        confidence_threshold=TOY_CONFIDENCE_THRESHOLD,
        model_source="toys",
        class_mapping=TOY_CLASS_MAP,
    )

    all_detections = wildlife_detections + toy_detections
    all_detections.sort(key=lambda item: item["confidence"], reverse=True)

    final_detections = []
    for candidate in all_detections:
        duplicate_found = False
        for existing in final_detections:
            if candidate["_model_source"] == existing["_model_source"]:
                continue
            if candidate["species"] != existing["species"]:
                continue
            if (
                calculate_iou(candidate["bounding_box"], existing["bounding_box"])
                >= DUPLICATE_IOU_THRESHOLD
            ):
                duplicate_found = True
                break

        if not duplicate_found:
            final_detections.append(candidate)

    final_detections = _suppress_overlapping_wildlife(
        final_detections,
        iou_threshold=settings.DETECTION_WILDLIFE_CROSS_CLASS_NMS_IOU,
    )
    for detection in final_detections:
        detection.pop("_model_source", None)

    return final_detections


# -----------------------------------------
# 11. Validate Confidence Threshold
# -----------------------------------------

def _validate_confidence(confidence_threshold: float):
    if not 0.0 <= confidence_threshold <= 1.0:
        raise ValueError(
            "Confidence threshold must be between 0 and 1."
        )


def _resolve_thresholds(
    confidence_threshold: Optional[float],
) -> tuple[float, Optional[Dict[str, float]]]:
    if confidence_threshold is not None:
        _validate_confidence(confidence_threshold)
        return confidence_threshold, None

    class_thresholds = {
        str(k).lower().strip(): float(v)
        for k, v in settings.CLASS_CONFIDENCE_THRESHOLDS.items()
    }
    for thr in class_thresholds.values():
        _validate_confidence(thr)
    model_conf = (
        min(class_thresholds.values())
        if class_thresholds
        else settings.DETECTION_CONFIDENCE_THRESHOLD
    )
    _validate_confidence(model_conf)
    return model_conf, class_thresholds


# -----------------------------------------
# 12. Image Detection
# -----------------------------------------

def detect_wildlife(
    image_path: str,
    confidence_threshold: Optional[float] = None,
    include_toys: Optional[bool] = None,
) -> Dict[str, Any]:
    image = Path(image_path)

    if not image.is_file():
        raise FileNotFoundError(
            f"Image not found: {image_path}"
        )

    frame = cv2.imread(str(image))
    if frame is None:
        raise ValueError(
            f"Unable to decode image file: {image_path}"
        )

    conf, class_thresholds = _resolve_thresholds(confidence_threshold)

    use_toys = (
        settings.ENABLE_TOY_MODEL
        if include_toys is None
        else bool(include_toys)
    )

    started = time.perf_counter()
    processed_frame = preprocess_frame(frame)
    detections = _combine_detections(
        source=processed_frame,
        confidence_threshold=conf,
        include_toys=use_toys,
        class_thresholds=class_thresholds,
    )
    inference_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_processed": str(image),
        "detections_count": len(detections),
        "detections": detections,
        "inference_ms": inference_ms,
        "inference_engine": (
            "YOLO Wildlife V3 + Toy Model"
            if use_toys
            else "YOLO Wildlife V3"
        ),
    }


# -----------------------------------------
# 13. Mock Wildlife Detection
# -----------------------------------------

def mock_detect_wildlife(
    image_path: str,
) -> Dict[str, Any]:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_processed": image_path,
        "detections_count": 1,
        "detections": [
            {
                "species": "wild_boar",
                "confidence": 0.94,
                "bounding_box": {
                    "x_min": 120,
                    "y_min": 80,
                    "x_max": 450,
                    "y_max": 390,
                },
                "threat_level": "high",
                "is_wildlife": True,
                "servo_angle": 94,
            }
        ],
        "inference_engine": "Mock YOLO Service",
    }


# -----------------------------------------
# 14. Webcam Frame Detection
# -----------------------------------------

def detect_wildlife_frame(
    frame,
    confidence_threshold: Optional[float] = None,
    include_toys: Optional[bool] = None,
) -> Dict[str, Any]:
    if frame is None:
        raise ValueError(
            "Input webcam frame is empty."
        )

    conf, class_thresholds = _resolve_thresholds(confidence_threshold)

    use_toys = (
        settings.ENABLE_TOY_MODEL
        if include_toys is None
        else bool(include_toys)
    )

    started = time.perf_counter()
    processed_frame = preprocess_frame(frame)
    detections = _combine_detections(
        source=processed_frame,
        confidence_threshold=conf,
        include_toys=use_toys,
        class_thresholds=class_thresholds,
    )
    inference_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_processed": "live_camera_frame",
        "detections_count": len(detections),
        "detections": detections,
        "inference_ms": inference_ms,
        "inference_engine": (
            "YOLO Wildlife V3 + Toy Model"
            if use_toys
            else "YOLO Wildlife V3"
        ),
    }
