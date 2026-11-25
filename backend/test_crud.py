"""
Automated Integration and Unit Tests for Phase 2, Step 3 CRUD Operations
Configured to execute strictly and exclusively against 'smart_crop_protection_test'.
Uses an isolated transaction rollback strategy to guarantee zero residual data.
"""
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from pydantic import ValidationError

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.db.database import DATABASE_URL
from app.schemas.zone import ZoneCreate, ZoneUpdate
from app.schemas.device import DeviceCreate, DeviceUpdate, DeviceTelemetryUpdate
from app.schemas.detection import DetectionCreate, DetectionFilter
from app.schemas.alert import AlertCreate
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

# Dedicated Test Database Configuration
EXPECTED_TEST_DB = "smart_crop_protection_test"
TEST_DATABASE_URL = DATABASE_URL.set(database=EXPECTED_TEST_DB)
test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)


class BaseTransactionalTestCase(unittest.TestCase):
    """
    Sets up a dedicated connection and transaction bound strictly to 'smart_crop_protection_test'.
    Refuses execution if the connected database is not the dedicated test database.
    Rolls back transactions on tearDown to guarantee pristine isolation.
    """
    @classmethod
    def setUpClass(cls):
        # Guard: Assert connected database is strictly smart_crop_protection_test
        with test_engine.connect() as conn:
            current_db = conn.execute(text("SELECT current_database();")).scalar()
            if current_db != EXPECTED_TEST_DB:
                raise RuntimeError(
                    f"CRITICAL SAFETY VIOLATION: Test suite attempted to run against '{current_db}'! "
                    f"Tests must strictly run against '{EXPECTED_TEST_DB}'. Aborting immediately."
                )

    def setUp(self):
        self.connection = test_engine.connect()
        self.transaction = self.connection.begin()
        current_db = self.connection.execute(text("SELECT current_database();")).scalar()
        if current_db != EXPECTED_TEST_DB:
            self.transaction.rollback()
            self.connection.close()
            raise RuntimeError(
                f"SAFETY BLOCK: Connection target is '{current_db}', not '{EXPECTED_TEST_DB}'."
            )
        self.db = Session(bind=self.connection)

    def tearDown(self):
        try:
            self.db.close()
        finally:
            try:
                if self.transaction.is_active:
                    self.transaction.rollback()
            except Exception:
                pass
            finally:
                self.connection.close()


class TestDatabaseSafety(BaseTransactionalTestCase):
    """1. Test Database Safety & Isolation Verification"""
    def test_strict_test_database_connection(self):
        result = self.connection.execute(text("SELECT current_database();")).scalar()
        self.assertEqual(
            result,
            EXPECTED_TEST_DB,
            f"Expected connection to '{EXPECTED_TEST_DB}', got '{result}'"
        )


class TestZoneCRUD(BaseTransactionalTestCase):
    def test_create_and_retrieve_zone(self):
        zone_in = ZoneCreate(
            name="Test Sector Alpha",
            description="Perimeter testing area",
            crop_type="Sweet Corn",
            boundaries={"type": "Polygon", "coords": [[12.9, 77.5], [12.91, 77.51]]}
        )
        zone = create_zone(self.db, zone_in)
        self.assertIsNotNone(zone.id)
        self.assertEqual(zone.name, "Test Sector Alpha")
        self.assertEqual(zone.crop_type, "Sweet Corn")

        # Retrieve by ID
        fetched = get_zone_by_id(self.db, zone.id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.name, "Test Sector Alpha")

        # Retrieve by Name
        by_name = get_zone_by_name(self.db, "Test Sector Alpha")
        self.assertIsNotNone(by_name)
        self.assertEqual(by_name.id, zone.id)

    def test_update_and_delete_zone(self):
        zone_in = ZoneCreate(name="Sector To Delete", crop_type="Wheat")
        zone = create_zone(self.db, zone_in)
        
        # Update
        updated = update_zone(self.db, zone.id, ZoneUpdate(crop_type="Barley"))
        self.assertEqual(updated.crop_type, "Barley")

        # Delete
        success = delete_zone(self.db, zone.id)
        self.assertTrue(success)
        self.assertIsNone(get_zone_by_id(self.db, zone.id))

    def test_zone_deletion_preserves_devices(self):
        """2. Deleting a zone must NOT delete registered devices; zone_id becomes NULL."""
        zone = create_zone(self.db, ZoneCreate(name="Zone Device Preservation"))
        device = register_device(self.db, DeviceCreate(
            device_code="PRESERVE-DEV-01",
            device_type="camera_node",
            zone_id=zone.id
        ))

        # Delete the zone
        deleted = delete_zone(self.db, zone.id)
        self.assertTrue(deleted)
        self.assertIsNone(get_zone_by_id(self.db, zone.id))

        # Verify device still exists and zone_id is NULL
        persisted_dev = get_device_by_id(self.db, device.id)
        self.assertIsNotNone(persisted_dev)
        self.assertIsNone(persisted_dev.zone_id)
        self.assertEqual(persisted_dev.device_code, "PRESERVE-DEV-01")


class TestDeviceCRUD(BaseTransactionalTestCase):
    def test_register_and_retrieve_device(self):
        zone = create_zone(self.db, ZoneCreate(name="Zone Device Test"))
        device_in = DeviceCreate(
            device_code="ESP32-CAM-NODE-01",
            device_type="camera_node",
            ip_address="192.168.1.150",
            status="online",
            battery_level=94.5,
            wifi_signal=-62,
            zone_id=zone.id
        )
        device = register_device(self.db, device_in)
        self.assertIsNotNone(device.id)
        self.assertEqual(device.device_code, "ESP32-CAM-NODE-01")
        self.assertEqual(device.battery_level, 94.5)
        self.assertIsNotNone(device.last_seen)

        # Retrieve by Code
        fetched = get_device_by_code(self.db, "ESP32-CAM-NODE-01")
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.id, device.id)

    def test_duplicate_device_code_rejected(self):
        dev1 = DeviceCreate(device_code="DUP-TEST-001", device_type="esp32")
        register_device(self.db, dev1)

        dev2 = DeviceCreate(device_code="DUP-TEST-001", device_type="esp32")
        with self.assertRaises(ValueError) as ctx:
            register_device(self.db, dev2)
        self.assertIn("already registered", str(ctx.exception))

    def test_update_heartbeat_telemetry(self):
        device = register_device(self.db, DeviceCreate(device_code="BEAT-NODE-01", device_type="esp32"))
        telemetry = DeviceTelemetryUpdate(
            status="online",
            battery_level=88.2,
            wifi_signal=-55,
            ip_address="10.0.0.45"
        )
        updated = update_heartbeat(self.db, device.id, telemetry)
        self.assertIsNotNone(updated)
        self.assertEqual(updated.battery_level, 88.2)
        self.assertEqual(updated.wifi_signal, -55)
        self.assertEqual(updated.ip_address, "10.0.0.45")


class TestDetectionCRUD(BaseTransactionalTestCase):
    def test_save_and_filter_detections(self):
        zone = create_zone(self.db, ZoneCreate(name="Zone Wildlife"))
        device = register_device(self.db, DeviceCreate(device_code="CAM-WILD-01", device_type="camera_node", zone_id=zone.id))

        det1 = save_detection(self.db, DetectionCreate(
            species="wild_boar",
            confidence=0.93,
            threat_level="high",
            bounding_box={"x_min": 100, "y_min": 150, "x_max": 400, "y_max": 350},
            device_id=device.id,
            zone_id=zone.id
        ))
        self.assertIsNotNone(det1.id)

        det2 = save_detection(self.db, DetectionCreate(
            species="elephant",
            confidence=0.98,
            threat_level="high",
            device_id=device.id,
            zone_id=zone.id
        ))

        # Filter by species
        boars = list_detections(self.db, filters=DetectionFilter(species="boar"))
        self.assertEqual(len(boars), 1)
        self.assertEqual(boars[0].species, "wild_boar")

        # Filter by zone & count
        all_in_zone = list_detections(self.db, filters=DetectionFilter(zone_id=zone.id))
        self.assertEqual(len(all_in_zone), 2)
        total = count_detections(self.db, filters=DetectionFilter(zone_id=zone.id))
        self.assertEqual(total, 2)

    def test_detection_with_associated_alerts_cannot_be_deleted(self):
        """3. Detection with associated alerts must be protected from hard deletion."""
        detection = save_detection(self.db, DetectionCreate(species="wild_boar", confidence=0.95))
        create_alert(self.db, AlertCreate(detection_id=detection.id, threat_level="high", status="active"))

        # Attempting deletion must raise ValueError
        with self.assertRaises(ValueError) as ctx:
            delete_detection(self.db, detection.id)
        self.assertIn("Historical alert records must be preserved", str(ctx.exception))

        # Verify detection still exists
        self.assertIsNotNone(get_detection_by_id(self.db, detection.id))

    def test_detection_without_alerts_can_be_deleted(self):
        """4. Detection without alerts can be safely deleted."""
        detection = save_detection(self.db, DetectionCreate(species="bird", confidence=0.75))
        deleted = delete_detection(self.db, detection.id)
        self.assertTrue(deleted)
        self.assertIsNone(get_detection_by_id(self.db, detection.id))


class TestAlertCRUD(BaseTransactionalTestCase):
    def test_create_escalate_and_resolve_alert(self):
        detection = save_detection(self.db, DetectionCreate(species="tiger", confidence=0.99, threat_level="high"))

        # 1. Create Alert
        alert = create_alert(self.db, AlertCreate(
            detection_id=detection.id,
            threat_level="critical",
            status="active"
        ))
        self.assertEqual(alert.status, "active")

        # 2. Acknowledge Alert
        acked = acknowledge_alert(self.db, alert.id, deterrent_action="automated_strobe_activated")
        self.assertEqual(acked.status, "acknowledged")
        self.assertEqual(acked.deterrent_action, "automated_strobe_activated")

        # 3. Resolve Alert
        resolved = resolve_alert(self.db, alert.id, deterrent_action="predator_left_field")
        self.assertEqual(resolved.status, "resolved")
        self.assertIsNotNone(resolved.resolved_at)
        self.assertIn("automated_strobe_activated", resolved.deterrent_action)
        self.assertIn("predator_left_field", resolved.deterrent_action)

    def test_resolved_alert_cannot_be_reopened(self):
        """7. Resolved alerts cannot be transitioned back to acknowledged or pending."""
        detection = save_detection(self.db, DetectionCreate(species="boar", confidence=0.9))
        alert = create_alert(self.db, AlertCreate(detection_id=detection.id, status="active"))
        resolve_alert(self.db, alert.id)

        # Attempt to acknowledge already resolved alert
        with self.assertRaises(ValueError) as ctx:
            acknowledge_alert(self.db, alert.id)
        self.assertIn("Resolved alerts cannot be reopened", str(ctx.exception))


class TestValidationAndEdgeCases(BaseTransactionalTestCase):
    def test_date_range_validation(self):
        """5. Invalid start_date > end_date combinations are rejected."""
        t1 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 6, 1, 8, 0, tzinfo=timezone.utc)

        # start_date later than end_date -> ValidationError
        with self.assertRaises(ValidationError) as ctx:
            DetectionFilter(start_date=t1, end_date=t2)
        self.assertIn("must not be later than end_date", str(ctx.exception))

        # Valid range -> succeeds
        valid_filter = DetectionFilter(start_date=t2, end_date=t1)
        self.assertIsNotNone(valid_filter)

    def test_utc_datetime_normalization(self):
        """6. UTC normalization handles naive and aware timestamps."""
        # Naive datetime is interpreted as UTC
        naive_dt = datetime(2026, 4, 15, 12, 0)
        det_in = DetectionCreate(species="deer", confidence=0.85, detected_at=naive_dt)
        self.assertEqual(det_in.detected_at.tzinfo, timezone.utc)

        # Offset aware datetime is normalized to UTC
        offset_tz = timezone(timedelta(hours=5, minutes=30))
        aware_dt = datetime(2026, 4, 15, 17, 30, tzinfo=offset_tz)
        filter_in = DetectionFilter(start_date=aware_dt)
        self.assertEqual(filter_in.start_date.tzinfo, timezone.utc)
        self.assertEqual(filter_in.start_date.hour, 12)  # 17:30 - 5:30 = 12:00 UTC

    def test_negative_and_nonexistent_lookups(self):
        """8. Negative and non-existent ID lookups behave gracefully."""
        self.assertIsNone(get_zone_by_id(self.db, -1))
        self.assertIsNone(get_device_by_id(self.db, 999999))
        self.assertIsNone(get_detection_by_id(self.db, 999999))
        self.assertIsNone(get_alert_by_id(self.db, 999999))
        self.assertFalse(delete_zone(self.db, 999999))
        self.assertFalse(delete_device(self.db, 999999))
        self.assertFalse(delete_detection(self.db, 999999))
        self.assertFalse(delete_alert(self.db, 999999))

    def test_invalid_foreign_key_references_rejected(self):
        """9. Invalid foreign-key references are rejected."""
        # Device referencing non-existent zone
        with self.assertRaises(ValueError):
            register_device(self.db, DeviceCreate(device_code="FK-DEV-ERR", device_type="esp32", zone_id=999999))

        # Alert referencing non-existent detection
        with self.assertRaises(ValueError):
            create_alert(self.db, AlertCreate(detection_id=999999, threat_level="high"))

    def test_schema_validations(self):
        # Confidence bounds
        with self.assertRaises(ValidationError):
            DetectionCreate(species="deer", confidence=1.45)
        with self.assertRaises(ValidationError):
            DetectionCreate(species="deer", confidence=-0.1)

        # Battery bounds
        with self.assertRaises(ValidationError):
            DeviceCreate(device_code="VAL-01", device_type="esp32", battery_level=120.0)
        with self.assertRaises(ValidationError):
            DeviceCreate(device_code="VAL-02", device_type="esp32", battery_level=-5.0)

        # Zone name min_length
        with self.assertRaises(ValidationError):
            ZoneCreate(name="")


if __name__ == "__main__":
    unittest.main()
