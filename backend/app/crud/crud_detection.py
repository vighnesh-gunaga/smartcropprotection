"""
Detection CRUD Operations
Handles saving and querying YOLO wildlife detection inferences with filtering and pagination.
"""
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.detection import Detection
from app.models.alert import Alert
from app.schemas.detection import DetectionCreate, DetectionFilter


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Normalizes a datetime to UTC.
    - If naive (tzinfo is None), explicitly interprets timestamp as UTC.
    - If timezone-aware, converts to UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def save_detection(db: Session, detection_in: DetectionCreate) -> Detection:
    """
    Save a new wildlife detection event.
    Accepts arbitrary wildlife classes detected by YOLO without enum restrictions.
    Ensures timestamp is consistently stored in UTC.
    """
    detected_at = ensure_utc(detection_in.detected_at) or datetime.now(timezone.utc)

    db_detection = Detection(
        species=detection_in.species,
        confidence=detection_in.confidence,
        bounding_box=detection_in.bounding_box,
        image_path=detection_in.image_path,
        threat_level=detection_in.threat_level,
        device_id=detection_in.device_id,
        zone_id=detection_in.zone_id,
        detected_at=detected_at,
    )

    try:
        db.add(db_detection)
        db.commit()
        db.refresh(db_detection)
        return db_detection
    except IntegrityError as e:
        db.rollback()
        raise ValueError(f"Constraint error saving detection: {e.orig}")
    except Exception:
        db.rollback()
        raise


def get_detection_by_id(db: Session, detection_id: int) -> Optional[Detection]:
    """Retrieve a single detection by ID."""
    stmt = select(Detection).where(Detection.id == detection_id)
    return db.scalars(stmt).first()


def list_detections(
    db: Session,
    filters: Optional[DetectionFilter] = None,
    skip: int = 0,
    limit: int = 50
) -> List[Detection]:
    """
    List detections supporting filters by species, zone, device, threat level, and date range.
    Ordered by detected_at descending.
    """
    stmt = select(Detection)

    if filters:
        if filters.species:
            stmt = stmt.where(Detection.species.ilike(f"%{filters.species}%"))
        if filters.zone_id is not None:
            stmt = stmt.where(Detection.zone_id == filters.zone_id)
        if filters.device_id is not None:
            stmt = stmt.where(Detection.device_id == filters.device_id)
        if filters.threat_level:
            stmt = stmt.where(Detection.threat_level == filters.threat_level)
        if filters.start_date is not None:
            stmt = stmt.where(Detection.detected_at >= ensure_utc(filters.start_date))
        if filters.end_date is not None:
            stmt = stmt.where(Detection.detected_at <= ensure_utc(filters.end_date))
        
        # Use pagination from filters if specified
        skip = filters.skip
        limit = filters.limit

    stmt = stmt.order_by(Detection.detected_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def count_detections(db: Session, filters: Optional[DetectionFilter] = None) -> int:
    """Return total count of detections matching the filter criteria."""
    stmt = select(func.count(Detection.id))

    if filters:
        if filters.species:
            stmt = stmt.where(Detection.species.ilike(f"%{filters.species}%"))
        if filters.zone_id is not None:
            stmt = stmt.where(Detection.zone_id == filters.zone_id)
        if filters.device_id is not None:
            stmt = stmt.where(Detection.device_id == filters.device_id)
        if filters.threat_level:
            stmt = stmt.where(Detection.threat_level == filters.threat_level)
        if filters.start_date is not None:
            stmt = stmt.where(Detection.detected_at >= ensure_utc(filters.start_date))
        if filters.end_date is not None:
            stmt = stmt.where(Detection.detected_at <= ensure_utc(filters.end_date))

    return db.scalar(stmt) or 0


def delete_detection(db: Session, detection_id: int) -> bool:
    """
    Delete a detection record (primarily for automated testing or cleanup).
    Raises ValueError if historical alerts are associated with this detection.
    """
    db_detection = get_detection_by_id(db, detection_id)
    if not db_detection:
        return False

    # Guard historical intrusion alerts
    alert_count = db.scalar(
        select(func.count(Alert.id)).where(Alert.detection_id == detection_id)
    )
    if alert_count and alert_count > 0:
        raise ValueError(
            f"Cannot delete detection ID {detection_id}: "
            f"There are {alert_count} associated alert(s). Historical alert records must be preserved."
        )

    try:
        db.delete(db_detection)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
