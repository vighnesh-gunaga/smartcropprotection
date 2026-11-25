from __future__ import annotations
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class ZoneBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Name of the farm zone/sector")
    description: Optional[str] = Field(None, description="Optional description of the area")
    crop_type: Optional[str] = Field(None, max_length=100, description="Cultivated crop in this sector")
    boundaries: Optional[Dict[str, Any]] = Field(None, description="GeoJSON or polygon coordinates")


class ZoneCreate(ZoneBase):
    pass


class ZoneUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    crop_type: Optional[str] = Field(None, max_length=100)
    boundaries: Optional[Dict[str, Any]] = None


class ZoneResponse(ZoneBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
