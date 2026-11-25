from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class AlertBase(BaseModel):
    detection_id: int = Field(..., description="Foreign key referencing detections.id")
    threat_level: str = Field("medium", max_length=20, description="Severity: low, medium, high, critical")
    status: str = Field("active", max_length=20, description="Operational state: active, acknowledged, resolved")
    deterrent_action: Optional[str] = Field(None, max_length=255, description="Deterrent action dispatched (e.g. acoustic buzzer, strobe light)")


class AlertCreate(AlertBase):
    pass


class AlertUpdate(BaseModel):
    threat_level: Optional[str] = Field(None, max_length=20)
    status: Optional[str] = Field(None, max_length=20)
    deterrent_action: Optional[str] = Field(None, max_length=255)
    resolved_at: Optional[datetime] = None


class AlertAcknowledge(BaseModel):
    deterrent_action: Optional[str] = Field(None, max_length=255, description="Optional deterrent command to queue upon acknowledgment")


class AlertResolve(BaseModel):
    deterrent_action: Optional[str] = Field(None, max_length=255, description="Final deterrent action taken")


class AlertResponse(AlertBase):
    id: int
    created_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
