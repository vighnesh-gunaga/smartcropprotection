"""
FastAPI Integration Tests for Zones API Endpoints
Guaranteed execution against 'smart_crop_protection_test' only.
Uses isolated transactions and dependency overrides.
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


class BaseApiTestCase(unittest.TestCase):
    """
    Base test case for API integration tests.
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


class TestZonesApi(BaseApiTestCase):
    """Integration test suite for /api/v1/zones endpoints."""

    def test_create_zone_success(self):
        payload = {
            "name": "North Field Sector A",
            "description": "Primary wheat cultivation block",
            "crop_type": "Wheat",
            "boundaries": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [0, 10], [10, 10], [10, 0], [0, 0]]]
            }
        }
        response = self.client.post("/api/v1/zones/", json=payload)
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertIn("id", data)
        self.assertEqual(data["name"], payload["name"])
        self.assertEqual(data["crop_type"], payload["crop_type"])
        self.assertEqual(data["description"], payload["description"])
        self.assertEqual(data["boundaries"], payload["boundaries"])
        self.assertIn("created_at", data)

    def test_create_zone_validation_failure(self):
        # Empty name should trigger 422 Unprocessable Entity
        payload = {
            "name": "",
            "crop_type": "Corn"
        }
        response = self.client.post("/api/v1/zones/", json=payload)
        self.assertEqual(response.status_code, 422)

    def test_list_zones_pagination(self):
        # Create two zones
        self.client.post("/api/v1/zones/", json={"name": "Zone 1", "crop_type": "Rice"})
        self.client.post("/api/v1/zones/", json={"name": "Zone 2", "crop_type": "Barley"})

        # Test limit=1
        r1 = self.client.get("/api/v1/zones/?skip=0&limit=1")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(len(r1.json()), 1)

        # Test limit=10
        r2 = self.client.get("/api/v1/zones/?skip=0&limit=10")
        self.assertEqual(r2.status_code, 200)
        self.assertGreaterEqual(len(r2.json()), 2)

    def test_list_zones_invalid_pagination(self):
        # Negative skip
        r_skip = self.client.get("/api/v1/zones/?skip=-1")
        self.assertEqual(r_skip.status_code, 422)

        # Zero or negative limit
        r_limit = self.client.get("/api/v1/zones/?limit=0")
        self.assertEqual(r_limit.status_code, 422)

    def test_get_zone_by_id_success(self):
        create_res = self.client.post("/api/v1/zones/", json={"name": "Sector Retrieval", "crop_type": "Tomato"})
        zone_id = create_res.json()["id"]

        response = self.client.get(f"/api/v1/zones/{zone_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["id"], zone_id)
        self.assertEqual(data["name"], "Sector Retrieval")
        self.assertEqual(data["crop_type"], "Tomato")

    def test_get_zone_by_id_not_found(self):
        response = self.client.get("/api/v1/zones/999999")
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.json()["detail"].lower())

    def test_update_zone_success(self):
        create_res = self.client.post("/api/v1/zones/", json={"name": "Pre-Update Zone", "crop_type": "Corn"})
        zone_id = create_res.json()["id"]

        update_payload = {
            "name": "Post-Update Zone",
            "crop_type": "Organic Maize"
        }
        put_res = self.client.put(f"/api/v1/zones/{zone_id}", json=update_payload)
        self.assertEqual(put_res.status_code, 200)
        updated_data = put_res.json()
        self.assertEqual(updated_data["name"], "Post-Update Zone")
        self.assertEqual(updated_data["crop_type"], "Organic Maize")

    def test_update_zone_not_found(self):
        response = self.client.put("/api/v1/zones/999999", json={"name": "Ghost Zone"})
        self.assertEqual(response.status_code, 404)

    def test_update_zone_validation_failure(self):
        create_res = self.client.post("/api/v1/zones/", json={"name": "Valid Zone"})
        zone_id = create_res.json()["id"]

        response = self.client.put(f"/api/v1/zones/{zone_id}", json={"name": ""})
        self.assertEqual(response.status_code, 422)

    def test_delete_zone_success(self):
        create_res = self.client.post("/api/v1/zones/", json={"name": "Zone to Delete"})
        zone_id = create_res.json()["id"]

        del_res = self.client.delete(f"/api/v1/zones/{zone_id}")
        self.assertEqual(del_res.status_code, 204)

        # Confirm 404 on subsequent get
        get_res = self.client.get(f"/api/v1/zones/{zone_id}")
        self.assertEqual(get_res.status_code, 404)

    def test_delete_zone_not_found(self):
        response = self.client.delete("/api/v1/zones/999999")
        self.assertEqual(response.status_code, 404)


class TestPreservedEndpoints(BaseApiTestCase):
    """Verify Phase 1 health and mock YOLO endpoints contracts remain untouched."""

    def test_health_endpoint_contract(self):
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], settings.PROJECT_NAME)
        self.assertEqual(data["version"], settings.VERSION)
        self.assertEqual(data["environment"], settings.ENVIRONMENT)

    def test_mock_yolo_endpoint_contract(self):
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
