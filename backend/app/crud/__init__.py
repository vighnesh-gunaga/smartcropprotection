"""
CRUD Package
Exports transaction-safe database query functions for Zones, Devices, Detections, and Alerts.
"""
from app.crud.crud_zone import (
    create_zone,
    get_zone_by_id,
    get_zone_by_name,
    list_zones,
    update_zone,
    delete_zone,
)
from app.crud.crud_device import (
    register_device,
    get_device_by_id,
    get_device_by_code,
    list_devices,
    update_device,
    update_heartbeat,
    delete_device,
)
from app.crud.crud_detection import (
    save_detection,
    get_detection_by_id,
    list_detections,
    count_detections,
    delete_detection,
)
from app.crud.crud_alert import (
    create_alert,
    get_alert_by_id,
    list_alerts,
    acknowledge_alert,
    resolve_alert,
    update_deterrent_action,
    delete_alert,
)

__all__ = [
    # Zone
    "create_zone",
    "get_zone_by_id",
    "get_zone_by_name",
    "list_zones",
    "update_zone",
    "delete_zone",
    # Device
    "register_device",
    "get_device_by_id",
    "get_device_by_code",
    "list_devices",
    "update_device",
    "update_heartbeat",
    "delete_device",
    # Detection
    "save_detection",
    "get_detection_by_id",
    "list_detections",
    "count_detections",
    "delete_detection",
    # Alert
    "create_alert",
    "get_alert_by_id",
    "list_alerts",
    "acknowledge_alert",
    "resolve_alert",
    "update_deterrent_action",
    "delete_alert",
]
