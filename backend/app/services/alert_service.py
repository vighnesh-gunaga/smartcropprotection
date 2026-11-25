"""
Alert Generation and Notification Service.
Kept intentionally decoupled from raw detection processing.
Responsible for alert severity classification, deterrent triggers, and notifications.
"""
from typing import List, Dict, Any


def get_active_alerts() -> List[Dict[str, Any]]:
    """
    Returns currently active intrusion alerts.
    """
    return [
        {
            "id": "alert-mock-001",
            "level": "warning",
            "message": "System running in initialization mode. No critical intrusions.",
            "status": "nominal"
        }
    ]


def trigger_deterrent(alert_id: str, action: str) -> Dict[str, Any]:
    """
    Placeholder for triggering deterrent actions (e.g. strobe lights, acoustic buzzer via ESP32).
    """
    return {
        "alert_id": alert_id,
        "action_executed": action,
        "status": "command_queued"
    }
