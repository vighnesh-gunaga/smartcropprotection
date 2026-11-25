
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DetectionBase(BaseModel):
    """Common fields for wildlife detection records."""

    species: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Detected object class from YOLO"
    )

    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="YOLO confidence score"
    )

    bounding_box: Optional[Dict[str, Any]] = Field(
        None,
        description="Bounding box coordinates"
    )

    image_path: Optional[str] = Field(
        None,
        max_length=500,
        description="Path or URL of the analyzed image"
    )

    threat_level: str = Field(
        default="low",
        max_length=20,
        description="Threat level: low, medium, or high"
    )

    device_id: Optional[int] = None

    zone_id: Optional[int] = None


class DetectionCreate(DetectionBase):
    """Schema for creating a detection record."""

    detected_at: Optional[datetime] = None

    @field_validator("detected_at")
    @classmethod
    def normalize_detected_at(
        cls,
        value: Optional[datetime]
    ) -> Optional[datetime]:

        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)


class DetectionUpdate(BaseModel):
    """Schema for updating an existing detection."""

    species: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100
    )

    confidence: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0
    )

    bounding_box: Optional[Dict[str, Any]] = None

    image_path: Optional[str] = Field(
        None,
        max_length=500
    )

    threat_level: Optional[str] = Field(
        None,
        max_length=20
    )

    device_id: Optional[int] = None

    zone_id: Optional[int] = None

    detected_at: Optional[datetime] = None

    model_config = ConfigDict(extra="forbid")


class DetectionFilter(BaseModel):
    """Schema for filtering and paginating detection records."""

    species: Optional[str] = None

    zone_id: Optional[int] = None

    device_id: Optional[int] = None

    threat_level: Optional[str] = None

    start_date: Optional[datetime] = None

    end_date: Optional[datetime] = None

    skip: int = Field(default=0, ge=0)

    limit: int = Field(default=50, ge=1, le=500)


class DetectionResponse(DetectionBase):
    """Schema returned when reading detection records."""

    id: int

    detected_at: datetime

    model_config = ConfigDict(from_attributes=True)
