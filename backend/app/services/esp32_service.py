
"""
ESP32 HTTP client for Smart Crop Protection.
"""

import httpx
from fastapi import HTTPException

from app.core.config import settings


def _base_url() -> str:
    return settings.ESP32_BASE_URL.rstrip("/")


async def _get(path: str, params: dict | None = None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                f"{_base_url()}{path}",
                params=params
            )
            response.raise_for_status()
            return response.json()

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"ESP32 returned HTTP {exc.response.status_code}."
        ) from exc

    except (httpx.RequestError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail=f"ESP32 is unreachable or returned invalid JSON: {exc}"
        ) from exc


async def get_esp32_status() -> dict:
    """Read ESP32 device status."""
    return await _get("/status")


async def trigger_esp32(angle: int, harmful: bool) -> dict:
    """Activate ESP32 using the firmware's angle/harmful parameters."""

    if not 15 <= int(angle) <= 165:
        raise HTTPException(
            status_code=400,
            detail="Servo angle must be between 15 and 165."
        )

    return await _get(
        "/activate",
        params={
            "angle": int(angle),
            "harmful": str(bool(harmful)).lower()
        }
    )


async def activate_esp32(threat: str, angle: int = 90) -> dict:
    """Activate deterrent for medium or high threats."""

    if threat not in {"medium", "high"}:
        raise HTTPException(
            status_code=400,
            detail="Threat must be medium or high."
        )

    return await trigger_esp32(
        angle=angle,
        harmful=True
    )


async def stop_esp32() -> dict:
    """Stop the ESP32 deterrent using its dedicated stop endpoint."""
    return await _get("/stop")
