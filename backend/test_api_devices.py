"""
FastAPI Integration Tests for Devices API Endpoints
Guaranteed execution against 'smart_crop_protection_test' only.
Uses isolated transactions, savepoints, and dependency overrides.
"""
import sys
import unittest
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

# Ensure backend root is on sys.path
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.main import app
from app.db.database import DATABASE_URL, get_db
from app.core.config import settings

EXPECTED_TEST_DB = "smart_crop_protection_test"
TEST_DATABASE_URL = DATABASE_URL.set(database=EXPECTED_TEST_DB)
test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)


class BaseDeviceApiTestCase(unittest.TestCase):
    """
    Base test case for Devices API integration tests.
    Guarantees strict isolation on smart_crop_protection_test using savepoints and transaction rollback.
    """
    @classmethod
    def setUpClass(cls):
        with test_engine.connect() as conn:
            current_db = conn.execute(text("SELECT current_database();")).scalar()
            if current_db != EXPECTED_TEST_DB:
                raise RuntimeError(
                    f"CRITICAL SAFETY VIOLATION: Attempted to run API tests against '{current_db}'! "
                    f"Must strictly target '{EXPECTED_TEST_DB}'. Aborting."
                )

    def setUp(self):
        self.connection = test_engine.connect()
        self.transaction = self.connection.begin()

        current_db = self.connection.execute(text("SELECT current_database();")).scalar()
        if current_db != EXPECTED_TEST_DB:
            self.transaction.rollback()
            self.connection.close()
            raise RuntimeError(f"SAFETY BLOCK: Target database is '{current_db}'")

        # Session using savepoints so route commits do not commit the outer transaction
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")

        def _override_get_db():
            try:
                yield self.db
            finally:
                pass

        app.dependency_overrides[get_db] = _override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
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


class TestDevicesApi(BaseDeviceApiTestCase):
    """Integration test suite for /api/v1/devices endpoints."""

    def test_1_register_device_success(self):
        payload = {
            "device_code": "ESP32-NODE-101",
            "device_type": "camera_node",
            "ip_address": "192.168.1.101",
            "status": "online",
            "battery_level": 92.5,
            "wifi_signal": -65,
        }
        res = self.client.post("/api/v1/devices/", json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertIn("id", data)
        self.assertEqual(data["device_code"], payload["device_code"])
        self.assertEqual(data["device_type"], payload["device_type"])
        self.assertEqual(data["ip_address"], payload["ip_address"])
        self.assertEqual(data["status"], payload["status"])
        self.assertEqual(data["battery_level"], payload["battery_level"])
        self.assertEqual(data["wifi_signal"], payload["wifi_signal"])
        self.assertIsNotNone(data.get("last_seen"))
        self.assertIsNotNone(data.get("created_at"))

    def test_2_duplicate_device_code_rejection(self):
        payload = {
            "device_code": "ESP32-DUP-01",
            "device_type": "esp32",
        }
        # First registration -> 201
        res1 = self.client.post("/api/v1/devices/", json=payload)
        self.assertEqual(res1.status_code, 201)

        # Second registration with identical code -> 409 Conflict
        res2 = self.client.post("/api/v1/devices/", json=payload)
        self.assertEqual(res2.status_code, 409)
        self.assertIn("already registered", res2.json()["detail"].lower())

    def test_3_device_registration_validation_failures(self):
        # Empty device code -> 422
        r1 = self.client.post("/api/v1/devices/", json={"device_code": "", "device_type": "esp32"})
        self.assertEqual(r1.status_code, 422)

        # Empty device type -> 422
        r2 = self.client.post("/api/v1/devices/", json={"device_code": "DEV-TYPE-ERR", "device_type": ""})
        self.assertEqual(r2.status_code, 422)

        # Battery level out of bounds (> 100) -> 422
        r3 = self.client.post("/api/v1/devices/", json={
            "device_code": "DEV-BAT-HIGH",
            "device_type": "esp32",
            "battery_level": 125.0
        })
        self.assertEqual(r3.status_code, 422)

        # Battery level out of bounds (< 0) -> 422
        r4 = self.client.post("/api/v1/devices/", json={
            "device_code": "DEV-BAT-NEG",
            "device_type": "esp32",
            "battery_level": -5.0
        })
        self.assertEqual(r4.status_code, 422)

    def test_device_registration_invalid_zone_reference(self):
        # Nonexistent zone_id -> 400 Bad Request
        payload = {
            "device_code": "DEV-BAD-ZONE",
            "device_type": "esp32",
            "zone_id": 999999
        }
        res = self.client.post("/api/v1/devices/", json=payload)
        self.assertEqual(res.status_code, 400)

    def test_4_list_devices_and_pagination(self):
        # Register devices with varying types
        self.client.post("/api/v1/devices/", json={"device_code": "CAM-01", "device_type": "camera_node"})
        self.client.post("/api/v1/devices/", json={"device_code": "CAM-02", "device_type": "camera_node"})
        self.client.post("/api/v1/devices/", json={"device_code": "BUZZ-01", "device_type": "acoustic_deterrent"})

        # Test limit=1
        r_lim = self.client.get("/api/v1/devices/?skip=0&limit=1")
        self.assertEqual(r_lim.status_code, 200)
        self.assertEqual(len(r_lim.json()), 1)

        # Test filter by device_type
        r_type = self.client.get("/api/v1/devices/?device_type=acoustic_deterrent")
        self.assertEqual(r_type.status_code, 200)
        data = r_type.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["device_code"], "BUZZ-01")

        # Test total list
        r_all = self.client.get("/api/v1/devices/?skip=0&limit=10")
        self.assertEqual(r_all.status_code, 200)
        self.assertGreaterEqual(len(r_all.json()), 3)

    def test_5_invalid_pagination(self):
        # Negative skip -> 422
        r_skip = self.client.get("/api/v1/devices/?skip=-1")
        self.assertEqual(r_skip.status_code, 422)

        # Zero or negative limit -> 422
        r_limit = self.client.get("/api/v1/devices/?limit=0")
        self.assertEqual(r_limit.status_code, 422)

        # Limit exceeds maximum (500) -> 422
        r_max = self.client.get("/api/v1/devices/?limit=600")
        self.assertEqual(r_max.status_code, 422)

    def test_6_retrieve_existing_device(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "RETRIEVE-DEV",
            "device_type": "strobe_light",
            "status": "maintenance"
        })
        dev_id = create_res.json()["id"]

        get_res = self.client.get(f"/api/v1/devices/{dev_id}")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertEqual(data["id"], dev_id)
        self.assertEqual(data["device_code"], "RETRIEVE-DEV")
        self.assertEqual(data["device_type"], "strobe_light")

    def test_7_retrieve_nonexistent_device(self):
        res = self.client.get("/api/v1/devices/999999")
        self.assertEqual(res.status_code, 404)
        self.assertIn("not found", res.json()["detail"].lower())

    def test_8_update_device(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "UPDATE-DEV",
            "device_type": "camera_node",
            "status": "offline"
        })
        dev_id = create_res.json()["id"]

        update_payload = {
            "status": "online",
            "ip_address": "10.0.0.45",
            "battery_level": 88.0,
            "wifi_signal": -58
        }
        put_res = self.client.put(f"/api/v1/devices/{dev_id}", json=update_payload)
        self.assertEqual(put_res.status_code, 200)
        updated = put_res.json()
        self.assertEqual(updated["status"], "online")
        self.assertEqual(updated["ip_address"], "10.0.0.45")
        self.assertEqual(updated["battery_level"], 88.0)
        self.assertEqual(updated["wifi_signal"], -58)

    def test_9_update_nonexistent_device(self):
        res = self.client.put("/api/v1/devices/999999", json={"status": "online"})
        self.assertEqual(res.status_code, 404)

    def test_update_device_validation_failure(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "UPDATE-VAL-DEV",
            "device_type": "camera_node"
        })
        dev_id = create_res.json()["id"]

        res = self.client.put(f"/api/v1/devices/{dev_id}", json={"battery_level": 150.0})
        self.assertEqual(res.status_code, 422)

    def test_10_update_telemetry(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "TELEM-DEV",
            "device_type": "esp32",
            "battery_level": 50.0
        })
        dev_id = create_res.json()["id"]

        telem_payload = {
            "battery_level": 74.5,
            "wifi_signal": -70,
            "ip_address": "192.168.1.88",
            "status": "online"
        }
        patch_res = self.client.patch(f"/api/v1/devices/{dev_id}/telemetry", json=telem_payload)
        self.assertEqual(patch_res.status_code, 200)
        data = patch_res.json()
        self.assertEqual(data["battery_level"], 74.5)
        self.assertEqual(data["wifi_signal"], -70)
        self.assertEqual(data["ip_address"], "192.168.1.88")
        self.assertEqual(data["status"], "online")
        self.assertIsNotNone(data.get("last_seen"))

    def test_11_telemetry_for_nonexistent_device(self):
        res = self.client.patch("/api/v1/devices/999999/telemetry", json={"battery_level": 80.0})
        self.assertEqual(res.status_code, 404)

    def test_12_heartbeat_success(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "PULSE-DEV",
            "device_type": "camera_node",
            "status": "offline"
        })
        dev_id = create_res.json()["id"]

        # Heartbeat without payload defaults to status="online" and refreshes last_seen
        hb_res1 = self.client.post(f"/api/v1/devices/{dev_id}/heartbeat")
        self.assertEqual(hb_res1.status_code, 200)
        data1 = hb_res1.json()
        self.assertEqual(data1["status"], "online")
        self.assertIsNotNone(data1.get("last_seen"))

        # Heartbeat with telemetry payload
        hb_res2 = self.client.post(f"/api/v1/devices/{dev_id}/heartbeat", json={
            "battery_level": 99.0,
            "wifi_signal": -50,
            "status": "online"
        })
        self.assertEqual(hb_res2.status_code, 200)
        data2 = hb_res2.json()
        self.assertEqual(data2["battery_level"], 99.0)
        self.assertEqual(data2["wifi_signal"], -50)

    def test_13_heartbeat_for_nonexistent_device(self):
        res = self.client.post("/api/v1/devices/999999/heartbeat")
        self.assertEqual(res.status_code, 404)

    def test_14_delete_existing_device(self):
        create_res = self.client.post("/api/v1/devices/", json={
            "device_code": "DELETE-DEV",
            "device_type": "camera_node"
        })
        dev_id = create_res.json()["id"]

        del_res = self.client.delete(f"/api/v1/devices/{dev_id}")
        self.assertEqual(del_res.status_code, 204)

        # Confirm 404 after deletion
        get_res = self.client.get(f"/api/v1/devices/{dev_id}")
        self.assertEqual(get_res.status_code, 404)

    def test_15_delete_nonexistent_device(self):
        res = self.client.delete("/api/v1/devices/999999")
        self.assertEqual(res.status_code, 404)


class TestPreservedContracts(BaseDeviceApiTestCase):
    """Verify Phase 1 health and mock YOLO endpoints contracts remain untouched."""

    def test_16_health_endpoint_remains_functional(self):
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], settings.PROJECT_NAME)
        self.assertEqual(data["version"], settings.VERSION)
        self.assertEqual(data["environment"], settings.ENVIRONMENT)

    def test_17_mock_yolo_endpoint_remains_functional(self):
        response = self.client.post("/api/v1/detections/mock-test")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("result", data)
        result = data["result"]
        self.assertIn("inference_engine", result)
        self.assertIn("detections", result)
        self.assertGreaterEqual(len(result["detections"]), 1)
        first_det = result["detections"][0]
        self.assertIn("class_name", first_det)
        self.assertIn("confidence", first_det)
        self.assertIn("threat_level", first_det)
        self.assertIn("box", first_det)


if __name__ == "__main__":
    unittest.main()
