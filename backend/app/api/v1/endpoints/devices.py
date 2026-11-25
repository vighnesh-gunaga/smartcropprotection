"""
IoT and ESP32 Devices REST API Endpoints
Provides CRUD, telemetry ingestion, and heartbeat monitoring for field edge devices.
"""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.device import (
    DeviceCreate,
    DeviceUpdate,
    DeviceTelemetryUpdate,
    DeviceResponse,
)
from app.crud.crud_device import (
    register_device,
    get_device_by_id,
    list_devices,
    update_device,
    update_heartbeat,
    delete_device,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new hardware device",
)
@router.post(
    "/",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def register_new_device(
    device_in: DeviceCreate,
    db: Session = Depends(get_db),
) -> DeviceResponse:
    """
    Register a new edge device (camera node, ESP32, acoustic deterrent, strobe light).
    """
    try:
        db_device = register_device(db=db, device_in=device_in)
        return db_device
    except ValueError as e:
        err_msg = str(e)
        if "already registered" in err_msg or "duplicate" in err_msg.lower() or "unique" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=err_msg,
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=err_msg,
        )
    except Exception as e:
        logger.error(f"Failed to register device: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register device.",
        )


@router.get(
    "",
    response_model=List[DeviceResponse],
    status_code=status.HTTP_200_OK,
    summary="List devices",
)
@router.get(
    "/",
    response_model=List[DeviceResponse],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_devices(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of records to return"),
    zone_id: Optional[int] = Query(None, description="Filter by zone ID"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by operational status"),
    device_type: Optional[str] = Query(None, description="Filter by device hardware type"),
    db: Session = Depends(get_db),
) -> List[DeviceResponse]:
    """
    Retrieve registered hardware devices with pagination and optional filtering.
    """
    try:
        return list_devices(
            db=db,
            zone_id=zone_id,
            status=status_filter,
            device_type=device_type,
            skip=skip,
            limit=limit,
        )
    except Exception as e:
        logger.error(f"Failed to list devices: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve devices.",
        )


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a device by ID",
)
def get_device(
    device_id: int,
    db: Session = Depends(get_db),
) -> DeviceResponse:
    """
    Retrieve details and telemetry for a single device by its primary key ID.
    """
    db_device = get_device_by_id(db=db, device_id=device_id)
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device with ID {device_id} not found.",
        )
    return db_device


@router.put(
    "/{device_id}",
    response_model=DeviceResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a device",
)
@router.patch(
    "/{device_id}",
    response_model=DeviceResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_existing_device(
    device_id: int,
    device_in: DeviceUpdate,
    db: Session = Depends(get_db),
) -> DeviceResponse:
    """
    Update hardware device configuration, status, or assigned zone.
    """
    db_device = get_device_by_id(db=db, device_id=device_id)
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device with ID {device_id} not found.",
        )
    try:
        updated_device = update_device(db=db, device_id=device_id, device_in=device_in)
        return updated_device
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Failed to update device {device_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update device.",
        )


@router.patch(
    "/{device_id}/telemetry",
    response_model=DeviceResponse,
    status_code=status.HTTP_200_OK,
    summary="Update device telemetry",
)
def update_device_telemetry(
    device_id: int,
    telemetry_in: DeviceTelemetryUpdate,
    db: Session = Depends(get_db),
) -> DeviceResponse:
    """
    Update telemetry parameters (battery level, Wi-Fi signal, IP address) and refresh last_seen.
    """
    db_device = get_device_by_id(db=db, device_id=device_id)
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device with ID {device_id} not found.",
        )
    try:
        updated = update_heartbeat(db=db, device_id=device_id, telemetry=telemetry_in)
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Failed to update telemetry for device {device_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update device telemetry.",
        )


@router.post(
    "/{device_id}/heartbeat",
    response_model=DeviceResponse,
    status_code=status.HTTP_200_OK,
    summary="Record device heartbeat ping",
)
def record_device_heartbeat(
    device_id: int,
    telemetry_in: Optional[DeviceTelemetryUpdate] = None,
    db: Session = Depends(get_db),
) -> DeviceResponse:
    """
    Record an automated keepalive heartbeat ping from an ESP32 or camera node.
    Refreshes last_seen to current UTC and optionally updates telemetry metrics.
    """
    db_device = get_device_by_id(db=db, device_id=device_id)
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device with ID {device_id} not found.",
        )
    if telemetry_in is None:
        telemetry_in = DeviceTelemetryUpdate(status="online")

    try:
        updated = update_heartbeat(db=db, device_id=device_id, telemetry=telemetry_in)
        return updated
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Failed to record heartbeat for device {device_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process heartbeat.",
        )


@router.delete(
    "/{device_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a device",
)
def delete_existing_device(
    device_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """
    Delete a hardware device by primary key ID.
    """
    db_device = get_device_by_id(db=db, device_id=device_id)
    if not db_device:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device with ID {device_id} not found.",
        )
    try:
        delete_device(db=db, device_id=device_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as e:
        logger.error(f"Failed to delete device {device_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete device.",
        )
