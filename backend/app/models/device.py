from __future__ import annotations
from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.zone import Zone
    from app.models.detection import Detection


class Device(Base):
    """
    IoT Hardware Device Model
    Represents deployed ESP32 nodes, cameras, acoustic buzzers, and strobe deterrents.
    """
    __tablename__ = "devices"
    __table_args__ = (
        CheckConstraint(
            "battery_level >= 0.0 AND battery_level <= 100.0",
            name="chk_device_battery_level"
        ),
        Index("ix_devices_status", "status"),
        Index("ix_devices_zone_id", "zone_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_code: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
        comment="Unique hardware serial/MAC or ESP32 node identifier"
    )
    device_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Hardware role: camera_node, esp32, acoustic_deterrent, strobe_light"
    )
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        default="offline",
        nullable=False,
        comment="Operational state: online, offline, maintenance"
    )
    battery_level: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Battery percentage (0.0 to 100.0)"
    )
    wifi_signal: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Signal strength indicator in dBm or percentage"
    )
    last_seen: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    zone_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    zone: Mapped[Optional[Zone]] = relationship(
        "Zone",
        back_populates="devices"
    )
    detections: Mapped[List[Detection]] = relationship(
        "Detection",
        back_populates="device"
    )

    def __repr__(self) -> str:
        return f"<Device(id={self.id}, code='{self.device_code}', type='{self.device_type}', status='{self.status}')>"
