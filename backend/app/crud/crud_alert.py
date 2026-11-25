"""
Alert CRUD Operations
Handles alert creation, status escalation, acknowledgment, resolution, and deterrent tracking.
"""
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.alert import Alert
from app.schemas.alert import AlertCreate, AlertUpdate


def create_alert(db: Session, alert_in: AlertCreate) -> Alert:
    """
    Create a new intrusion alert associated with a detection event.
    """
    db_alert = Alert(
        detection_id=alert_in.detection_id,
        threat_level=alert_in.threat_level,
        status=alert_in.status,
        deterrent_action=alert_in.deterrent_action,
    )

    try:
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        return db_alert
    except IntegrityError as e:
        db.rollback()
        raise ValueError(f"Constraint error creating alert (check detection_id): {e.orig}")
    except Exception:
        db.rollback()
        raise


def get_alert_by_id(db: Session, alert_id: int) -> Optional[Alert]:
    """Retrieve an alert by ID."""
    stmt = select(Alert).where(Alert.id == alert_id)
    return db.scalars(stmt).first()


def list_alerts(
    db: Session,
    status: Optional[str] = None,
    threat_level: Optional[str] = None,
    detection_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 50
) -> List[Alert]:
    """List alerts with optional status or threat level filtering."""
    stmt = select(Alert)
    if status is not None:
        stmt = stmt.where(Alert.status == status)
    if threat_level is not None:
        stmt = stmt.where(Alert.threat_level == threat_level)
    if detection_id is not None:
        stmt = stmt.where(Alert.detection_id == detection_id)

    stmt = stmt.order_by(Alert.created_at.desc()).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


VALID_ALERT_TRANSITIONS = {
    "pending": {"pending", "active", "acknowledged", "resolved"},
    "active": {"pending", "active", "acknowledged", "resolved"},
    "acknowledged": {"acknowledged", "resolved"},
    "resolved": {"resolved"},
}


def validate_alert_transition(current_status: str, new_status: str) -> None:
    """
    Enforces unidirectional alert lifecycle:
    pending/active -> acknowledged -> resolved.
    Prevents reopening resolved alerts or reverting acknowledged alerts.
    """
    allowed = VALID_ALERT_TRANSITIONS.get(current_status, {current_status})
    if new_status not in allowed:
        raise ValueError(
            f"Invalid alert state transition: Cannot change alert from '{current_status}' to '{new_status}'. "
            f"Resolved alerts cannot be reopened."
        )


def acknowledge_alert(
    db: Session,
    alert_id: int,
    deterrent_action: Optional[str] = None
) -> Optional[Alert]:
    """
    Acknowledge an active or pending alert, confirming farmer or system awareness.
    Optionally records initial deterrent action dispatched while preserving history.
    Raises ValueError if transition is invalid (e.g. from 'resolved').
    """
    db_alert = get_alert_by_id(db, alert_id)
    if not db_alert:
        return None

    validate_alert_transition(db_alert.status, "acknowledged")

    db_alert.status = "acknowledged"
    if deterrent_action:
        if db_alert.deterrent_action:
            db_alert.deterrent_action = f"{db_alert.deterrent_action}; {deterrent_action}"
        else:
            db_alert.deterrent_action = deterrent_action

    try:
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        return db_alert
    except Exception:
        db.rollback()
        raise


def resolve_alert(
    db: Session,
    alert_id: int,
    deterrent_action: Optional[str] = None
) -> Optional[Alert]:
    """
    Mark an alert as resolved and record timestamp and final deterrent action.
    Preserves deterrent action history and original resolved_at timestamp.
    Raises ValueError if transition is invalid.
    """
    db_alert = get_alert_by_id(db, alert_id)
    if not db_alert:
        return None

    validate_alert_transition(db_alert.status, "resolved")

    db_alert.status = "resolved"
    if not db_alert.resolved_at:
        db_alert.resolved_at = datetime.now(timezone.utc)

    if deterrent_action:
        if db_alert.deterrent_action:
            db_alert.deterrent_action = f"{db_alert.deterrent_action}; {deterrent_action}"
        else:
            db_alert.deterrent_action = deterrent_action

    try:
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        return db_alert
    except Exception:
        db.rollback()
        raise


def update_deterrent_action(
    db: Session,
    alert_id: int,
    action: str
) -> Optional[Alert]:
    """Update or append to the deterrent action log for an alert."""
    db_alert = get_alert_by_id(db, alert_id)
    if not db_alert:
        return None

    db_alert.deterrent_action = action
    try:
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        return db_alert
    except Exception:
        db.rollback()
        raise


def delete_alert(db: Session, alert_id: int) -> bool:
    """Delete an alert record (primarily for automated test cleanup)."""
    db_alert = get_alert_by_id(db, alert_id)
    if not db_alert:
        return False

    try:
        db.delete(db_alert)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
