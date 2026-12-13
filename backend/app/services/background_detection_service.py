import asyncio
from collections import deque
from datetime import datetime, timezone
import logging
from pathlib import Path
import threading
import time
from typing import Callable, Optional

import cv2

from app.core.config import settings
from app.crud.crud_alert import create_alert
from app.crud.crud_detection import save_detection
from app.db.database import SessionLocal
from app.schemas.alert import AlertCreate
from app.schemas.detection import DetectionCreate
from app.services.detection_cooldown import should_save_detection
from app.services.detection_service import detect_wildlife_frame, load_model


logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
DETECTION_SNAPSHOT_DIR = BACKEND_DIR / "captures" / "detections"


def annotate_detections(frame, detections):
    """Draw YOLO wildlife detection boxes and labels on a frame copy."""
    if frame is None:
        return None

    annotated = frame.copy()
    height, width = annotated.shape[:2]

    colors = {
        "high": (0, 0, 255),
        "medium": (0, 165, 255),
        "low": (0, 200, 0),
    }

    for detection in detections:
        box = detection.get("bounding_box", {})
        if not box:
            continue

        x1 = max(0, min(width - 1, int(box.get("x_min", 0))))
        y1 = max(0, min(height - 1, int(box.get("y_min", 0))))
        x2 = max(0, min(width - 1, int(box.get("x_max", 0))))
        y2 = max(0, min(height - 1, int(box.get("y_max", 0))))

        threat = detection.get("threat_level", "low")
        color = colors.get(threat, (255, 255, 255))

        species = detection.get("species", "unknown").replace("_", " ").upper()
        confidence = float(detection.get("confidence", 0)) * 100
        label = f"{species} {confidence:.1f}% | {threat.upper()}"

        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

        (text_width, text_height), baseline = cv2.getTextSize(
            label,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            2,
        )

        label_y = max(y1, text_height + 10)
        box_right = min(width - 1, x1 + text_width + 8)

        cv2.rectangle(
            annotated,
            (x1, max(0, label_y - text_height - 8)),
            (box_right, min(height - 1, label_y + baseline - 4)),
            color,
            -1,
        )

        cv2.putText(
            annotated,
            label,
            (min(width - 1, x1 + 4), max(text_height, label_y - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2,
        )

    return annotated


class BackgroundDetectionService:
    def __init__(
        self,
        camera_service,
        interval_seconds: Optional[float] = None,
        session_factory: Callable = SessionLocal,
        snapshot_dir: Optional[Path] = None,
    ):
        self.camera_service = camera_service
        self.interval_seconds = (
            settings.DETECTION_INTERVAL_SECONDS
            if interval_seconds is None
            else float(interval_seconds)
        )
        self._session_factory = session_factory
        self._snapshot_dir = snapshot_dir or DETECTION_SNAPSHOT_DIR

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self._running = False
        self._status = "stopped"
        self._error: Optional[str] = None
        self._frames_processed = 0
        self._detections_saved = 0
        self._alerts_generated = 0
        self._last_frame_id = 0
        self._last_detection_time: Optional[str] = None
        self._last_detected_species: Optional[str] = None
        self._last_detection_confidence: Optional[float] = None
        self._last_detection_threat_level: Optional[str] = None
        self._last_inference_ms: Optional[float] = None
        self._inference_times_ms: deque[float] = deque(maxlen=30)
        self._latest_detections: list[dict] = []
        self._detections_version = 0

    def start(self):
        if self._thread and self._thread.is_alive():
            return self.get_status()

        self._stop_event.clear()
        with self._lock:
            self._error = None
            self._status = "initializing"
            self._last_frame_id = 0

        self._thread = threading.Thread(
            target=self._detection_loop,
            name="Background-YOLO-Thread",
            daemon=True,
        )
        self._thread.start()

        logger.info("Background YOLO detection worker started.")
        return self.get_status()

    def _clear_latest_detections(self):
        with self._lock:
            if self._latest_detections:
                self._latest_detections = []
                self._detections_version += 1

    def _detection_loop(self):
        with self._lock:
            self._running = True
            self._status = "waiting_for_camera"

        try:
            load_model()
        except Exception as exc:
            logger.exception("Failed to preload YOLO wildlife model: %s", exc)
            with self._lock:
                self._error = str(exc)
                self._status = "error"
                self._running = False
            return

        try:
            while not self._stop_event.is_set():
                frame, frame_id, _ = self.camera_service.get_latest_frame_with_meta()

                if frame is None:
                    self._clear_latest_detections()
                    with self._lock:
                        self._status = "waiting_for_camera"
                    self._stop_event.wait(0.25)
                    continue

                with self._lock:
                    already_processed = frame_id == self._last_frame_id

                if already_processed:
                    self._stop_event.wait(min(0.2, self.interval_seconds))
                    continue

                try:
                    result = detect_wildlife_frame(frame)
                    detections = result.get("detections", [])
                    timestamp = result.get("timestamp")
                    inference_ms = result.get("inference_ms")

                    with self._lock:
                        self._last_frame_id = frame_id
                        self._frames_processed += 1
                        self._error = None
                        if inference_ms is not None:
                            self._last_inference_ms = float(inference_ms)
                            self._inference_times_ms.append(float(inference_ms))

                        self._latest_detections = [
                            {
                                **item,
                                "bounding_box": dict(
                                    item.get("bounding_box") or {}
                                ),
                            }
                            for item in detections
                        ]
                        self._detections_version += 1

                        if detections:
                            self._status = "detecting"
                            primary = max(
                                detections,
                                key=lambda item: float(item.get("confidence", 0.0)),
                            )
                            self._last_detected_species = primary.get("species")
                            self._last_detection_confidence = primary.get(
                                "confidence"
                            )
                            self._last_detection_threat_level = primary.get(
                                "threat_level"
                            )
                            self._last_detection_time = timestamp
                        else:
                            self._status = "idle"

                    if detections:
                        self._save_detections(
                            detections=detections,
                            frame=frame,
                            timestamp=timestamp,
                        )

                except Exception as exc:
                    logger.exception(
                        "Background YOLO processing failed: %s",
                        exc,
                    )
                    with self._lock:
                        self._error = str(exc)
                        self._status = "error"

                self._stop_event.wait(self.interval_seconds)

        except Exception as exc:
            logger.exception("Background detection worker stopped unexpectedly.")
            with self._lock:
                self._error = str(exc)
                self._status = "error"

        finally:
            self._clear_latest_detections()
            with self._lock:
                self._running = False
                if self._status != "error":
                    self._status = "stopped"

            logger.info("Background YOLO detection worker stopped.")

    def _save_snapshot(self, frame, detections, species: str) -> Optional[str]:
        if frame is None:
            return None

        try:
            self._snapshot_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")[:-3]
            safe_species = "".join(
                ch if ch.isalnum() or ch in ("_", "-") else "_"
                for ch in species.lower()
            )
            filename = f"det_{stamp}_{safe_species}.jpg"
            filepath = self._snapshot_dir / filename
            annotated = annotate_detections(frame, detections)
            if annotated is not None and cv2.imwrite(str(filepath), annotated):
                return f"captures/detections/{filename}"
        except Exception:
            logger.warning(
                "Unable to save detection snapshot for %s.",
                species,
                exc_info=True,
            )
        return None

    def _save_detections(self, detections, frame=None, timestamp: Optional[str] = None):
        saved_wildlife = []
        db = self._session_factory()

        try:
            for detection in detections:
                species = detection["species"]

                if not should_save_detection(
                    species,
                    cooldown_seconds=settings.DETECTION_COOLDOWN_SECONDS,
                ):
                    continue

                snapshot_path = self._save_snapshot(frame, detections, species)

                detection_data = DetectionCreate(
                    species=species,
                    confidence=detection["confidence"],
                    bounding_box=detection["bounding_box"],
                    image_path=snapshot_path,
                    threat_level=detection["threat_level"],
                )

                saved_detection = save_detection(
                    db=db,
                    detection_in=detection_data,
                )

                if detection.get("is_wildlife"):
                    alert_data = AlertCreate(
                        detection_id=saved_detection.id,
                        threat_level=detection["threat_level"],
                        status="active",
                        deterrent_action=None,
                    )

                    create_alert(
                        db=db,
                        alert_in=alert_data,
                    )

                    saved_wildlife.append(detection)

                    with self._lock:
                        self._alerts_generated += 1

                with self._lock:
                    self._detections_saved += 1
                    if timestamp:
                        self._last_detection_time = timestamp

            if saved_wildlife and settings.ESP32_AUTO_ACTIVATE:
                threat_rank = {
                    "high": 2,
                    "medium": 1,
                    "low": 0,
                }

                selected = max(
                    saved_wildlife,
                    key=lambda item: threat_rank.get(
                        item.get("threat_level", "low"),
                        0,
                    ),
                )

                from app.services.esp32_service import trigger_esp32

                try:
                    asyncio.run(
                        trigger_esp32(
                            angle=selected.get("servo_angle", 90),
                            harmful=True,
                        )
                    )
                except Exception:
                    logger.exception(
                        "Background ESP32 activation failed."
                    )

        except Exception:
            db.rollback()
            raise

        finally:
            db.close()

    def get_latest_detections(self):
        detections, _ = self.get_latest_detections_with_version()
        return detections

    def get_latest_detections_with_version(self):
        with self._lock:
            copied = [
                {
                    **item,
                    "bounding_box": dict(item.get("bounding_box") or {}),
                }
                for item in self._latest_detections
            ]
            return copied, self._detections_version

    def get_status(self):
        with self._lock:
            avg_ms = (
                round(
                    sum(self._inference_times_ms) / len(self._inference_times_ms),
                    2,
                )
                if self._inference_times_ms
                else None
            )
            inference_fps = (
                round(1000.0 / avg_ms, 2)
                if avg_ms and avg_ms > 0
                else None
            )
            active_detections = [
                {
                    "species": item.get("species"),
                    "confidence": item.get("confidence"),
                    "threat_level": item.get("threat_level"),
                }
                for item in self._latest_detections
            ]

            return {
                "running": self._running,
                "status": self._status,
                "model_name": "YOLO Wildlife V3 (wildlife_v3_best.pt)",
                "interval_seconds": self.interval_seconds,
                "frames_processed": self._frames_processed,
                "detections_saved": self._detections_saved,
                "alerts_generated": self._alerts_generated,
                "active_detections_count": len(active_detections),
                "active_detections": active_detections,
                "last_detected_species": self._last_detected_species,
                "last_detection_confidence": self._last_detection_confidence,
                "last_detection_threat_level": self._last_detection_threat_level,
                "last_detection_time": self._last_detection_time,
                "last_inference_ms": self._last_inference_ms,
                "avg_inference_ms": avg_ms,
                "inference_fps": inference_fps,
                "error": self._error,
            }

    def stop(self):
        self._stop_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=10)
            if not self._thread.is_alive():
                self._thread = None

        return self.get_status()
