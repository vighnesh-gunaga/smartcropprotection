from __future__ import annotations
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.device import Device
    from app.models.detection import Detection


class Zone(Base):
    """
    Farm Perimeter Zone Model
    Represents defined agricultural field boundaries and crop vulnerability sectors.
    """
    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    crop_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    boundaries: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Relationships
    devices: Mapped[List[Device]] = relationship(
        "Device",
        back_populates="zone"
    )
    detections: Mapped[List[Detection]] = relationship(
        "Detection",
        back_populates="zone"
    )

    def __repr__(self) -> str:
        return f"<Zone(id={self.id}, name='{self.name}', crop_type='{self.crop_type}')>"
