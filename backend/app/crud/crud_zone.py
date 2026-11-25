"""
Zone CRUD Operations
Handles database transactions for farm perimeter areas and boundary mapping.
"""
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.zone import Zone
from app.schemas.zone import ZoneCreate, ZoneUpdate


def create_zone(db: Session, zone_in: ZoneCreate) -> Zone:
    """Create a new farm zone sector."""
    db_zone = Zone(
        name=zone_in.name,
        description=zone_in.description,
        crop_type=zone_in.crop_type,
        boundaries=zone_in.boundaries,
    )
    try:
        db.add(db_zone)
        db.commit()
        db.refresh(db_zone)
        return db_zone
    except Exception:
        db.rollback()
        raise


def get_zone_by_id(db: Session, zone_id: int) -> Optional[Zone]:
    """Retrieve a single zone by its primary key ID."""
    stmt = select(Zone).where(Zone.id == zone_id)
    return db.scalars(stmt).first()


def get_zone_by_name(db: Session, name: str) -> Optional[Zone]:
    """Retrieve a single zone by its name."""
    stmt = select(Zone).where(Zone.name == name)
    return db.scalars(stmt).first()


def list_zones(db: Session, skip: int = 0, limit: int = 100) -> List[Zone]:
    """List all farm zones with pagination."""
    stmt = select(Zone).order_by(Zone.id.asc()).offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


def update_zone(db: Session, zone_id: int, zone_in: ZoneUpdate) -> Optional[Zone]:
    """Update an existing zone."""
    db_zone = get_zone_by_id(db, zone_id)
    if not db_zone:
        return None

    update_data = zone_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_zone, field, value)

    try:
        db.add(db_zone)
        db.commit()
        db.refresh(db_zone)
        return db_zone
    except Exception:
        db.rollback()
        raise


def delete_zone(db: Session, zone_id: int) -> bool:
    """Delete a zone by its ID."""
    db_zone = get_zone_by_id(db, zone_id)
    if not db_zone:
        return False

    try:
        db.delete(db_zone)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
