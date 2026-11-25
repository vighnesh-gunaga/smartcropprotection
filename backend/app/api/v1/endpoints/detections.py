
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime
from typing import Optional
from threading import Lock
from time import monotonic

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends,
    Query,
)
from sqlalchemy.orm import Session

from app.db.database import get_db

from app.services.detection_service import (
    detect_wildlife,
    mock_detect_wildlife,
)

from app.schemas.detection import (
    DetectionCreate,
    DetectionFilter,
    DetectionResponse,
)

from app.schemas.alert import (
    AlertCreate,
    AlertResponse,
)

from app.crud.crud_detection import (
    save_detection,
    list_detections as get_saved_detections,
    count_detections,
)

from app.crud.crud_alert import create_alert


logger = logging.getLogger(__name__)

router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
# Prevent repeated webcam records for the same species.
WEBCAM_COOLDOWN_SECONDS = 5

_webcam_last_saved = {}
_webcam_cooldown_lock = Lock()


@router.get("/", summary="List and filter detection history")
def list_detections(
    species: Optional[str] = Query(None),
    threat_level: Optional[str] = Query(None),
    device_id: Optional[int] = Query(None, ge=1),
    zone_id: Optional[int] = Query(None, ge=1),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Retrieve detection history with optional filters."""

    filters = DetectionFilter(
        species=species,
        threat_level=threat_level,
        device_id=device_id,
        zone_id=zone_id,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )

    detections = get_saved_detections(
        db=db,
        filters=filters,
    )

    total_count = count_detections(
        db=db,
        filters=filters,
    )

    return {
        "total_count": total_count,
        "total_returned": len(detections),
        "skip": skip,
        "limit": limit,
        "detections": detections,
    }


@router.post("/mock-test", summary="Test Mock YOLO Detection Service")
def test_mock_detection():
    """Test the mock detection service."""

    return {
        "status": "success",
        "result": mock_detect_wildlife("sample_field_image.jpg"),
    }


@router.post("/upload", summary="Upload Image for Wildlife Detection")
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload an image, detect objects, save detections, and generate alerts."""

    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are supported.",
        )

    image_bytes = await file.read(MAX_FILE_SIZE + 1)

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded image is empty.",
        )

    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Image size must not exceed 10 MB.",
        )

    is_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
    is_png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    if not (is_jpeg or is_png):
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is not a valid JPG or PNG image.",
        )

    temp_path = None

    try:
        # Step 1: Create a temporary image file.
        with NamedTemporaryFile(
            suffix=extension,
            delete=False,
        ) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)

        # Step 2: Run YOLO wildlife detection.
        result = detect_wildlife(str(temp_path))

        saved_records = []
        generated_alerts = []

        # Step 3: Save detections and generate wildlife alerts.
        for detection in result["detections"]:

            detection_data = DetectionCreate(
                species=detection["species"],
                confidence=detection["confidence"],
                bounding_box=detection["bounding_box"],
                image_path=None,
                threat_level=detection["threat_level"],
            )

            saved_detection = save_detection(
                db=db,
                detection_in=detection_data,
            )

            saved_records.append(saved_detection)

            # Generate an alert only for wildlife classes.
            if detection["is_wildlife"]:

                alert_data = AlertCreate(
                    detection_id=saved_detection.id,
                    threat_level=detection["threat_level"],
                    status="active",
                    deterrent_action=None,
                )

                saved_alert = create_alert(
                    db=db,
                    alert_in=alert_data,
                )

                generated_alerts.append(saved_alert)

        # Step 4: Return the final response after processing all detections.
        return {
            "status": "success",
            "filename": file.filename,
            "detections_saved": len(saved_records),
            "alerts_generated": len(generated_alerts),
            "result": result,

            "saved_detections": [
                DetectionResponse.model_validate(record).model_dump()
                for record in saved_records
            ],

            "generated_alerts": [
                AlertResponse.model_validate(alert).model_dump()
                for alert in generated_alerts
            ],
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()

        logger.error(
            "Image detection or database saving failed: %s",
            error,
            exc_info=True,
        )

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing or saving detections.",
        )

    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

        await file.close()


@router.post("/webcam-frame", summary="Detect Wildlife in Webcam Frame")
async def detect_webcam_frame(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Detect objects in webcam frames, save records, and generate wildlife alerts."""

    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, JPEG and PNG images are supported.",
        )

    image_bytes = await file.read(MAX_FILE_SIZE + 1)

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded webcam frame is empty.",
        )

    if len(image_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Webcam frame must not exceed 10 MB.",
        )

    is_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
    is_png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    if not (is_jpeg or is_png):
        raise HTTPException(
            status_code=400,
            detail="Invalid webcam image format.",
        )

    temp_path = None

    try:
        with NamedTemporaryFile(
            suffix=extension,
            delete=False,
        ) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)

        # Step 1: Run YOLO detection.
        result = detect_wildlife(str(temp_path))

        saved_records = []
        generated_alerts = []

        # Step 2: Save detections with a per-species cooldown.
        for detection in result["detections"]:

            species = detection["species"]
            species_key = species.strip().lower()
            current_time = monotonic()

            with _webcam_cooldown_lock:

                last_saved = _webcam_last_saved.get(species_key)

                if (
                    last_saved is not None
                    and current_time - last_saved < WEBCAM_COOLDOWN_SECONDS
                ):
                    continue

                # Reserve this species' cooldown.
                _webcam_last_saved[species_key] = current_time

            detection_data = DetectionCreate(
                species=species,
                confidence=detection["confidence"],
                bounding_box=detection["bounding_box"],
                image_path=None,
                threat_level=detection["threat_level"],
            )

            saved_detection = save_detection(
                db=db,
                detection_in=detection_data,
            )

            saved_records.append(saved_detection)

            # Step 3: Generate alerts only for wildlife.
            if detection["is_wildlife"]:

                alert_data = AlertCreate(
                    detection_id=saved_detection.id,
                    threat_level=detection["threat_level"],
                    status="active",
                    deterrent_action=None,
                )

                saved_alert = create_alert(
                    db=db,
                    alert_in=alert_data,
                )

                generated_alerts.append(saved_alert)

        # Step 4: Return detection and database information.
        return {
            "status": "success",
            "source": "webcam",
            "detections_saved": len(saved_records),
            "alerts_generated": len(generated_alerts),
            "result": result,

            "saved_detections": [
                DetectionResponse.model_validate(record).model_dump()
                for record in saved_records
            ],

            "generated_alerts": [
                AlertResponse.model_validate(alert).model_dump()
                for alert in generated_alerts
            ],
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()

        logger.error(
            "Webcam frame detection or database saving failed: %s",
            error,
            exc_info=True,
        )

        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing or saving the webcam frame.",
        )

    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

        await file.close()
