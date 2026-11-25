
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.detection import Detection
from app.models.alert import Alert
from app.services.detection_service import WILDLIFE_CLASSES


router = APIRouter()


@router.get("/overview", summary="Get Dashboard Statistics")
def get_dashboard_overview(db: Session = Depends(get_db)):

    # 1. Total detections
    total_detections = db.scalar(
        select(func.count(Detection.id))
    ) or 0

    # 2. Total wildlife detections
    wildlife_detections = db.scalar(
        select(func.count(Detection.id)).where(
            Detection.species.in_(WILDLIFE_CLASSES)
        )
    ) or 0

    # 3. Non-wildlife detections
    non_wildlife_detections = (
        total_detections - wildlife_detections
    )

    # 4. Alert counts by status
    total_alerts = db.scalar(
        select(func.count(Alert.id))
    ) or 0

    active_alerts = db.scalar(
        select(func.count(Alert.id)).where(
            Alert.status == "active"
        )
    ) or 0

    acknowledged_alerts = db.scalar(
        select(func.count(Alert.id)).where(
            Alert.status == "acknowledged"
        )
    ) or 0

    resolved_alerts = db.scalar(
        select(func.count(Alert.id)).where(
            Alert.status == "resolved"
        )
    ) or 0

    pending_alerts = db.scalar(
        select(func.count(Alert.id)).where(
            Alert.status == "pending"
        )
    ) or 0

    # 5. Threat-level distribution
    threat_rows = db.execute(
        select(
            Detection.threat_level,
            func.count(Detection.id)
        )
        .group_by(Detection.threat_level)
    ).all()

    threat_distribution = [
        {"threat_level": level, "count": count}
        for level, count in threat_rows
    ]

    # 6. Species distribution
    species_rows = db.execute(
        select(
            Detection.species,
            func.count(Detection.id)
        )
        .group_by(Detection.species)
        .order_by(func.count(Detection.id).desc())
    ).all()

    species_distribution = [
        {"species": species, "count": count}
        for species, count in species_rows
    ]

    # 7. Recent detection activity
    recent_rows = db.execute(
        select(
            Detection.id,
            Detection.species,
            Detection.confidence,
            Detection.threat_level,
            Detection.detected_at
        )
        .order_by(Detection.detected_at.desc())
        .limit(10)
    ).mappings().all()

    recent_detections = [
        dict(record) for record in recent_rows
    ]

    # 8. Return dashboard response
    return {
        "status": "success",

        "summary": {
            "total_detections": total_detections,
            "wildlife_detections": wildlife_detections,
            "non_wildlife_detections": non_wildlife_detections,
            "total_alerts": total_alerts,
            "active_alerts": active_alerts,
            "acknowledged_alerts": acknowledged_alerts,
            "pending_alerts": pending_alerts,
            "resolved_alerts": resolved_alerts
        },

        "threat_distribution": threat_distribution,

        "species_distribution": species_distribution,

        "recent_detections": recent_detections
    }
