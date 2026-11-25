from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class DeviceBase(BaseModel):
    device_code: str = Field(..., min_length=1, max_length=50, description="Unique hardware serial/MAC or ESP32 node identifier")
    device_type: str = Field(..., min_length=1, max_length=50, description="Device role: camera_node, esp32, acoustic_deterrent, strobe_light")
    ip_address: Optional[str] = Field(None, max_length=45, description="Device IP address")
    status: str = Field("offline", max_length=20, description="Operational state: online, offline, maintenance")
    battery_level: Optional[float] = Field(None, ge=0.0, le=100.0, description="Battery percentage (0.0 to 100.0)")
    wifi_signal: Optional[int] = Field(None, description="Signal strength indicator in dBm or percentage")
    zone_id: Optional[int] = Field(None, description="Optional foreign key referencing zones.id")


class DeviceCreate(DeviceBase):
    pass


class DeviceUpdate(BaseModel):
    device_type: Optional[str] = Field(None, max_length=50)
    ip_address: Optional[str] = Field(None, max_length=45)
    status: Optional[str] = Field(None, max_length=20)
    battery_level: Optional[float] = Field(None, ge=0.0, le=100.0)
    wifi_signal: Optional[int] = None
    zone_id: Optional[int] = None


class DeviceTelemetryUpdate(BaseModel):
    status: Optional[str] = Field("online", max_length=20)
    battery_level: Optional[float] = Field(None, ge=0.0, le=100.0)
    wifi_signal: Optional[int] = None
    ip_address: Optional[str] = Field(None, max_length=45)


class DeviceResponse(DeviceBase):
    id: int
    last_seen: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
