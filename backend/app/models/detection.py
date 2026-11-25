from __future__ import annotations
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.zone import Zone
    from app.models.device import Device
    from app.models.alert import Alert


class Detection(Base):
    """
    Wildlife Detection Event Model
    Records inferences produced by the YOLO detection pipeline from field cameras.
    """
    __tablename__ = "detections"
    __table_args__ = (
        CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="chk_detection_confidence"
        ),
        Index("ix_detections_species", "species"),
        Index("ix_detections_detected_at", "detected_at"),
        Index("ix_detections_zone_id", "zone_id"),
        Index("ix_detections_device_id", "device_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    species: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Detected animal class from YOLO inference without restrictive enums"
    )
    confidence: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Detection confidence score between 0.0 and 1.0"
    )
    bounding_box: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        comment="JSON object containing bounding box coordinates (e.g. x_min, y_min, x_max, y_max)"
    )
    image_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="Local path or cloud URL of the analyzed frame snapshot"
    )
    threat_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="low",
        comment="Intrusion risk classification: low, medium, high"
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    device_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("devices.id", ondelete="SET NULL"),
        nullable=True
    )
    zone_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True
    )

    # Relationships
    device: Mapped[Optional[Device]] = relationship(
        "Device",
        back_populates="detections"
    )
    zone: Mapped[Optional[Zone]] = relationship(
        "Zone",
        back_populates="detections"
    )
    alerts: Mapped[List[Alert]] = relationship(
        "Alert",
        back_populates="detection"
    )

    def __repr__(self) -> str:
        return (
            f"<Detection(id={self.id}, species='{self.species}', "
            f"confidence={self.confidence:.2f}, threat='{self.threat_level}')>"
        )
