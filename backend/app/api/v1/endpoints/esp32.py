from fastapi import APIRouter, Query

from app.services.esp32_service import (
    activate_esp32,
    get_esp32_status,
    stop_esp32,
)

router = APIRouter(prefix="/esp32", tags=["ESP32"])


@router.get("/status", summary="Get ESP32 status")
async def esp32_status():
    return await get_esp32_status()


@router.post("/activate", summary="Activate ESP32 deterrent")
async def esp32_activate(
    threat: str = Query(..., pattern="^(high|medium)$"),
):
    return await activate_esp32(threat)


@router.post("/stop", summary="Stop ESP32 deterrent")
async def esp32_stop():
    return await stop_esp32()
