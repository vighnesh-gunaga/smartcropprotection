"""
Farm Zones REST API Endpoints
Provides CRUD endpoints for managing agricultural field perimeter zones and boundaries.
"""
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.zone import ZoneCreate, ZoneUpdate, ZoneResponse
from app.crud.crud_zone import (
    create_zone,
    get_zone_by_id,
    list_zones,
    update_zone,
    delete_zone,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "",
    response_model=ZoneResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new farm zone",
)
@router.post(
    "/",
    response_model=ZoneResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_new_zone(
    zone_in: ZoneCreate,
    db: Session = Depends(get_db),
) -> ZoneResponse:
    """
    Create a new farm zone sector.
    """
    try:
        db_zone = create_zone(db=db, zone_in=zone_in)
        return db_zone
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Failed to create zone: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create farm zone.",
        )


@router.get(
    "",
    response_model=List[ZoneResponse],
    status_code=status.HTTP_200_OK,
    summary="List farm zones",
)
@router.get(
    "/",
    response_model=List[ZoneResponse],
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def get_zones(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of records to return"),
    db: Session = Depends(get_db),
) -> List[ZoneResponse]:
    """
    Retrieve all farm zones with pagination.
    """
    try:
        return list_zones(db=db, skip=skip, limit=limit)
    except Exception as e:
        logger.error(f"Failed to list zones: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve farm zones.",
        )


@router.get(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a farm zone by ID",
)
def get_zone(
    zone_id: int,
    db: Session = Depends(get_db),
) -> ZoneResponse:
    """
    Retrieve details of a single farm zone by primary key ID.
    """
    db_zone = get_zone_by_id(db=db, zone_id=zone_id)
    if not db_zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone with ID {zone_id} not found.",
        )
    return db_zone


@router.put(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a farm zone",
)
@router.patch(
    "/{zone_id}",
    response_model=ZoneResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
def update_existing_zone(
    zone_id: int,
    zone_in: ZoneUpdate,
    db: Session = Depends(get_db),
) -> ZoneResponse:
    """
    Update sector details, cultivated crop, or geographical boundaries for a zone.
    """
    db_zone = get_zone_by_id(db=db, zone_id=zone_id)
    if not db_zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone with ID {zone_id} not found.",
        )
    try:
        updated_zone = update_zone(db=db, zone_id=zone_id, zone_in=zone_in)
        return updated_zone
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Failed to update zone {zone_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update farm zone.",
        )


@router.delete(
    "/{zone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a farm zone",
)
def delete_existing_zone(
    zone_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """
    Delete a farm perimeter zone. Associated devices and detections will have their zone_id set to NULL.
    """
    db_zone = get_zone_by_id(db=db, zone_id=zone_id)
    if not db_zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone with ID {zone_id} not found.",
        )
    try:
        delete_zone(db=db, zone_id=zone_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as e:
        logger.error(f"Failed to delete zone {zone_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete farm zone.",
        )
