from __future__ import annotations
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.detection import Detection


class Alert(Base):
    """
    Intrusion Alert Model
    Decoupled from raw detection processing; tracks escalation, status, and deterrent actions.
    """
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_status", "status"),
        Index("ix_alerts_threat_level", "threat_level"),
        Index("ix_alerts_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    detection_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("detections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )
    threat_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        comment="Escalated severity: low, medium, high, critical"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        nullable=False,
        comment="Operational state: active, acknowledged, resolved"
    )
    deterrent_action: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        comment="Action triggered: acoustic_alarm, strobe_light, sms_broadcast, etc."
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    detection: Mapped[Detection] = relationship(
        "Detection",
        back_populates="alerts"
    )

    def __repr__(self) -> str:
        return f"<Alert(id={self.id}, detection_id={self.detection_id}, threat='{self.threat_level}', status='{self.status}')>"
