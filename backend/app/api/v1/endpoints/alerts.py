
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.alert import (
    AlertResponse,
    AlertAcknowledge,
    AlertResolve,
)
from app.crud.crud_alert import (
    list_alerts as get_saved_alerts,
    get_alert_by_id,
    acknowledge_alert as acknowledge_alert_crud,
    resolve_alert as resolve_alert_crud,
)


router = APIRouter()


@router.get("/", summary="List and filter alerts")
def list_alerts(
    status: Optional[str] = Query(None),
    threat_level: Optional[str] = Query(None),
    detection_id: Optional[int] = Query(None, ge=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Retrieve saved alerts with optional filters."""

    alerts = get_saved_alerts(
        db=db,
        status=status,
        threat_level=threat_level,
        detection_id=detection_id,
        skip=skip,
        limit=limit,
    )

    return {
        "total_returned": len(alerts),
        "skip": skip,
        "limit": limit,
        "alerts": [
            AlertResponse.model_validate(alert).model_dump()
            for alert in alerts
        ],
    }


@router.get("/{alert_id}", summary="Get alert by ID")
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve one alert using its database ID."""

    alert = get_alert_by_id(
        db=db,
        alert_id=alert_id,
    )

    if alert is None:
        raise HTTPException(
            status_code=404,
            detail="Alert not found.",
        )

    return AlertResponse.model_validate(alert)


@router.patch(
    "/{alert_id}/acknowledge",
    summary="Acknowledge an alert",
)
def acknowledge_alert(
    alert_id: int,
    payload: AlertAcknowledge,
    db: Session = Depends(get_db),
):
    """Mark an active or pending alert as acknowledged."""

    try:
        alert = acknowledge_alert_crud(
            db=db,
            alert_id=alert_id,
            deterrent_action=payload.deterrent_action,
        )

        if alert is None:
            raise HTTPException(
                status_code=404,
                detail="Alert not found.",
            )

        return {
            "message": "Alert acknowledged successfully.",
            "alert": AlertResponse.model_validate(alert),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        )


@router.patch(
    "/{alert_id}/resolve",
    summary="Resolve an alert",
)
def resolve_alert(
    alert_id: int,
    payload: AlertResolve,
    db: Session = Depends(get_db),
):
    """Mark an alert as resolved."""

    try:
        alert = resolve_alert_crud(
            db=db,
            alert_id=alert_id,
            deterrent_action=payload.deterrent_action,
        )

        if alert is None:
            raise HTTPException(
                status_code=404,
                detail="Alert not found.",
            )

        return {
            "message": "Alert resolved successfully.",
            "alert": AlertResponse.model_validate(alert),
        }

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        )
