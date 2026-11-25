"""
Device CRUD Operations
Handles database transactions for ESP32 nodes, cameras, deterrents, and hardware telemetry.
"""
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceUpdate, DeviceTelemetryUpdate


def register_device(db: Session, device_in: DeviceCreate) -> Device:
    """
    Register a new hardware device.
    Raises ValueError if a device with the same device_code already exists.
    """
    # Proactive duplicate check
    existing = get_device_by_code(db, device_in.device_code)
    if existing:
        raise ValueError(f"Device with code '{device_in.device_code}' is already registered.")

    db_device = Device(
        device_code=device_in.device_code,
        device_type=device_in.device_type,
        ip_address=device_in.ip_address,
        status=device_in.status,
        battery_level=device_in.battery_level,
        wifi_signal=device_in.wifi_signal,
        zone_id=device_in.zone_id,
        last_seen=datetime.now(timezone.utc),
    )

    try:
        db.add(db_device)
        db.commit()
        db.refresh(db_device)
        return db_device
    except IntegrityError as e:
        db.rollback()
        raise ValueError(f"Database constraint error while registering device: {e.orig}")
    except Exception:
        db.rollback()
        raise


def get_device_by_id(db: Session, device_id: int) -> Optional[Device]:
    """Retrieve a device by primary key ID."""
    stmt = select(Device).where(Device.id == device_id)
    return db.scalars(stmt).first()


def get_device_by_code(db: Session, device_code: str) -> Optional[Device]:
    """Retrieve a device by its unique hardware device code."""
    stmt = select(Device).where(Device.device_code == device_code)
    return db.scalars(stmt).first()


def list_devices(
    db: Session,
    zone_id: Optional[int] = None,
    status: Optional[str] = None,
    device_type: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
) -> List[Device]:
    """List devices with optional filtering by zone, status, or type."""
    stmt = select(Device)
    if zone_id is not None:
        stmt = stmt.where(Device.zone_id == zone_id)
    if status is not None:
        stmt = stmt.where(Device.status == status)
    if device_type is not None:
        stmt = stmt.where(Device.device_type == device_type)

    stmt = stmt.order_by(Device.id.asc()).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def update_device(db: Session, device_id: int, device_in: DeviceUpdate) -> Optional[Device]:
    """Update general device configuration."""
    db_device = get_device_by_id(db, device_id)
    if not db_device:
        return None

    update_data = device_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_device, field, value)

    try:
        db.add(db_device)
        db.commit()
        db.refresh(db_device)
        return db_device
    except IntegrityError as e:
        db.rollback()
        raise ValueError(f"Constraint violation updating device: {e.orig}")
    except Exception:
        db.rollback()
        raise


def update_heartbeat(
    db: Session,
    device_id: int,
    telemetry: DeviceTelemetryUpdate
) -> Optional[Device]:
    """
    Update telemetry and heartbeat timestamp from an ESP32 or camera node.
    Automatically refreshes last_seen to current UTC timestamp.
    """
    db_device = get_device_by_id(db, device_id)
    if not db_device:
        return None

    db_device.last_seen = datetime.now(timezone.utc)
    if telemetry.status is not None:
        db_device.status = telemetry.status
    if telemetry.battery_level is not None:
        db_device.battery_level = telemetry.battery_level
    if telemetry.wifi_signal is not None:
        db_device.wifi_signal = telemetry.wifi_signal
    if telemetry.ip_address is not None:
        db_device.ip_address = telemetry.ip_address

    try:
        db.add(db_device)
        db.commit()
        db.refresh(db_device)
        return db_device
    except IntegrityError as e:
        db.rollback()
        raise ValueError(f"Telemetry constraint violation: {e.orig}")
    except Exception:
        db.rollback()
        raise


def delete_device(db: Session, device_id: int) -> bool:
    """Delete a device by ID."""
    db_device = get_device_by_id(db, device_id)
    if not db_device:
        return False

    try:
        db.delete(db_device)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
