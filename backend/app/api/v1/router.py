
from fastapi import APIRouter
from app.api.v1.endpoints import (
    health,
    detections,
    alerts,
    devices,
    zones,
    dashboard,
    auth,
    esp32,
    live,
)

api_router = APIRouter()

# Health check
api_router.include_router(health.router, tags=["Health"])

# Authentication
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])

# Wildlife Detection
api_router.include_router(detections.router, prefix="/detections", tags=["Detections"])

# Alerts & Deterrents
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])

# Dashboard Statistics
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])

# IoT & ESP32 Devices
api_router.include_router(devices.router, prefix="/devices", tags=["Devices"])

# Farm Zones Management
api_router.include_router(zones.router, prefix="/zones", tags=["Zones"])


# ESP32 Hardware Control
api_router.include_router(esp32.router)

# Live Camera Streaming
api_router.include_router(live.router, prefix="/live", tags=["Live Monitoring"])
