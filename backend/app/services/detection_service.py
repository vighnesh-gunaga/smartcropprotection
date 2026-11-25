
"""
Wildlife Detection Service.

Supports both mock detection and real YOLO inference.
"""

from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
from typing import Dict, Any

from ultralytics import YOLO


# Backend root directory
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Trained YOLO model location
MODEL_PATH = BACKEND_DIR / "weights" / "wildlife_v3_best.pt"

# Wildlife classes
WILDLIFE_CLASSES = {
    "elephant",
    "monkey",
    "wild_boar"
}

# Threat classification
THREAT_LEVELS = {
    "elephant": "high",
    "monkey": "medium",
    "wild_boar": "high"
}


@lru_cache(maxsize=1)
def load_model():
    """
    Load the YOLO model once and reuse it.
    """

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"YOLO model not found: {MODEL_PATH}"
        )

    print(f"Loading YOLO model from: {MODEL_PATH}")

    model = YOLO(str(MODEL_PATH))

    print("YOLO model loaded successfully.")

    return model


def detect_wildlife(
    image_path: str,
    confidence_threshold: float = 0.60
) -> Dict[str, Any]:
    """
    Perform real wildlife detection on an image.
    """

    image = Path(image_path)

    if not image.is_file():
        raise FileNotFoundError(
            f"Image not found: {image_path}"
        )

    if not 0.0 <= confidence_threshold <= 1.0:
        raise ValueError(
            "Confidence threshold must be between 0 and 1."
        )

    # Load the trained model
    model = load_model()

    # Run YOLO inference
    results = model.predict(
        source=str(image),
        conf=confidence_threshold,
        verbose=False
    )

    detections = []

    # Get prediction result
    result = results[0]

    if result.boxes is not None:

        for box in result.boxes:

            # Predicted class ID
            class_id = int(box.cls[0].item())

            # Predicted class name
            class_name = model.names[class_id]

            # Confidence score
            confidence = float(box.conf[0].item())

            # Bounding box coordinates
            x_min, y_min, x_max, y_max = (
                box.xyxy[0].cpu().tolist()
            )

            # Check whether the detected object is wildlife
            is_wildlife = class_name in WILDLIFE_CLASSES

            # Assign threat level
            threat_level = (
                THREAT_LEVELS.get(class_name, "low")
                if is_wildlife
                else "low"
            )

            detections.append({
                "species": class_name,
                "confidence": round(confidence, 4),
                "bounding_box": {
                    "x_min": round(x_min, 2),
                    "y_min": round(y_min, 2),
                    "x_max": round(x_max, 2),
                    "y_max": round(y_max, 2)
                },
                "threat_level": threat_level,
                "is_wildlife": is_wildlife
            })

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_processed": str(image),
        "detections_count": len(detections),
        "detections": detections,
        "inference_engine": "YOLO Wildlife V3"
    }


def mock_detect_wildlife(image_path: str) -> Dict[str, Any]:
    """
    Retain the original mock detection for backward compatibility.
    """

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "image_processed": image_path,
        "detections_count": 1,
        "detections": [
            {
                "class_name": "wild_boar",
                "confidence": 0.94,
                "box": {
                    "x_min": 120,
                    "y_min": 80,
                    "x_max": 450,
                    "y_max": 390
                },
                "threat_level": "high"
            }
        ],
        "inference_engine": "Mock YOLO Service"
    }
